# -*- coding: utf-8 -*-
"""
Pose-track (SLEAP / DeepLabCut) correction and kinematics for FreezingPoint.

Same public API and same numerical results as nodes_tracks_analysis_1_0_2b.

@author: a.guglietti & g.courtand

1.0.2b : adapt rolling median value to framerate
1.0.3  : - poses_correction driven by a table of node pairs instead of 5 copy-pasted blocks
         - a single interpolation per correction call (was 4 identical ones)
         - input dataframe no longer modified in place by poses_correction
         - vectorised distance / per-bin computations, no row loops except peak handling
         - calculate_speed_per_bin moved here (FreezingPoint already called it on the analyzer)
         - print -> logging, type hints, dead code removed
1.0.3a : - peak correction re-interpolates the whole dataframe again (as 1.0.2b): the last rows left
           empty by the rolling median were staying NaN in the columns of the other nodes (frame_idx...)
"""

from __future__ import annotations

import logging

import numpy as np
import pandas as pd
from scipy.ndimage import median_filter
from scipy.signal import find_peaks

from PyQt5.QtCore import QObject, QRunnable, pyqtSignal

log = logging.getLogger(__name__)

# Peak correction configuration -------------------------------------------------------
# (node_a, node_b, k_isolated, k_peaks, recompute_peak_threshold)
#   threshold = mean + k * std of |d(distance(node_a, node_b))|
# One approach to outlier detection is 3 std, but nose-ears distance varies a lot
# (fast head movements) so 5 std is used there.
# recompute_peak_threshold=False reproduces FreezingPoint <= 1.0.2: the threshold used
# for the multi-frame correction is the one computed BEFORE the isolated-peak correction
# (except for nose/ear_left). Set it to True to recompute it after the first pass.
NODE_PAIRS = (
    ("nose", "ear_left", 5, 5, True),
    ("nose", "ear_right", 5, 5, False),
    ("ear_left", "ear_right", 3, 3, False),
    ("tail_root", "hip_left", 3, 3, False),
    ("tail_root", "hip_right", 3, 3, False),
)
PEAK_WINDOW = 5  # max frames between two peaks to be treated as one disturbance


def _distance(df: pd.DataFrame, a: str, b: str) -> pd.Series:
    return np.hypot(df[f"{a}.x"] - df[f"{b}.x"], df[f"{a}.y"] - df[f"{b}.y"])


