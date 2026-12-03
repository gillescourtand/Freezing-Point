# -*- coding: utf-8 -*-
"""
Frame-difference ("activity") computation for FreezingPoint.

Two entry points, same public API as frame_diff_preload_or_multi_1_0_1:

- FrameDifferenceAnalyzer : sequential analysis, next video is decoded in a
                            background thread while the current one is processed.
- VideoProcessingWorker   : QRunnable, one video per worker (QThreadPool).

Both rely on the same low-level helpers (ROI crop, grayscale, median blur,
vectorised count of pixels whose abs difference exceeds the noise threshold).

@author: guglietti & courtand

1.0.2 : - shared helpers instead of duplicated decode/crop code
        - frames are preloaded in a pre-allocated array (no list -> np.array copy)
        - difference counting with cv2 (no int16 / bool temporaries: a numpy batch needed ~1 GB for a 900x500 ROI)
        - median blur skipped when kernel size is 1 (no-op)
        - ROI crop clamped to the frame
        - preloading thread replaced by a ThreadPoolExecutor future
1.0.2a: - per-frame cv2 counting (same speed - decoding is >95 % of the run time - but constant memory)
        - estimate_chunk_size / psutil dropped (nothing is batched any more); max_ram_fraction is still accepted
        - clear error when the ROI is entirely outside the frame
        - ROI crop identical to 1.0.1 for float ROI coordinates (was 1 row/column short)
        - VideoProcessingWorker: frames skipped at the end of the video get a row again
          (one row per video frame, as in 1.0.1)
1.0.2b: - analysis window: `start_frame` and `max_frames` (iter_roi_frames, preload_video, analyze_videos,
          VideoProcessingWorker). Frame indices of the results are relative to the start frame
          (the first analysed frame is 0). Defaults = whole video, identical to 1.0.2a.
"""

from __future__ import annotations

import logging
import math
from concurrent.futures import Future, ThreadPoolExecutor
from typing import Iterator, Sequence

import cv2
import numpy as np
from PyQt5.QtCore import QObject, QRunnable, pyqtSignal
from PyQt5.QtWidgets import QApplication

log = logging.getLogger(__name__)

DiffValues = list[tuple[int, int]]  # [(frame_idx, non-zero pixel count), ...]


# --------------------------------------------------------------------------- helpers
def roi_slices(frame_height: int, frame_width: int, roi_pos: Sequence[float],
               roi_size: Sequence[float]) -> tuple[slice, slice]:
    """
    Convert a pyqtgraph ROI (origin bottom-left, y up) to numpy slices
    (origin top-left, y down), clamped to the frame.
    """
    x0, y0 = roi_pos
    w, h = roi_size
    top = frame_height - y0 - h  # float, truncated at the very end exactly like 1.0.1
    rows = slice(max(int(top), 0), min(int(top + h), frame_height))
    cols = slice(max(int(x0), 0), min(int(x0 + w), frame_width))
    return rows, cols


def _open_capture(video_path: str) -> cv2.VideoCapture:
    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        cap.release()
        raise ValueError(f"Unable to open video: {video_path}")
    return cap


def _seek(cap: cv2.VideoCapture, start_frame: int) -> None:
    """Position the capture on `start_frame`; decodes from the beginning if the seek is inaccurate."""
    if start_frame <= 0:
        return
    cap.set(cv2.CAP_PROP_POS_FRAMES, start_frame)
    if int(cap.get(cv2.CAP_PROP_POS_FRAMES)) != start_frame:
        cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
        for _ in range(start_frame):
            if not cap.grab():
                return


def window_length(total_frames: int, start_frame: int = 0, max_frames: int | None = None) -> int:
    """Number of frames of the analysis window (0 if the start is beyond the end)."""
    n = max(int(total_frames) - max(int(start_frame), 0), 0)
    return n if max_frames is None else min(n, int(max_frames))


def iter_roi_frames(cap: cv2.VideoCapture, roi_pos, roi_size, median_filter: int, frame_skip: int,
                    include_skipped: bool = False, start_frame: int = 0,
                    max_frames: int | None = None) -> Iterator[tuple[int, np.ndarray | None]]:
    """
    Yield (frame_idx, cropped gray (optionally blurred) frame) every `frame_skip` frames.
    With `include_skipped`, the skipped frames are yielded too, with None instead of an image.
    The window starts at `start_frame` and lasts `max_frames` (None = until the end);
    frame_idx is relative to the start frame.
    """
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    rows, cols = roi_slices(height, width, roi_pos, roi_size)
    frame_skip = max(int(frame_skip), 1)
    if rows.stop <= rows.start or cols.stop <= cols.start:
        raise ValueError(f"ROI {tuple(roi_pos)} {tuple(roi_size)} is outside the {width}x{height} frame")

    _seek(cap, int(start_frame))
    frame_idx = 0
    while max_frames is None or frame_idx < max_frames:
        # grab() is cheaper than read(): skipped frames are not decoded to an array
        if frame_idx % frame_skip:
            if not cap.grab():
                return
            if include_skipped:
                yield frame_idx, None
        else:
            ok, frame = cap.read()
            if not ok:
                return
            gray = cv2.cvtColor(frame[rows, cols], cv2.COLOR_BGR2GRAY)  # crop first: less to convert
            if median_filter > 1:
                gray = cv2.medianBlur(gray, median_filter)
            yield frame_idx, gray
        frame_idx += 1


def count_changed_pixels(previous: np.ndarray, current: np.ndarray, noise_threshold: float) -> int:
    """Number of pixels with |current - previous| > noise_threshold (uint8 images)."""
    changed = cv2.compare(cv2.absdiff(previous, current), math.floor(noise_threshold), cv2.CMP_GT)
    return cv2.countNonZero(changed)