class Nodes_Tracks_Analyzer:
    """Kept under its historical name (imported as such by FreezingPoint)."""

    # ------------------------------------------------------------------ spike helpers (unused by the pipeline)
    def fix_spikes(self, series: pd.Series, jump_threshold: float, return_tolerance: float | None = None):
        """
        Replace single-frame spikes by the previous value.
        Spike: |x[i]-x[i-1]| > jump_threshold and |x[i+1]-x[i-1]| < return_tolerance
        (default jump_threshold / 2). Returns (fixed series, spike positions).
        """
        if return_tolerance is None:
            return_tolerance = jump_threshold / 2
        v = series.to_numpy(dtype=float)
        mask = (np.abs(v[1:-1] - v[:-2]) > jump_threshold) & (np.abs(v[2:] - v[:-2]) < return_tolerance)
        spikes = np.flatnonzero(mask) + 1
        fixed = v.copy()
        fixed[spikes] = v[spikes - 1]
        return pd.Series(fixed, index=series.index, name=series.name), spikes.tolist()

    def fix_all_nodes(self, df: pd.DataFrame, nodes, jump_threshold: float, return_tolerance=None):
        """Apply fix_spikes to the x and y columns of each node."""
        df_clean = df.copy()
        report = {}
        for node in nodes:
            for axis in "xy":
                col = f"{node}.{axis}"
                if col in df.columns:
                    df_clean[col], spikes = self.fix_spikes(df[col], jump_threshold, return_tolerance)
                    if spikes:
                        report[col] = spikes
        return df_clean, report

    # ------------------------------------------------------------------ pose correction
    def poses_correction(self, raw_df: pd.DataFrame, nodes_dict: dict, framerate: float) -> pd.DataFrame:
        """
        1. linear interpolation of missing values, rolling median (window by framerate)
        2. for each node pair, detect peaks in the distance variation and correct the
           node with the largest displacement:
             - isolated peaks (1-2 frames wide)
             - groups of peaks closer than PEAK_WINDOW frames
        'warning' counts the corrections applied to each row.

        sleap format : df['node.x'], df['node.y'] ...
        """
        window = 3 if framerate < 31 else 5 if framerate < 61 else 7
        df_c = raw_df.interpolate(method="linear")
        df_c = df_c.rolling(window=window, center=True).median()
        df_c = df_c.bfill().round(4)

        for ref_a, ref_b, k_iso, k_peaks, recompute in NODE_PAIRS:
            a, b = nodes_dict[ref_a], nodes_dict[ref_b]
            cols = (f"{a}.x", f"{a}.y", f"{b}.x", f"{b}.y")

            var_name, mean, std = self.calculate_variation_parameters(df_c, a, b)
            df_c = self.detect_and_correct_isolated_peaks(df_c, var_name, *cols, mean + k_iso * std)

            var_name, mean2, std2 = self.calculate_variation_parameters(df_c, a, b)
            threshold = mean2 + k_peaks * std2 if recompute else mean + k_iso * std
            df_c = self.detect_and_correct_peaks(df_c, var_name, *cols, threshold, PEAK_WINDOW)

        return df_c

    def calculate_variation_parameters(self, df: pd.DataFrame, node1: str, node2: str):
        """
        Distance between two nodes, its frame-to-frame variation, and the mean / std of
        that variation. Columns get a '(H)' suffix so the GUI hides them.
        """
        dist_col = f"{node1}_{node2}_dist (H)"
        var_col = f"{node1}_{node2}_var (H)"
        df[dist_col] = _distance(df, node1, node2)
        df[var_col] = df[dist_col].diff().abs()
        mean, std = df[var_col].mean(), df[var_col].std()
        df.bfill(inplace=True)  # first row of the diff is NaN
        return var_col, mean, std

    @staticmethod
    def _displacement(df: pd.DataFrame, peak: int, x: str, y: str) -> float:
        return float(np.hypot(df.loc[peak, x] - df.loc[peak - 1, x], df.loc[peak, y] - df.loc[peak - 1, y]))

    def _blank_moving_node(self, df, peak, rows, p1x, p1y, p2x, p2y) -> None:
        """Set to NaN the position of the node (1 or 2) that moved the most at `peak`."""
        if self._displacement(df, peak, p1x, p1y) > self._displacement(df, peak, p2x, p2y):
            df.loc[rows, [p1x, p1y]] = np.nan
        else:
            df.loc[rows, [p2x, p2y]] = np.nan

    @staticmethod
    def _refill(df: pd.DataFrame, *_coordinate_columns) -> None:
        """
        Linear interpolation of the whole dataframe (one pass instead of 4 identical ones).
        Whole frame on purpose: it also fills the last rows that the centred rolling median
        leaves empty in every column (the first rows are filled by bfill).
        """
        df.interpolate(method="linear", inplace=True)

    def detect_and_correct_isolated_peaks(self, df, column, point1_x, point1_y, point2_x, point2_y, threshold):
        """Correct peaks 1-2 frames wide (height >= threshold); flag them in 'warning'."""
        if "warning" not in df.columns:
            df["warning"] = 0
        peaks, _ = find_peaks(df[column], height=threshold, width=[1, 2])
        for peak in peaks:
            self._blank_moving_node(df, peak, peak, point1_x, point1_y, point2_x, point2_y)
            df.loc[peak, "warning"] += 1
        self._refill(df, point1_x, point1_y, point2_x, point2_y)
        return df

    def detect_and_correct_peaks(self, df, column, point1_x, point1_y, point2_x, point2_y, threshold, window_size):
        """Correct the frames between two peaks closer than `window_size`; flag them in 'warning'."""
        if "warning" not in df.columns:
            df["warning"] = 0
        peaks, _ = find_peaks(df[column], height=threshold)

        i = 0
        while i < len(peaks) - 1:
            peak, next_peak = peaks[i], peaks[i + 1]
            if next_peak - peak <= window_size:
                rows = slice(max(0, peak), min(len(df) - 1, next_peak))  # label slice: inclusive
                self._blank_moving_node(df, peak, rows, point1_x, point1_y, point2_x, point2_y)
                df.loc[rows, "warning"] += 1
                i += 2
            else:
                i += 1
        self._refill(df, point1_x, point1_y, point2_x, point2_y)
        return df

    # ------------------------------------------------------------------ kinematics
    def calculate_centroid(self, df: pd.DataFrame, nodes) -> pd.DataFrame:
        df["centroid.x"] = df[[f"{n}.x" for n in nodes]].mean(axis=1)
        df["centroid.y"] = df[[f"{n}.y" for n in nodes]].mean(axis=1)
        return df

    def calculate_node_displacement(self, df: pd.DataFrame, nodes) -> pd.DataFrame:
        """Per-node displacement ('<node>_disp') and 'activity' = sum of all displacements."""
        total = 0
        for node in nodes:
            disp = np.hypot(df[f"{node}.x"].diff(), df[f"{node}.y"].diff())
            df[f"{node}_disp"] = disp
            total = total + disp
        df["activity"] = total
        return df

    def calculate_velocity(self, df: pd.DataFrame, nodes, framerate: float, pixel_size: float) -> pd.DataFrame:
        """Velocity (unit: pixel_size/s), median filtered (tracking glitches), and acceleration."""
        for node in nodes:
            velocity = (df[f"{node}_disp"] * framerate * pixel_size).to_numpy(copy=True)
            if len(velocity) > 1:
                velocity[0] = velocity[1]  # first diff is NaN
            velocity = median_filter(velocity, size=7, mode="reflect")
            df[f"{node}_velocity"] = velocity
            df[f"{node}_acc"] = df[f"{node}_velocity"].diff().abs()
        return df

    # ------------------------------------------------------------------ posture during freezing
    def calculate_bodyratio_and_size(self, df_i: pd.DataFrame, nodes_dict: dict) -> pd.DataFrame:
        nose, earL, earR = nodes_dict["nose"], nodes_dict["ear_left"], nodes_dict["ear_right"]
        hipL, hipR, tail = nodes_dict["hip_left"], nodes_dict["hip_right"], nodes_dict["tail_root"]

        ears_dist = f"{earL}_{earR}_dist"
        hips_dist = f"{hipL}_{hipR}_dist"
        df_i["nose_tail_dist"] = _distance(df_i, nose, tail)
        df_i[ears_dist] = _distance(df_i, earL, earR)
        df_i[hips_dist] = _distance(df_i, hipL, hipR)
        df_i["nose_tail_var"] = df_i["nose_tail_dist"].diff().abs()
        df_i["hip_var"] = df_i[hips_dist].diff().abs()

        ear_mid_x = (df_i[f"{earL}.x"] + df_i[f"{earR}.x"]) / 2
        ear_mid_y = (df_i[f"{earL}.y"] + df_i[f"{earR}.y"]) / 2
        df_i["nose_ear_mid_dist"] = np.hypot(df_i[f"{nose}.x"] - ear_mid_x, df_i[f"{nose}.y"] - ear_mid_y)
        df_i["ear_mid_tail_dist"] = np.hypot(ear_mid_x - df_i[f"{tail}.x"], ear_mid_y - df_i[f"{tail}.y"])

        df_i["body_ratio"] = df_i["nose_tail_dist"] / df_i[hips_dist]
        df_i["head_ratio"] = df_i["nose_ear_mid_dist"] / df_i[ears_dist]
        df_i["back_ratio"] = df_i["ear_mid_tail_dist"] / df_i[hips_dist]
        df_i["earsHips_ratio"] = df_i[ears_dist] / df_i[hips_dist]
        return df_i

    def extract_bodysize_by_freezingsequences(self, df: pd.DataFrame) -> float:
        """Mean 'ear_mid_tail_dist' over all freezing-sequence frames."""
        in_sequence = df["sequence"].notna()
        n = int(in_sequence.sum())
        if n == 0:
            return float("nan")
        return round(df.loc[in_sequence, "ear_mid_tail_dist"].sum() / n, 2)

    def extract_bodysize_by_binned_freezingsequences(self, df_c: pd.DataFrame, framerate: float) -> list[float]:
        """Mean 'ear_mid_tail_dist' of the freezing frames in each 1-minute bin (0 if no freezing)."""
        df_c["minute_bin (H)"] = df_c["frame_idx"] // (framerate * 60)
        freezing = df_c["nodes_freezing"] == True  # noqa: E712 (nullable-safe comparison)
        means = (df_c.loc[freezing].groupby("minute_bin (H)")["ear_mid_tail_dist"].mean()
                 .reindex(sorted(df_c["minute_bin (H)"].unique())).fillna(0))
        log.debug("body size per freezing bin: %s", means.tolist())
        return means.tolist()

    def immobility_analysis(self, df_e: pd.DataFrame, resultFile=None, immobility_nodes=(), framerate: float = 25):
        """Immobility = body nodes (no head) slower than the threshold. `resultFile` is unused (kept for API)."""
        body_immobility_threshold = 0.015 * framerate
        velocity_cols = [f"{node}_velocity" for node in immobility_nodes]
        df_e["immobility"] = (df_e[velocity_cols] < body_immobility_threshold).all(axis=1)
        return df_e

    def calculate_mean_velocity(self, df: pd.DataFrame, node: str) -> float:
        """Mean velocity outside freezing sequences."""
        return df.loc[df["nodes_freezing"] == False, f"{node}_velocity"].mean()  # noqa: E712

    def calculate_total_distance(self, df: pd.DataFrame, node: str, pixel_size: float) -> float:
        return df[f"{node}_disp"].sum() * pixel_size

    def calculate_speed_per_bin(self, df: pd.DataFrame, node: str, framerate: float,
                                ref_duration_frames: float | None = None) -> list[tuple[int, float]]:
        """
        Mean velocity of `node` outside freezing, per 1-minute bin: [(bin, speed), ...].
        Bins go up to the longest video of the batch (`ref_duration_frames`) when given.
        """
        frames_per_bin = framerate * 60
        max_frame = df["frame_idx"].max()
        if pd.isna(max_frame):
            return []
        last_frame = ref_duration_frames if ref_duration_frames is not None else max_frame
        bins = range(int(last_frame // frames_per_bin) + 1)

        moving = df.loc[df["nodes_freezing"] == False, ["frame_idx", f"{node}_velocity"]]  # noqa: E712
        if moving.empty:
            return [(b, 0) for b in range(int(max_frame // frames_per_bin) + 1)]

        per_bin = moving.groupby((moving["frame_idx"] // frames_per_bin).astype(int))[f"{node}_velocity"].mean()
        return list(per_bin.reindex(bins, fill_value=0).items())

    # ------------------------------------------------------------------ pipeline
    def track_process_n_analyze(self, file_item, file_path, rawDataFrame, nodes_dict, centroid_nodes,
                                velocity_nodes, freezing_nodes, framerate, pixel_size) -> pd.DataFrame:
        """Pose correction, then centroid, displacement/activity, velocity and posture columns."""
        df = self.poses_correction(rawDataFrame, nodes_dict, framerate)
        df = self.calculate_centroid(df, centroid_nodes)
        df = self.calculate_node_displacement(df, velocity_nodes)
        df = self.calculate_velocity(df, velocity_nodes, framerate, pixel_size)
        return self.calculate_bodyratio_and_size(df, nodes_dict)


# --------------------------------------------------------------------------- thread-pool worker
class TrackWorkerSignals(QObject):
    progress_signal = pyqtSignal(int, str)             # (progress %, file)
    track_finished_signal = pyqtSignal(str, object, list)  # (file path, dataframe, freezing nodes)


class TracksProcessingWorker(QRunnable):
    """Process a single track file in a QThreadPool thread."""

    def __init__(self, file_item, file_path, rawDataFrame, nodes_dict, centroid_nodes, velocity_nodes,
                 freezing_nodes, framerate, pixel_size):
        super().__init__()
        self.tracks_analyzer = Nodes_Tracks_Analyzer()
        self.signals = TrackWorkerSignals()
        self.args = (file_item, file_path, rawDataFrame, nodes_dict, centroid_nodes, velocity_nodes,
                     freezing_nodes, framerate, pixel_size)
        self.file_path = file_path
        self.freezing_nodes = freezing_nodes

    def run(self):
        df_enhanced = self.tracks_analyzer.track_process_n_analyze(*self.args)
        self.signals.track_finished_signal.emit(self.file_path, df_enhanced, self.freezing_nodes)