def preload_video(video_path: str, roi_pos, roi_size, median_filter: int,
                  frame_skip: int, start_frame: int = 0,
                  max_frames: int | None = None) -> tuple[np.ndarray, list[int]]:
    """
    Decode a video into a (n, h, w) uint8 array (cropped to the ROI) and the list of
    original frame indices. The array is pre-allocated from the frame count.
    """
    cap = _open_capture(video_path)
    try:
        total = window_length(cap.get(cv2.CAP_PROP_FRAME_COUNT), start_frame, max_frames)
        n_expected = max(-(-total // max(frame_skip, 1)), 1)
        log.info("Preloading %s (%d frames from frame %d)", video_path, total, start_frame)

        frames: np.ndarray | None = None
        indices: list[int] = []
        for frame_idx, gray in iter_roi_frames(cap, roi_pos, roi_size, median_filter, frame_skip,
                                               start_frame=start_frame, max_frames=max_frames):
            if frames is None:
                frames = np.empty((n_expected, *gray.shape), dtype=np.uint8)
            if len(indices) == len(frames):  # frame count metadata was too small
                frames = np.concatenate([frames, np.empty_like(frames)])
            frames[len(indices)] = gray
            indices.append(frame_idx)
    finally:
        cap.release()

    if frames is None:
        raise ValueError(f"Unable to read video: {video_path}")
    return frames[: len(indices)], indices


# --------------------------------------------------------------------------- sequential analyzer
class FrameDifferenceAnalyzer(QObject):
    progress_signal = pyqtSignal(object, int)  # (video list item, progress %)

    def __init__(self, roi, median_filter, max_ram_fraction):
        super().__init__()
        self.roi = roi
        self.median_filter = median_filter
        self.max_ram_fraction = max_ram_fraction  # accepted for API compatibility (unused)
        self.diff_values_per_video: dict[str, DiffValues] = {}

    def _preload(self, video_item, median_filter, frame_skip, start_frame=0, max_frames=None):
        return preload_video(video_item.text(), self.roi.pos(), self.roi.size(),
                             median_filter, frame_skip, start_frame, max_frames)

    def process_video(self, video_item, frames: np.ndarray, indices: list[int],
                      noise_threshold: int) -> DiffValues:
        """Changed-pixel count between consecutive preloaded frames (0 for the first one)."""
        n = len(frames)
        counts = [0] * n
        last_percent = -1
        for i in range(1, n):
            counts[i] = count_changed_pixels(frames[i - 1], frames[i], noise_threshold)
            percent = i * 100 // n
            if percent != last_percent:  # one signal and one event-loop pass per percent, not per frame
                last_percent = percent
                QApplication.processEvents()
                self.progress_signal.emit(video_item, percent)
        self.progress_signal.emit(video_item, 100)
        return list(zip(indices, counts))

    def analyze_videos(self, video_items, noise_threshold, median_filter, frame_skip,
                       start_frames=None, max_frames=None):
        """
        Process videos one after the other; the next one is decoded in the background.
        start_frames: {video path: first frame} (0 when missing), max_frames: window length, same for all.
        """
        start_frames = start_frames or {}

        def preload(item):
            return self._preload(item, median_filter, frame_skip, start_frames.get(item.text(), 0), max_frames)

        with ThreadPoolExecutor(max_workers=1) as pool:
            pending: Future = pool.submit(preload, video_items[0]) if video_items else None
            for i, item in enumerate(video_items):
                frames, indices = pending.result()
                if i + 1 < len(video_items):
                    pending = pool.submit(preload, video_items[i + 1])
                self.diff_values_per_video[item.text()] = self.process_video(
                    item, frames, indices, noise_threshold)
                del frames  # free RAM before the next video is processed
        return self.diff_values_per_video


# --------------------------------------------------------------------------- thread-pool worker
class WorkerSignals(QObject):
    progress_signal = pyqtSignal(object, int)      # (video list item, progress %)
    finished_signal = pyqtSignal(str, list, int)   # (video path, [(frame_idx, count)], noise threshold)


class VideoProcessingWorker(QRunnable):
    """Process a single video (streaming, constant memory) in a QThreadPool thread."""

    def __init__(self, video_item, noise_threshold, roi_pos, roi_size, median_filter, frame_skip,
                 start_frame=0, max_frames=None):
        super().__init__()
        self.start_frame = max(int(start_frame), 0)
        self.max_frames = max_frames
        self.video_item = video_item
        self.video_path = video_item.text()
        self.noise_threshold = noise_threshold
        self.roi_pos = roi_pos
        self.roi_size = roi_size
        self.frame_skip = max(int(frame_skip), 1)
        self.median_filter = median_filter
        self.signals = WorkerSignals()

    def run(self):
        """
        frame 0 gets activity 0 (no previous frame); skipped frames repeat the last
        computed value so that the result always has one row per video frame.
        """
        cap = _open_capture(self.video_path)
        total = window_length(cap.get(cv2.CAP_PROP_FRAME_COUNT), self.start_frame, self.max_frames)
        results: DiffValues = [(0, 0)]
        prev = None
        last_value = 0

        try:
            for frame_idx, gray in iter_roi_frames(cap, self.roi_pos, self.roi_size, self.median_filter,
                                                   self.frame_skip, include_skipped=True,
                                                   start_frame=self.start_frame, max_frames=self.max_frames):
                if gray is None:                      # skipped frame: repeat the last value
                    results.append((frame_idx, last_value))
                else:
                    if prev is not None:
                        last_value = count_changed_pixels(prev, gray, self.noise_threshold)
                        results.append((frame_idx, last_value))
                    prev = gray
                if frame_idx % 100 == 0 and total > 0:
                    self.signals.progress_signal.emit(self.video_item, int(frame_idx / total * 100))
        finally:
            cap.release()

        self.signals.finished_signal.emit(self.video_path, results, self.noise_threshold)
