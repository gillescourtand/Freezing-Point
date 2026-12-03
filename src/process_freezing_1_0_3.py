# -*- coding: utf-8 -*-
"""
FreezingPoint - main window / freezing analysis (video frame-difference and pose tracks).

Created on Sat Dec 28 20:48:59 2024

@author: A.guglietti G.courtand

v6b : median filter on frame (not on framediff); median applied in play frame function for display
v7  : remove fiber processing; re-implement track analysis; new module for posture analysis from
      tracks; fusion of pix and track freezing threshold calculation
v7b : multiprocessing frame diff as an option
v7d : video and node processing separation (separate list views and "load template" buttons);
      user can choose minimum freezing duration
v7d1: drag and drop on video/tracks buttons; load template
v8  : same parameters icon and variables for tracks and videos; nodes table mapping required nodes
      and user nodes; combobox to define deeplabcut or sleap files
v8b : multiprocessing with thread pool to free the GUI; adaptative median filter; skipframe
v8b2: pixelSize; adapt threshold increment for nodes freezing
v9d : multiprocessing track analysis; load_DLC_result_file
v1.0.0 : remove resize option; median filter choice adapted to the video resolution
v1.0.1 : test each video framerate on double click; vectorisation of row-wise pandas calculations
v1.0.1c: GUI layout
v1.0.1d: clean list before new analysis; parameters json as template; bin percentage in result;
         result headers defined by json keys
v1.0.1e: tooltips on imageviewer with video parameters
v1.0.1f: dpi scaling
v1.0.1g: user warning on video batch; 'nodes_disp' and 'frame_diff' replaced by 'activity'
v1.0.1g3: post_process_rawfreezing_manualthreshold uses min_freezing_duration
          (filter window size, pad and closing operation)
v1.0.1g4: check background level; "no filter" choice for median filter
v1.0.2 : min_width = freezing_min_duration * framerate
         post processing simplified: close + median + reprocess_low_confidence
         'confidence' variable: sequences with confidence < 0.5 are replaced by the closed raw signal
         manual threshold calculation corrected
v1.0.2b: total freezing time takes the minimum freezing duration into account

v1.0.3 : behaviour-identical cleanup (same GUI, same public method names and signatures)
    - uses frame_diff_preload_or_multi_1_0_2b and nodes_tracks_analysis_1_0_3a
    - find_freezing_threshold: no more DataFrame mutation ('plateau_label'), numpy runs instead of
      groupby/filter per epsilon (same threshold), None returned only when no plateau was found
    - define_new_threshold_by_completion works on arrays (no DataFrame copy per iteration)
    - run-length helpers vectorised (correct_isolate_*, closing window selection)
    - bins and per-video result dictionaries share helpers
    - print replaced by logging (debug level)
    - dead commented-out code and unused imports/variables removed
    fixes:
    - check_video_parameters: duration outliers now also trigger the "process anyway?" warning
      (an `else` branch used to overwrite the flag)
    - find_freezing_threshold may return None: handled for video and tracks (multiprocessing too)
    - post_process_rawfreezing_manualthreshold: padding of 0 frame no longer returns an empty slice
    - track results: min duration compared in frames (was seconds)
    - save_dataframe_tocsv: unknown freezing type raises a clear error (was UnboundLocalError)
    - load_file: cancel returns "" instead of raising; template loaders ignore empty path
    - processing in the thread pool: videos and tracks (loading, analysis, thresholds, final results,
      files) run in one background job (PipelineWorker), the GUI thread only applies the results
      (finish_pix_results / finish_track_results); Process button disabled meanwhile; errors are
      reported in a message box; the progress of every track is now updated
    - tracks: same duration test as the videos (warning icons, "process anyway?", longest track = bin reference;
      the reference used to be None or left over from a previous video batch); tracks with fewer than
      3 frames (pipeline leaves frame_idx all NaN -> IntCastingNaNError) are skipped and listed at the end
    - analysis window: "Analysis start" (start frame button + spinbox, one value per video / track file) and
      "Duration (mm:ss)" (same for the batch, 00:00 = to the end) under the preview filtering options.
      Videos (frame_diff 1_0_2b) and tracks are analysed from their start frame; frame_idx is relative to the
      start inside the analysis, the csv files keep the frame index of the video. start_frame, start_time (s),
      analyzed_duration (s) saved for every file, analysis_duration saved in the template json.
      The duration test of videos / tracks is done on the analysis window.
    - duration / framerate (videos) and length (tracks) tests are done when the files are loaded, and redone when
      files are removed or the start frames, duration, fps or tracker change (warning icons and tooltips);
      video parameters and track frame indexes are read once per file (cache); a corrupt video is flagged
      instead of raising; the checks no longer overwrite the current video size / codec
    - preview: current time / video duration (and frame / number of frames) displayed next to the time slider;
      the slider is reset to the frame shown when another video is displayed
    - track panel: double-click on a track file no longer refreshes the nodes names (same names for the whole
      batch, set by the first track file or the template; reset when the tracks list is emptied)
    - tooltips on the list rows: videos (size WxH, duration, framerate, frames, file size) and tracks (DataFrame rows x columns),
      followed by the warning / start frame message when there is one
    - display_video: an unreadable video (0 frame / 0 fps) is reported instead of setting the fps to 0
    - videos/tracks lists: drops filtered by file type (videos / .csv), folders are walked, duplicates ignored
    - processing animation: the GIF (Imagys_blue/iced_mouse_progress.gif) is the icon of the Process button
      while processing; it used to stop right after the start (async workers)
    - pixel_size_btn: scale calibration from a segment traced on the preview frame (see calibrate_pixel_size);
      pixel_size_text, video_pixelSize and the button label are kept in sync
    - get_nodes_list: sorted node names (list.sort() result was printed instead)
    - identify_file_extension: suffix based (the '.mpeg' videos were not recognised)
"""

import csv
import json
import logging
import multiprocessing
import os
import statistics
import sys
import traceback
from concurrent.futures import ThreadPoolExecutor

import cv2
import numpy as np
import pandas as pd
import psutil
import pyqtgraph as pg
from PyQt5 import QtWidgets
from PyQt5.QtCore import QObject, QRect, QRectF, QRegularExpression, QRunnable, QSize, Qt, QThreadPool, pyqtSignal
from PyQt5.QtGui import QColor, QDragEnterEvent, QDropEvent, QIcon, QImage, QMovie, QRegularExpressionValidator
from PyQt5.QtWidgets import (
    QAbstractScrollArea, QAction, QApplication, QComboBox, QErrorMessage, QFileDialog,
    QGridLayout, QHBoxLayout, QInputDialog, QLabel, QLineEdit, QListWidget, QListWidgetItem,
    QMenu, QMessageBox, QPushButton, QSlider, QSpinBox, QSplitter, QTableWidget,
    QTableWidgetItem, QTabWidget, QVBoxLayout, QWidget, QWidgetAction,
)
from scipy.ndimage import binary_closing, median_filter

from Imagys_blue.qsshelper import QSSHelper
import frame_diff_preload_or_multi_1_0_2b as FDWP
import nodes_tracks_analysis_1_0_3a as tracks_analysis

log = logging.getLogger(__name__)


def _dbg(*args) -> None:
    """Replacement of the former print calls: debug-level log (enable with logging.DEBUG)."""
    log.debug(" ".join(str(a) for a in args))


def closing_window_size(framerate: float) -> int:
    """Window (frames) of the binary closing, from the video framerate."""
    if framerate < 13:
        return 3
    if framerate < 31:
        return 5
    if framerate < 61:
        return 7
    return 9


def _run_edges(arr: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Start (inclusive) and stop (exclusive) indices of every run of equal values."""
    change = np.flatnonzero(arr[1:] != arr[:-1]) + 1
    return np.r_[0, change], np.r_[change, len(arr)]


def _true_runs(mask: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Start (inclusive) and stop (exclusive) indices of the runs of True in a boolean array."""
    edges = np.diff(np.r_[False, mask, False].astype(np.int8))
    return np.flatnonzero(edges == 1), np.flatnonzero(edges == -1)


def _mask_from_runs(size: int, starts: np.ndarray, stops: np.ndarray) -> np.ndarray:
    """Boolean mask of length `size` that is True inside the [start, stop) runs (runs are disjoint)."""
    delta = np.zeros(size + 1, dtype=np.int32)
    delta[starts] += 1
    delta[stops] -= 1
    return np.cumsum(delta[:size]) > 0


def _close_with_padding(values: np.ndarray, window_size: int, pad: int) -> np.ndarray:
    """Binary closing of `values` padded with `pad` False frames on both sides (pad removed after)."""
    padded = np.pad(values, pad_width=pad, mode="constant", constant_values=False)
    padded = binary_closing(padded, structure=np.ones(window_size)).astype(bool)
    return padded[pad:pad + len(values)]


class _RoiSnapshot:
    """pos()/size() of the ROI taken in the GUI thread (the pyqtgraph ROI must not be read from a worker thread)"""

    def __init__(self, pos, size):
        self._pos, self._size = list(pos), list(size)

    def pos(self):
        return self._pos

    def size(self):
        return self._size


class _ItemProxy:
    """Gives text() of a list item without touching the widget item from a worker thread."""

    def __init__(self, item):
        self.item = item
        self._text = item.text()

    def text(self):
        return self._text


class PipelineSignals(QObject):
    progress = pyqtSignal(object, int)   # (list item, progress %)
    finished = pyqtSignal(object)        # result of the job
    failed = pyqtSignal(str)             # traceback text


class PipelineWorker(QRunnable):
    """
    Runs job(progress_callback) in the thread pool, so that the GUI thread stays free.
    The job must not touch any widget: it returns a result that the GUI thread applies.
    """

    def __init__(self, job):
        super().__init__()
        self.job = job
        self.signals = PipelineSignals()

    def run(self):
        try:
            result = self.job(self.signals.progress.emit)
        except Exception:
            self.signals.failed.emit(traceback.format_exc())
        else:
            self.signals.finished.emit(result)


class OverlayProgressDelegate(QtWidgets.QStyledItemDelegate):
    def paint(self, painter, option, index):
        painter.save()

        # Draw the default item (text, selection etc.)
        super().paint(painter, option, index)

        progress = index.data(Qt.UserRole)

        # Draw background progress bar as filled rect
        if progress is not None:
            fill_rect = QRect(option.rect)
            fill_rect.setWidth(int(option.rect.width() * (progress / 100.0)))

            color = QColor(100, 180, 255, 100)  # Light blue with transparency
            painter.fillRect(fill_rect, color)

        painter.restore()

class CustomListWidget(QListWidget):
    """File list accepting drops of files and folders, restricted to `valid_extensions`"""
    display_signal=pyqtSignal(object)
    files_changed=pyqtSignal()  # files added / removed: the batch checks (duration, framerate) are redone

    def __init__(self, parent=None, valid_extensions=()):
        super().__init__(parent)
        self.setDragEnabled(True)
        self.setAcceptDrops(True)

        self.valid_extensions = tuple(ext.lower() for ext in valid_extensions)  # () = no filter
        self.text_box = None  # Placeholder for text box widget
        self.files_list=[]
        self.file_items = {}  # Dictionary to track items by file path
        self.file_info = {}  # {file path: info text (size, duration, framerate...)} shown at the top of the tooltip

    def set_file_info(self, file_path, info_text):
        self.file_info[file_path] = info_text

    def is_valid_file(self, path):
        return not self.valid_extensions or path.lower().endswith(self.valid_extensions)

    def expand_paths(self, paths):
        """Dropped paths -> valid files (folders are walked), sorted by folder then name, without duplicates"""
        found = []
        for path in sorted(paths, key=lambda x: (os.path.dirname(x), os.path.basename(x))):
            if os.path.isdir(path):
                for root, dirs, files in os.walk(path):
                    dirs.sort()
                    found.extend(os.path.join(root, name) for name in sorted(files)
                                 if self.is_valid_file(name))
            elif self.is_valid_file(path):
                found.append(path)
        existing = {self.item(row).text() for row in range(self.count())}
        return [path for path in dict.fromkeys(found) if path not in existing]

    def add_dropped_paths(self, paths):
        """Add the valid files among `paths`; returns the added files (the others are ignored, with a log line)"""
        added = []
        for file_path in self.expand_paths(paths):
            self.add_file_item(file_path)
            self.files_list.append(file_path)
            added.append(file_path)
        ignored = [p for p in paths if not os.path.isdir(p) and not self.is_valid_file(p)]
        if ignored:
            log.warning("ignored (not a %s file): %s", "/".join(self.valid_extensions), ignored)
        if added:
            self.files_changed.emit()
        return added

    # handle drag enter event
    def dragEnterEvent(self, event: QDragEnterEvent):
        # accept drag if it has URLs (files)
        if event.mimeData().hasUrls():
            event.accept()
        else:
            event.ignore()

    # handle drag move event
    def dragMoveEvent(self, event: QDragEnterEvent):
        # accept drag if it has URLs (files)
        if event.mimeData().hasUrls():
            event.accept()
        else:
            event.ignore()

    # handle drop event
    def dropEvent(self, event: QDropEvent):
        # check for URLs (files)
        if event.mimeData().hasUrls():
            added = self.add_dropped_paths([url.toLocalFile() for url in event.mimeData().urls()])
            event.accept()

            if added:
                _dbg("Emitting signal...")
                self.display_signal.emit(self.item(0))
        else:
            event.ignore()

    def add_file_item(self, file_path):
        """Add a file item to the list"""
        item = QListWidgetItem(file_path)
        self.addItem(item)
        self.file_items[file_path] = item
        return item

    def set_warning_icon(self, file_path, has_warning=True, tooltip_text=""):
        """Set or remove warning icon for a specific file"""
        if file_path in self.file_items:
            item = self.file_items[file_path]
            info = self.file_info.get(file_path, "")
            if has_warning:
                # Use built-in warning icon
                item.setIcon(self.style().standardIcon(self.style().SP_MessageBoxWarning))
                message = "Warning: " + (tooltip_text or "This file has an issue")
            else:
                # Use built-in OK/checkmark icon
                item.setIcon(self.style().standardIcon(self.style().SP_DialogApplyButton))
                message = tooltip_text
            item.setToolTip("\n".join(part for part in (info, message) if part))

    def contextMenuEvent(self, event):
        # Create a context menu
        menu = QMenu(self)

        # Add actions to the context menu
        delete_action = QAction('Delete Selected', self)
        clear_action = QAction('Clear All', self)

        # Connect actions to their respective slots
        delete_action.triggered.connect(self.delete_selected)
        clear_action.triggered.connect(self.clear_all)

        # Create a text box (QLineEdit) inside the menu
        self.text_box = QLineEdit()
        self.text_box.setPlaceholderText("Enter text...")
        self.text_box_action = QWidgetAction(self)
        self.text_box_action.setDefaultWidget(self.text_box)

        # Add actions to the context menu
        menu.addAction(delete_action)
        menu.addAction(clear_action)
        menu.addAction(self.text_box_action)

        # Show the context menu at the cursor position
        menu.exec_(event.globalPos())

    def delete_selected(self):
        # Delete selected item(s)
        for item in self.selectedItems():
            self.file_items.pop(item.text(), None)
            self.takeItem(self.row(item))
        self.files_changed.emit()

    def clear_all(self):
        # Clear the entire list
        self.clear()
        self.files_list.clear()
        self.file_items.clear()
        self.files_changed.emit()


class DotManager(QObject):
    """Manage dots and labels on the image."""
    dot_name_Changed = pyqtSignal(str, str)  # Signal emits old name and new name

    def __init__(self, ui, plot_widget,nodes_names_user):
        super().__init__()  # Correct QObject initialization
        self.plot_widget = plot_widget
        self.dots = []  # List of dots (ScatterPlotItem)
        self.labels = []  # List of text labels
        self.data = []  # Store dot data (positions and names)
        self.nodes_names_user = nodes_names_user
        self.ui=ui

    def add_dot(self, x, y, xoffset,yoffset,ref_name, name=""):
        """Add a dot at the specified position with an optional name."""
        self.data.append({"x": x, "y": y, "name": name, "real name":ref_name})

        # Add the dot to the scatter plot
        scatter = pg.ScatterPlotItem(pen=None, brush=pg.mkBrush(90,200,255), size=16)
        scatter.setData([x], [y])
        scatter.sigClicked.connect(self.on_dot_clicked)
        self.plot_widget.addItem(scatter)
        self.dots.append(scatter)

        # Add the label near the dot
        label = pg.TextItem(name, anchor=(xoffset, yoffset), color=(90,200,255))
        label.setPos(x, y)
        self.plot_widget.addItem(label)
        self.labels.append(label)

    def hide_all_dots(self):
        """Hide all dots and labels."""
        for scatter in self.dots:
            scatter.setVisible(False)
        for label in self.labels:
            label.setVisible(False)

    def show_all_dots(self):
        """Show all dots and labels."""
        for scatter in self.dots:
            scatter.setVisible(True)
        for label in self.labels:
            label.setVisible(True)

    def on_dot_clicked(self, scatter, points):
        """Handle clicking on a dot to rename it."""
        # Find the clicked dot's index
        point = points[0]
        x, y = point.pos()
        for i, dot_data in enumerate(self.data):
            if dot_data["x"] == x and dot_data["y"] == y:
                # Prompt the user for a new name
                ref_name=dot_data["real name"]
                # new_name, ok = QInputDialog.getText(None, "Rename Dot", f"Enter new name for dot ({x}, {y}):", text=dot_data["name"])
                new_name, ok = QInputDialog.getItem(self.ui, "Rename Dot", f"Enter new name for dot {ref_name}:", self.nodes_names_user, 0, False)

                if ok and new_name:
                    # Update the name in the data
                    dot_data["name"] = new_name

                    # Update the corresponding label
                    self.labels[i].setText(new_name)
                    self.dot_name_Changed.emit(ref_name, new_name)  # Emit signal
                break

    def clear_all_dots(self):
        """Remove all dots and their labels from the plot."""
        for dot in self.dots:
            self.plot_widget.removeItem(dot)  # Remove dots from plot
        for label in self.labels:
            self.plot_widget.removeItem(label)  # Remove labels from plot

        self.dots.clear()
        self.labels.clear()
        self.data.clear()  # Reset stored data


class ImageViewer(QWidget):
    """Main viewer for displaying the image and interacting with dots."""
    def __init__(self,dot_manager):
        super().__init__()
        self.layout = QVBoxLayout(self)
        # Set tooltip for the entire widget
        self.setToolTip("Image viewer")
        # PyQtGraph graphics layout
        self.win = pg.GraphicsLayoutWidget()
        self.layout.addWidget(self.win)

        # Add an image item to display the image
        self.plot_widget = self.win.addPlot()
        self.plot_widget.getViewBox().setAspectLocked(True)  # Lock aspect ratio

        # Load and display the image
        self.img = pg.ImageItem()

        self.plot_widget.addItem(self.img)

        # ROI (Region of Interest)
        self.roi = pg.ROI([0, 0], [10, 10], movable=True, resizable=True)
        self.roi.setPen(pg.mkPen(color=(0,255,0), width=2))
        self.roi.addScaleHandle([1, 1], [0, 0])
        self.roi.addScaleHandle([0, 0], [1, 1])
        self.roi.addScaleHandle([1, 0], [0, 1])
        self.roi.addScaleHandle([0, 1], [1, 0])

        self.plot_widget.addItem(self.roi)


class DragDropButton(QPushButton):
    display_signal=pyqtSignal(object)

    def __init__(self, text, tab_widget, target_tab_index, list_widget):
        super().__init__(text)
        self.setAcceptDrops(True)
        self.tab_widget = tab_widget
        self.target_tab_index = target_tab_index
        self.list_widget = list_widget
        self.files_list=[]

    def dragEnterEvent(self, event: QDragEnterEvent):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event: QDropEvent):
        if event.mimeData().hasUrls():
            self.tab_widget.setCurrentIndex(self.target_tab_index)  # Activate tab
            added = self.list_widget.add_dropped_paths([url.toLocalFile() for url in event.mimeData().urls()])
            self.files_list.extend(added)

            if added:
                _dbg("Emitting signal...")
                self.display_signal.emit(self.list_widget.item(0))


class SplashScreen(QWidget):

    launchSignal=pyqtSignal()

    def __init__(self):
        super().__init__()

        # dedicated pool: Qt itself uses QThreadPool.globalInstance() (image conversion, GIF decoding...),
        # the GUI freezes if our workers occupy every thread of that global pool
        self.thread_pool = QThreadPool(self)
        self.thread_pool.setMaxThreadCount(self.get_optimal_thread_count())

        self.active_workers = 0  # Track active workers for UI updates

        # default values --------------------------------------------------------
        self.template_file=None
        self.roi_pos=None
        self.roi_size=None
        self.default_freezing_min_duration=0.5
        self.default_framerate = 25
        self.default_framediff_noise = 18
        self.default_median_filter = 1
        self.median_filter_value = None
        self.default_pixel_size = 1
        self.default_pixel_unit = "pix"
        self.pixel_template_isLoaded = False
        self.nodes_template_isLoaded = False

        self.freezing_threshold = "None"

        self.valid_video_extensions = ('.mp4', '.avi', '.mkv', '.mov', '.flv', '.wmv', '.mpeg')
        self.valid_track_extensions = ('.csv',)

        self.nodes_dict={"nose":"nose",
                         "ear_left":"ear_left",
                         "ear_right":"ear_right",
                         "hip_left":"hip_left",
                         "hip_right":"hip_right",
                         "tail_root":"tail_root"}
        self.diff_values_per_video={}
        self.pix_freezing_values_dict_list=[]
        self.track_thresholds_nodes=[]
        self.track_node_dict={}
        self.nodes_freezing_values_dict_list=[]
        self.ref_duration_for_bin_calculation = None
        self.start_frames = {}  # {file path: first analysed frame} (videos and tracks), 0 when missing
        self.displayed_video = None  # path of the video shown in the preview
        self.nodes_map_ready = False  # True once the nodes names of the batch are set (not refreshed by later double-clicks)
        self._video_nb_frames = {}  # {video path: frame count}, filled by check_video_parameters
        self._video_params_cache = {}  # {(path, mtime): parameters}
        self._track_frame_idx_cache = {}
        self._track_shape_cache = {}  # {(path, tracker, mtime): (rows, columns)}
        self._pix_context = {}
        #------------------------------------------------------------------------
        # r'modules\Imagys_blue\freezed_mouse-4-112.jpg'
        icon_path=os.path.join("Imagys_blue",'freezed_mouse.ico')
        img_path=os.path.join("Imagys_blue",'video_icon.PNG')
        self.icon_video=resource_path(img_path)
        img_path=os.path.join("Imagys_blue",'video_icon_50.png')
        self.icon_video_50=resource_path(img_path)
        img_path=os.path.join("Imagys_blue",'track_icon.PNG')
        self.icon_track=resource_path(img_path)
        img_path=os.path.join("Imagys_blue",'track_icon_50w.png')
        self.icon_track_50=resource_path(img_path)
        img_path=os.path.join("Imagys_blue",'thresh_framediff.PNG')
        self.icon_thresh_framediff=resource_path(img_path)
        img_path=os.path.join("Imagys_blue",'roi_button40.png')
        self.icon_roi=resource_path(img_path)
        img_path=os.path.join("Imagys_blue",'mouse_nodes.png')
        self.map_nodes_picture=resource_path(img_path)
        img_path=os.path.join("Imagys_blue",'cpu_50.png')
        self.icon_multiproc=resource_path(img_path)
        img_path=os.path.join("Imagys_blue",'freezDuration_50c.png')
        self.icon_freezDuration=resource_path(img_path)
        img_path=os.path.join("Imagys_blue",'pixel_scale.png')
        self.icon_pixelSize=resource_path(img_path)

        self.icon_path = resource_path(icon_path)
        self.setWindowIcon(QIcon(self.icon_path))
        self.setWindowTitle("Freezing Point")
        self.setGeometry(100, 100, 900, 400)

        gif_path=resource_path(os.path.join("Imagys_blue","iced_mouse_progress.gif"))

        #---------------------------------------------------------------------------------

        self.freezing_min_duration=self.default_freezing_min_duration

        self.videoCap=None
        self.video_codec=None
        self.video_width=None
        self.video_height=None
        self.video_fps=self.default_framerate
        self.video_nbFrames=None
        self.video_pixelSize=1
        self._scale_segment = None  # pg.LineSegmentROI used to calibrate the pixel size

        self.file_type=None #can be "videos" or "tracks"
        # A dictionary to store dot data (position and names)
        self.dot_data = {}
        self.plot_nodes_dict={}

        self.dot_manager = DotManager(self,plot_widget=None, nodes_names_user=None)
        # Connect the signal from DotManager to ListManager's update method
        self.dot_manager.dot_name_Changed.connect(self.dot_clicked_update_name)

        self.tracks_analyzer=tracks_analysis.Nodes_Tracks_Analyzer()

        #----------------------------------------------------------------------
        #-----------------------------------------------------left part - panel

        # creating a video QListWidget
        self.videos_listWidget = CustomListWidget(self, self.valid_video_extensions)
        self.videos_listWidget.setItemDelegate(OverlayProgressDelegate())
        # enabling drag and drop
        self.videos_listWidget.setAcceptDrops(True)
        self.setAcceptDrops(True)
        # setting drag mode
        self.videos_listWidget.setDragDropMode(QListWidget.DropOnly)
        self.videos_listWidget.itemDoubleClicked.connect(self.display_video)
        self.videos_listWidget.display_signal.connect(self.display_video)

        # creating a tracks QListWidget
        self.tracks_listWidget = CustomListWidget(self, self.valid_track_extensions)
        self.tracks_listWidget.setItemDelegate(OverlayProgressDelegate())

        # enabling drag and drop
        self.tracks_listWidget.setAcceptDrops(True)
        self.setAcceptDrops(True)
        # setting drag mode
        self.tracks_listWidget.setDragDropMode(QListWidget.DropOnly)
        self.tracks_listWidget.itemDoubleClicked.connect(self.nodes_map_activation)
        self.tracks_listWidget.display_signal.connect(self.nodes_map_activation)

        def dropEvent(self, event: QDropEvent):
            # check for URLs (files)
            if event.mimeData().hasUrls():
                # iterate over dropped URLs
                for url in event.mimeData().urls():
                    # convert URL to local file path and add to list
                    file_path = url.toLocalFile()
                    self.addItem(file_path)
                event.accept()

            else:
                event.ignore()

        #-------------------------------------------------------------------panel1
        self.tabs=QTabWidget()

        videos_label = QLabel("Videos")
        videos_label.setAlignment(Qt.AlignCenter)
        videos_label.setStyleSheet(''' font-size: 18px; ''')
        videos_label.setMaximumHeight(50)
        tracks_label = QLabel("Tracks")
        tracks_label.setAlignment(Qt.AlignCenter)
        tracks_label.setStyleSheet(''' font-size: 18px; ''')

        videos_btn = DragDropButton(None,self.tabs, 1, self.videos_listWidget)
        videos_btn.setIcon(QIcon(self.icon_video))
        videos_btn.setIconSize(QSize(110, 110))
        videos_btn.setFixedWidth(120)
        videos_btn.setFixedHeight(120)
        videos_btn.clicked.connect(self.activate_panel_2)
        videos_btn.display_signal.connect(self.display_video)

        tracks_btn = DragDropButton(None,self.tabs, 2, self.tracks_listWidget)
        tracks_btn.setIcon(QIcon(self.icon_track))
        tracks_btn.setIconSize(QSize(110, 110))
        tracks_btn.setFixedWidth(120)
        tracks_btn.setFixedHeight(120)
        tracks_btn.clicked.connect(self.activate_panel_3)
        tracks_btn.display_signal.connect(self.nodes_map_activation)

        #---------------------------------------------------------------------------------------
        # parameters buttons/icons --------------------------------------------------------------------

        miniSlider_style_sheet="""
                                    QSlider::groove:horizontal {{
                                        border: 1px solid rgb(90,200,255);
                                        height: 6px;
                                        border-radius: 4px;
                                        }}
                                    QSlider::handle:horizontal {{
                                        background: rgb(15,75,110);
                                        width: 10px;
                                        margin: -1px -1px;
                                        border: 1px solid #5555ff;
                                        border-radius: 4px;
                                        }}
                                    QSlider::handle:horizontal:hover{{
                                        border-color: rgb(90,200,255);
                                        border-radius: 4px;
                                        background-color: rgb(40,110,130);
                                        }}
                                    QSlider::sub-page:horizontal {{
                                        border-radius: 4px;
                                        background: rgb(120,230,160);
                                        }}
                                """

        backslash_char = "\\"
        self.video_track_btn=QPushButton()
        self.video_track_btn.setStyleSheet(f"""
                                          QPushButton{{
                                              font-size: 18px;
                                              background-image: url("{self.icon_video_50.replace(backslash_char, '/')}");
                                              background-position: center;
                                              background-repeat: no-repeat;
                                            }}
        """)
        self.video_track_btn.setFixedWidth(50)
        self.video_track_btn.setFixedHeight(50)
        self.video_track_btn.setToolTip("source for analysis : videos")

        self.fps_btn = QPushButton()
        self.fps_btn.setText(f"{self.default_framerate}\nfps")
        self.fps_btn.setStyleSheet(''' font-size: 16px; ''')
        self.fps_btn.setFixedWidth(50)
        self.fps_btn.setFixedHeight(50)
        self.fps_btn.setCheckable(True)
        self.fps_btn.setChecked(False)
        self.fps_btn.setToolTip("framerate : fps")
        self.fps_btn.clicked.connect(self.update_fps)

        self.fps_slider=QSlider(Qt.Horizontal)
        self.fps_slider.setMaximumWidth(48)
        self.fps_slider.setEnabled(False)
        self.fps_slider.setVisible(False)
        self.fps_slider.setMinimum(1)
        self.fps_slider.setMaximum(200)
        self.fps_slider.setPageStep(1)
        self.fps_slider.setValue(self.default_framerate)
        self.fps_slider.valueChanged.connect(self.update_fps)
        self.fps_slider.setStyleSheet(miniSlider_style_sheet)
        splitter_fps=QSplitter(Qt.Vertical)
        splitter_fps.addWidget(self.fps_btn)
        splitter_fps.addWidget(self.fps_slider)

        self.multi_proc_btn=QPushButton()
        self.multi_proc_btn.setStyleSheet(f"""
                                          QPushButton{{
                                              font-size: 18px;
                                              background-image: url("{self.icon_multiproc.replace(backslash_char, '/')}");
                                              background-position: center;
                                              background-repeat: no-repeat;
                                            }}

        """)
        self.multi_proc_btn.setFixedWidth(50)
        self.multi_proc_btn.setFixedHeight(50)
        self.multi_proc_btn.setCheckable(True)
        self.multi_proc_btn.setChecked(True)
        self.multi_proc_btn.setToolTip("multiprocessing")

        self.freezing_duration_btn=QPushButton()
        self.freezing_duration_btn.setText(f"\n{self.freezing_min_duration}s")
        self.freezing_duration_btn.setStyleSheet(f"""
                                          QPushButton{{
                                              font-size: 12px;
                                              font-weight: bold;
                                              color: rgb(20,50,80);
                                              background-image: url("{self.icon_freezDuration.replace(backslash_char, '/')}");
                                              background-position: center;
                                              background-repeat: no-repeat;
                                            }}

        """)
        self.freezing_duration_btn.setFixedWidth(50)
        self.freezing_duration_btn.setFixedHeight(50)
        self.freezing_duration_btn.setCheckable(True)
        self.freezing_duration_btn.setChecked(False)
        self.freezing_duration_btn.setToolTip("min. freezing duration")
        self.freezing_duration_btn.clicked.connect(self.update_freezDuration)

        self.freezing_duration_slider=QSlider(Qt.Horizontal)
        self.freezing_duration_slider.setMaximumWidth(48)
        self.freezing_duration_slider.setEnabled(False)
        self.freezing_duration_slider.setVisible(False)
        self.freezing_duration_slider.setMinimum(2)
        self.freezing_duration_slider.setMaximum(20)
        self.freezing_duration_slider.setPageStep(1)
        self.freezing_duration_slider.setValue(int(self.freezing_min_duration*10))
        self.freezing_duration_slider.valueChanged.connect(self.update_freezDuration)
        self.freezing_duration_slider.setStyleSheet(miniSlider_style_sheet)
        splitter_duration=QSplitter(Qt.Vertical)
        splitter_duration.addWidget(self.freezing_duration_btn)
        splitter_duration.addWidget(self.freezing_duration_slider)

        self.pixel_size_btn=QPushButton()
        self.pixel_size_btn.setText(f"\n{self.default_pixel_size}{self.default_pixel_unit}")
        self.pixel_size_btn.setStyleSheet(''' font-size: 16px; ''')
        self.pixel_size_btn.setStyleSheet(f"""
                                          QPushButton{{
                                              background-image: url("{self.icon_pixelSize.replace(backslash_char, '/')}");
                                              background-position: center;
                                              background-repeat: no-repeat;
                                            }}

        """)
        self.pixel_size_btn.setFixedWidth(50)
        self.pixel_size_btn.setFixedHeight(50)
        self.pixel_size_btn.setToolTip("pixel size")

        # Hidden settings
        self.freezing_threshold_label=QLabel('Freezing threshold')
        self.freezing_threshold_value_label=QLabel(str(self.freezing_threshold))
        splitter_freezThresh=QSplitter()
        splitter_freezThresh.addWidget(self.freezing_threshold_label)
        splitter_freezThresh.addWidget(self.freezing_threshold_value_label)

        #-populate panels
        #-------------------------------------------------------------panel2-videos
        #Label for listview
        self.videos_listWidget_label=QLabel("Load videos files")
        #btn load data
        self.video_load_btn=QPushButton('...')
        self.video_load_btn.clicked.connect(self.load_video_inList)
        load_video_splitter=QSplitter()
        load_video_splitter.addWidget(self.videos_listWidget_label)
        load_video_splitter.addWidget(self.video_load_btn)

        template_video_btn = QPushButton("Load template")
        template_video_btn.setFixedHeight(40)
        template_video_btn.clicked.connect(self.load_pixel_template)

        #-------------------------------------------------------------panel3-tracks

        #Label for listview
        self.tracks_listWidget_label=QLabel("Load tracks files")
        #btn load data
        self.track_load_btn=QPushButton('...')
        self.track_load_btn.setMaximumHeight(30)
        self.track_load_btn.clicked.connect(self.load_resultFile_inList)

        # map nodes table

        # Create QTableWidget
        self.nodes_map_tableWidget = QTableWidget()
        self.nodes_map_tableWidget.setMaximumWidth(210)
        self.nodes_map_tableWidget.setMinimumWidth(210)
        self.nodes_map_tableWidget.setMinimumHeight(150)
        self.nodes_map_tableWidget.verticalHeader().setVisible(False)
        self.nodes_map_tableWidget.setColumnCount(2)  # Set number of columns
        self.nodes_map_tableWidget.setHorizontalHeaderLabels(["required bodyparts", "user defined"])
        self.nodes_map_tableWidget.setSizeAdjustPolicy(QAbstractScrollArea.AdjustToContents)
        self.nodes_map_tableWidget.resizeColumnsToContents()

        label_minWidth=50
        label_maxHeight=30

        #select deeplabcut or sleap files
        self.tracker_software_comboBox= QComboBox()
        self.tracker_software_comboBox.addItem("Select track software...")
        self.tracker_software_comboBox.addItem("DeepLabCut")
        self.tracker_software_comboBox.addItem("SLEAP")

        #pixel size
        splitter_pixelSize=QSplitter()
        self.pixel_size_label = QLabel(splitter_pixelSize)
        self.pixel_size_label.setText("pixel size :")
        self.pixel_size_label.setMinimumWidth(label_minWidth)
        self.pixel_size_label.setMaximumHeight(label_maxHeight)

        self.pixel_size_text = QLineEdit(splitter_pixelSize)
        self.pixel_size_text.setMaximumWidth(80)
        self.pixel_size_text.setText(str(1))
        self.pixel_size_unit_comboBox= QComboBox(splitter_pixelSize)
        self.pixel_size_unit_comboBox.addItem("pixel")
        self.pixel_size_unit_comboBox.addItem("mm")
        self.pixel_size_btn.clicked.connect(self.calibrate_pixel_size)
        self.pixel_size_text.editingFinished.connect(self.sync_pixel_size)
        self.pixel_size_unit_comboBox.currentTextChanged.connect(self.sync_pixel_size)

        template_track_btn = QPushButton("Load template")
        template_track_btn.setFixedHeight(40)
        template_track_btn.clicked.connect(self.load_track_template)

        #-----------------------------------------------------------------right part

        self.timeLine_slider=QSlider(Qt.Horizontal)
        self.timeLine_slider.valueChanged.connect(self.play_frame)
        # current position / duration of the displayed video, next to the slider
        self.time_position_label = QLabel("")
        self.time_position_label.setMinimumWidth(190)
        self.time_position_label.setToolTip("current time / video duration (frame / number of frames)")
        self.displayed_fps = 0  # real framerate of the displayed video
        slider_container = QWidget()
        slider_layout = QHBoxLayout(slider_container)
        slider_layout.setContentsMargins(0, 0, 0, 0)
        slider_layout.addWidget(self.timeLine_slider, 1)
        slider_layout.addWidget(self.time_position_label)

        logo_path=os.path.join("Imagys_blue","freezed_mouse-4crop.jpg")
        icecube_picture = resource_path(logo_path)
        logo_img = cv2.imread(icecube_picture)
        logo_img=cv2.cvtColor(logo_img, cv2.COLOR_BGR2RGB)
        tlogo_img=cv2.transpose(logo_img[::-1,:])

        # ----------------------------------------------imageView -
        # Initialize DotManager to manage dots
        self.imageView=ImageViewer(self.dot_manager)
        self.imageView.img.setImage(tlogo_img)
        # Attach the external DotManager instance
        self.dot_manager.plot_widget = self.imageView.plot_widget  # Link the plot widget to the DotManager

        #----------------------------------------------------------------------

        #---------------------------------------------------------------process & check
        self.process_btn=QPushButton("Process")
        self.process_btn.setFixedHeight(60)
        self.process_btn.clicked.connect(self.freezing_analysis)
        check_btn=QPushButton("Check")
        check_btn.clicked.connect(self.start_main_software)

        # animated GIF displayed in the preview (pyqtgraph) while processing
        self.iceCube_gif = QMovie(gif_path)
        self.iceCube_gif.frameChanged.connect(self._update_progress_overlay)
        self.progress_overlay = pg.ImageItem()
        self.progress_overlay.setZValue(100)   # above the preview image and the ROI
        self.progress_overlay.setVisible(False)
        self.imageView.plot_widget.addItem(self.progress_overlay)

        #------------------------------------------------------------------------------LAYOUT
        # Layouts
        main_layout = QVBoxLayout()
        horizontal_layout = QHBoxLayout()

        container_left = QWidget()
        container_right = QWidget()
        left_layout = QVBoxLayout(container_left)
        right_layout = QVBoxLayout(container_right)

        self.panel_1 = QWidget()
        panel_1_layout = QGridLayout()
        self.panel_1.setLayout(panel_1_layout)

        video_container = QWidget()
        video_layout = QVBoxLayout(video_container)
        video_layout.addWidget(videos_label)
        video_layout.addWidget(videos_btn)
        video_layout.setAlignment(Qt.AlignCenter)

        track_container = QWidget()
        track_layout = QVBoxLayout(track_container)
        track_layout.addWidget(tracks_label)
        track_layout.addWidget(tracks_btn)
        track_layout.setAlignment(Qt.AlignCenter)

       # Add stretch factors to center the buttons
        panel_1_layout.setColumnStretch(0, 1)  # Left stretch
        panel_1_layout.setColumnStretch(1, 0)  # Video column (no stretch)
        panel_1_layout.setColumnStretch(2, 1)  # Middle stretch
        panel_1_layout.setColumnStretch(3, 0)  # Track column (no stretch)
        panel_1_layout.setColumnStretch(4, 1)  # Right stretch

        panel_1_layout.setRowStretch(0, 1)     # Top stretch
        panel_1_layout.setRowStretch(1, 0)     # Content row (no stretch)
        panel_1_layout.setRowStretch(2, 1)     # Bottom stretch

        # Add the containers to the grid
        panel_1_layout.addWidget(video_container, 1, 1)
        panel_1_layout.addWidget(track_container, 1, 3)

        # parameters buttons/icons --------------------------------------------------------------------

        # parameters_group_
        splitter_parameters=QSplitter(Qt.Horizontal)
        splitter0=QSplitter()
        splitter_parameters.addWidget(splitter0)
        splitter_parameters.addWidget(self.video_track_btn)
        splitter1=QSplitter()
        splitter_parameters.addWidget(splitter1)
        splitter_parameters.addWidget(splitter_fps)
        splitter2=QSplitter()
        splitter_parameters.addWidget(splitter2)
        splitter_parameters.addWidget(self.pixel_size_btn)
        splitter3=QSplitter()
        splitter_parameters.addWidget(splitter3)
        splitter_parameters.addWidget(splitter_duration)
        splitter4=QSplitter()
        splitter_parameters.addWidget(splitter4)
        splitter_parameters.addWidget(self.multi_proc_btn)

        self.panel_2 = QWidget() # method pixel
        panel_2_layout = QGridLayout()
        self.panel_2.setLayout(panel_2_layout)
        self.panel_2.setAcceptDrops(True)
        splitterbetween=QSplitter()
        panel_2_layout.addWidget(load_video_splitter,1,0)
        panel_2_layout.addWidget(self.videos_listWidget,2,0,1,3)
        panel_2_layout.addWidget(template_video_btn,4,0)

        self.panel_3 = QWidget() # method track
        panel_3_layout = QGridLayout()
        self.panel_3.setLayout(panel_3_layout)
        self.panel_3.setAcceptDrops(True)
        load_track_splitter=QSplitter()
        load_track_splitter.addWidget(self.tracks_listWidget_label)
        load_track_splitter.addWidget(self.track_load_btn)

        panel_3_layout.addWidget(load_track_splitter,1,0)
        panel_3_layout.addWidget(self.tracks_listWidget,2,0,1,3)
        panel_3_layout.addWidget(self.nodes_map_tableWidget,3,0,2,1)
        panel_3_layout.addWidget(self.tracker_software_comboBox,3,1)
        panel_3_layout.addWidget(splitter_pixelSize,4,1)
        panel_3_layout.addWidget(template_track_btn,5,0,1,3)
        #-----------------------------------------------------panel4
        self.panel_4 = QWidget() # settings
        panel_4_layout = QGridLayout()
        self.panel_4.setLayout(panel_4_layout)
        panel_4_layout.addWidget(splitter_freezThresh)

        #-----------------------------------------------------------------

        self.frameDiff_noise_btn=QPushButton()
        self.frameDiff_noise_btn.setStyleSheet(f"""
                                          QPushButton{{
                                              font-size: 18px;
                                              background-image: url("{self.icon_thresh_framediff.replace(backslash_char, '/')}");
                                              background-position: center;
                                              background-repeat: no-repeat;
                                            }}
                                          QPushButton:checked{{
                                              background-color: rgb(58,69,85);
                                              border-color: rgb(90,200,255);
                                              color: rgb(120,230,160);
                                            }}
        """)

        self.frameDiff_noise_btn.setFixedWidth(30)
        self.frameDiff_noise_btn.setFixedHeight(30)
        self.frameDiff_noise_btn.setCheckable(True)
        self.frameDiff_noise_btn.setChecked(False)
        self.frameDiff_noise_btn.setToolTip("noise threshold")
        self.frameDiff_noise_btn.clicked.connect(self.update_noiseThresh)

        dark_noise_threshold_label= QLabel("Background level")
        self.dark_noise_threshold_spinbox= QSpinBox(value=18, singleStep=1, minimum=0,maximum=100)
        self.dark_noise_threshold_spinbox.setMinimumWidth(50)
        self.dark_noise_threshold_spinbox.setMaximumWidth(50)
        self.dark_noise_threshold_spinbox.setMaximumHeight(30)
        self.dark_noise_threshold_spinbox.valueChanged.connect(self.update_noiseThresh)

        self.check_bkg_level_btn = QPushButton("test")
        self.check_bkg_level_btn.setMaximumHeight(30)
        self.check_bkg_level_btn.clicked.connect(self.calculate_background_level)

        median_filter_size_label= QLabel("Noise filtering")
        self.median_filter_size_comboBox = QComboBox()
        self.median_filter_size_comboBox.addItem("Gentle")
        self.median_filter_size_comboBox.addItem("Moderate")
        self.median_filter_size_comboBox.addItem("Strong")
        self.median_filter_size_comboBox.addItem("Heavy")
        self.median_filter_size_comboBox.addItem("No filter")
        self.median_filter_size_comboBox.activated.connect(self.update_median_filter)

        self.noise_container = QWidget()
        self.noise_container.setMinimumWidth(80)
        noise_layout = QHBoxLayout(self.noise_container)
        noise_layout.setAlignment(Qt.AlignCenter)

        empty_separator_label= QLabel("   |   ")

        noise_layout.addWidget(dark_noise_threshold_label)
        noise_layout.addWidget(self.frameDiff_noise_btn)
        noise_layout.addWidget(self.dark_noise_threshold_spinbox)
        noise_layout.addWidget(self.check_bkg_level_btn)
        noise_layout.addWidget(empty_separator_label)
        noise_layout.addWidget(median_filter_size_label)
        noise_layout.addWidget(self.median_filter_size_comboBox)

        # analysis window: start frame (per file) and duration (same for the batch), under the filtering options
        range_label = QLabel("Analysis start")
        self.start_frame_btn = QPushButton("Set start frame")
        self.start_frame_btn.setMaximumHeight(30)
        self.start_frame_btn.setToolTip("Use the frame displayed in the preview as the first frame analysed for this video")
        self.start_frame_btn.clicked.connect(self.set_start_from_preview)
        self.start_frame_spinbox = QSpinBox(value=0, singleStep=1, minimum=0, maximum=10_000_000)
        self.start_frame_spinbox.setMinimumWidth(80)
        self.start_frame_spinbox.setMaximumHeight(30)
        self.start_frame_spinbox.setToolTip("First frame analysed for the selected file (videos: the one displayed, tracks: the selected one)")
        self.start_frame_spinbox.valueChanged.connect(self.start_frame_changed)
        self.start_time_label = QLabel("= 00:00.0")
        duration_label = QLabel("Duration (mm:ss)")
        self.analysis_duration_edit = QLineEdit("00:00")
        self.analysis_duration_edit.setMaximumWidth(60)
        self.analysis_duration_edit.setMaximumHeight(30)
        self.analysis_duration_edit.setAlignment(Qt.AlignCenter)
        self.analysis_duration_edit.setValidator(QRegularExpressionValidator(QRegularExpression(r"\d{1,3}:[0-5]\d")))
        self.analysis_duration_edit.setToolTip("Analysed duration from the start frame, same for all the files (00:00 = until the end)")

        self.range_container = QWidget()
        range_layout = QHBoxLayout(self.range_container)
        range_layout.setAlignment(Qt.AlignCenter)
        range_layout.addWidget(range_label)
        range_layout.addWidget(self.start_frame_btn)
        range_layout.addWidget(self.start_frame_spinbox)
        range_layout.addWidget(self.start_time_label)
        range_layout.addWidget(QLabel("   |   "))
        range_layout.addWidget(duration_label)
        range_layout.addWidget(self.analysis_duration_edit)
        self.tracks_listWidget.currentItemChanged.connect(lambda *_: self.refresh_start_widgets())
        # duration / framerate / length tests are done when the files are loaded (and redone when they change)
        self.videos_listWidget.files_changed.connect(self.check_loaded_files)
        self.tracks_listWidget.files_changed.connect(self.check_loaded_files)
        self.analysis_duration_edit.editingFinished.connect(self.check_loaded_files)
        self.tracker_software_comboBox.currentTextChanged.connect(lambda *_: self.check_loaded_files())

        self.tabs.addTab(self.panel_1,"    main    ")
        self.tabs.addTab(self.panel_2,"     pixel analysis     ")
        self.tabs.addTab(self.panel_3,"     track analysis     ")
        self.tabs.addTab(self.panel_4,"     settings     ")
        self.tabs.currentChanged.connect(self.tabChanged)

        #------------------------------------------------------------------

        right_layout.addWidget(self.imageView)
        right_layout.addWidget(slider_container)
        right_layout.addWidget(self.noise_container)
        right_layout.addWidget(self.range_container)

        splitter_process_check=QSplitter()
        splitter_process_check.addWidget(self.process_btn)
        splitter_process_check.addWidget(check_btn)

        left_layout.addWidget(self.tabs)

        splitter_main_layout=QSplitter(Qt.Horizontal)
        splitter_main_layout.addWidget(container_left)
        splitter_main_layout.addWidget(container_right)

        horizontal_layout.addWidget(splitter_main_layout)

        main_layout.addLayout(horizontal_layout)
        main_layout.addWidget(splitter_parameters)
        main_layout.addWidget(splitter_process_check)

        self.setLayout(main_layout)

        #----------------------------------------------------------------------------------------------

    def tabChanged(self,index: int):
        if index==0: self.activate_panel_1()
        elif index==1 : self.activate_panel_2()
        elif index==2 : self.activate_panel_3()

    def activate_panel_1(self):
        QTabWidget.setCurrentIndex(self.tabs, 0)
        self.noise_container.setVisible(False)
        self.range_container.setVisible(False)
        self.timeLine_slider.setEnabled(False)

    def activate_panel_2(self):
        QTabWidget.setCurrentIndex(self.tabs, 1)
        self.noise_container.setVisible(True)
        self.range_container.setVisible(True)
        self.timeLine_slider.setEnabled(True)
        self.refresh_start_widgets()

        backslash_char='\\'
        self.video_track_btn.setStyleSheet(f"""
                    QPushButton{{
                        font-size: 18px;
                        background-image: url("{self.icon_video_50.replace(backslash_char, '/')}");
                        background-position: center;
                        background-repeat: no-repeat;
                      }}
        """)

    def activate_panel_3(self):
        QTabWidget.setCurrentIndex(self.tabs, 2)
        self.noise_container.setVisible(False)
        self.range_container.setVisible(True)
        self.timeLine_slider.setEnabled(False)
        self.refresh_start_widgets()

        backslash_char='\\'
        self.video_track_btn.setStyleSheet(f"""
                    QPushButton{{
                        font-size: 18px;
                        background-image: url("{self.icon_track_50.replace(backslash_char, '/')}");
                        background-position: center;
                        background-repeat: no-repeat;
                      }}
        """)

    def hide_scatter(self):
        self.dot_manager.hide_all_dots()

    # ------------------------------------------------------------------ pixel size calibration
    def sync_pixel_size(self, *_):
        """
        Make the scale consistent everywhere: pixel_size_text (used for distance, speed...),
        self.video_pixelSize (read by FreezingPoint) and the label of pixel_size_btn.
        """
        try:
            size = float(self.pixel_size_text.text())
        except ValueError:
            size = self.video_pixelSize
            self.pixel_size_text.setText(str(size))
        if size <= 0:
            size = self.video_pixelSize
            self.pixel_size_text.setText(str(size))
        self.video_pixelSize = size
        unit = self.pixel_size_unit_comboBox.currentText()
        unit = self.default_pixel_unit if unit == "pixel" else unit
        self.pixel_size_btn.setText(f"\n{size:.3g}{unit}")

    def set_pixel_size(self, size, unit="mm"):
        """size = real length of one pixel, in `unit` (one of the pixel_size_unit_comboBox items)"""
        self.pixel_size_text.setText(f"{size:.6g}")
        index = self.pixel_size_unit_comboBox.findText(unit)
        if index >= 0:
            self.pixel_size_unit_comboBox.setCurrentIndex(index)
        self.sync_pixel_size()

    def _remove_scale_segment(self):
        if self._scale_segment is not None:
            self.imageView.plot_widget.removeItem(self._scale_segment)
            self._scale_segment = None

    def calibrate_pixel_size(self):
        """
        Pixel size from a known distance, in two clicks on pixel_size_btn:
        1st click: a segment is drawn on the preview frame (drag its ends on the known distance),
        2nd click: the real length is asked and pixel size = real length / segment length in pixels.
        """
        if self._scale_segment is None:
            if self.videoCap is None or self.imageView.img.image is None:
                QMessageBox.warning(self, "Pixel size", "Display a video frame first, then trace the segment on it.",
                                    QMessageBox.Ok)
                return
            width, height = self.imageView.img.image.shape[:2]
            self._scale_segment = pg.LineSegmentROI([[0.25 * width, height / 2], [0.75 * width, height / 2]],
                                                    pen=pg.mkPen((255, 200, 0), width=3))
            self.imageView.plot_widget.addItem(self._scale_segment)
            self.pixel_size_btn.setText("\nOK ?")
            self.pixel_size_btn.setToolTip("Drag the ends of the segment on a known distance, then click again")
            return

        # image coordinates = pixels (the display transposition does not change distances)
        points = [self._scale_segment.mapToParent(handle.pos()) for handle in self._scale_segment.getHandles()]
        length_pixels = float(np.hypot(points[1].x() - points[0].x(), points[1].y() - points[0].y()))
        self._remove_scale_segment()
        self.pixel_size_btn.setToolTip("pixel size")

        if length_pixels < 1:
            QMessageBox.warning(self, "Pixel size", "The segment is too short.", QMessageBox.Ok)
        else:
            real_length, ok = QInputDialog.getDouble(
                self, "Pixel size", f"Real length of the segment ({length_pixels:.1f} pixels), in mm:",
                10.0, 0.001, 1e6, 3)
            if ok:
                self.set_pixel_size(real_length / length_pixels, "mm")
                _dbg(f"pixel size: {real_length} mm / {length_pixels:.2f} pixels")
        self.sync_pixel_size()

    def nodes_map_activation(self,item):
        if self.nodes_map_ready:
            # nodes names are the same for the whole batch: keep them, just show the track panel
            self.activate_panel_3()
            return
        #create a list with user nodes names
        nodes_names_user=self.get_nodes_list(item.text())
        #display "mouse map" to map user nodes names and default nodes names
        #populate nodes_dict with user_nodes_names
        ref_nodes = list(self.nodes_dict.keys())
        self.nodes_dict = dict(zip(ref_nodes, nodes_names_user))
        self.activate_trackMode(nodes_names_user)

    def activate_trackMode(self,nodes_names_user):
        #reduce roi size to display nodes placement on mouse picture :
        self.imageView.roi.setSize([10, 10]) #tframe=cv2.transpose(frame[::-1,:]) for pyqtgraph
        self.imageView.roi.setPos([0, 0])
        self.imageView.setToolTip( "Click to interact with dots and rename nodes")
        #display mouse picture and draw nodes
        #get nodes map from dict in json file : self.nodes_dict
        required_nodes_list,user_nodes_list=self.update_nodes_table()

        if self.template_file is not None:
            self.map_nodes_display(user_nodes_list)

        else :
            self.map_nodes_display(nodes_names_user)

        self.nodes_map_ready = True
        self.activate_panel_3()

    def populate_nodes_map_table(self,nodes_list,user_nodes):
        if len(nodes_list)>0:
            while self.nodes_map_tableWidget.rowCount() > 0 :
                self.nodes_map_tableWidget.removeRow(0)
            # Add a new row at the bottom
            for row_position in range (len(nodes_list)):
                self.nodes_map_tableWidget.insertRow(row_position)
                # Populate the new row with values
                self.nodes_map_tableWidget.setItem(row_position, 0, QTableWidgetItem(nodes_list[row_position]))
                self.nodes_map_tableWidget.setItem(row_position, 1, QTableWidgetItem(user_nodes[row_position]))

    def map_nodes_display(self,nodes_names_user):
        """
        nodes_names_ref : nodes names list for code reference
        ["nose", "ear_left", "ear_right", "hip_left", "hip_right", "tail_root"]
        """
        #nodes_names_ref : nodes names list for code reference from nodes_dict
        nodes_names_ref = list(self.nodes_dict.keys())
        #load nodes on mouse picture
        map_nodes_img = cv2.imread(self.map_nodes_picture)
        map_nodes_img=cv2.cvtColor(map_nodes_img, cv2.COLOR_BGR2RGB)
        tmap_nodes_img=cv2.transpose(map_nodes_img[::-1,:])
        self.imageView.img.setImage(tmap_nodes_img)
        # Define dot positions and colors
        positions = [(220, 670), (100, 480), (310, 490), (190, 94), (430, 230), (400, 90)]
        offsets = [(0, 1.3), (1.2, 1.3), (0, 1.3), (1.2, -0.3), (0, 1.3), (0, 1.3)]
        # TODO : replace multi-color by just Imagysblue color (90,200,255)
        # TODO : delete all dots and labels to create new
        self.dot_manager.clear_all_dots()
        for ref_name,name, pos, offset in zip(nodes_names_ref,nodes_names_user,positions,offsets):
            # Add some example dots
            self.dot_manager.add_dot(pos[0], pos[1],offset[0],offset[1],ref_name, name)
        self.dot_manager.nodes_names_user=nodes_names_user

    # Function to handle dot clicks
    def dot_clicked_update_name(self,ref_name, new_name):

        for key_name, user_node_name in self.nodes_dict.items():  # for name, age in dictionary.iteritems():  (for Python 2.x)
            if key_name == ref_name:
                self.nodes_dict[key_name]=new_name
                _dbg(f"update dict {key_name} to {new_name}")
                self.update_nodes_table()

    def load_SLEAP_results_csv_file(self,result_file_path):
        # Load the CSV file
        df = pd.read_csv(result_file_path)
        #delete ".score" columns
        df.drop(df.columns[df.columns.str.contains('.score')], axis=1, inplace=True)
        #delete "track" column
        df.drop('track', axis=1, inplace=True)
        # Ensure 'frame_idx' is treated as an integer
        df['frame_idx'] = df['frame_idx'].astype(int)

        return df

    def load_DLC_results_csv_file(self,result_file_path):
        """ Load DLC CSV and convert it in a sleap like format"""
        # Step 1: Read only bodyparts + coords header (skip scorer)
        df = pd.read_csv(result_file_path, header=[1, 2])
        # Step 2: Flatten the MultiIndex columns: ("head", "x") → "head.x"
        df.columns = [f"{bodypart}.{coord}" for bodypart, coord in df.columns]
        df.drop(df.columns[df.columns.str.contains('.likelihood')], axis=1, inplace=True)
        # Step 3: Rename the first column to "frame_idx"
        df.rename(columns={df.columns[0]: "frame_idx"}, inplace=True)
        _dbg(df)

        return df

    def load_video_inList(self):
        self.file_type="videos"
        self.load_files_inList(self.videos_listWidget,self.valid_video_extensions)

        if len(self.videos_listWidget)>0 :
            first_item = self.videos_listWidget.item(0)  # Get the first item
            first_video_path = first_item.text()
            self.get_video_parameters(first_video_path)
            self.display_video(self.videos_listWidget.item(0))
            self.hide_scatter()
            self.panel_1.hide()
            self.panel_2.show()
            self.dot_manager.hide_all_dots()

    def load_resultFile_inList(self):
        self.load_files_inList(self.tracks_listWidget,self.valid_track_extensions)
        if self.tracks_listWidget.count() == 0:
            return
        if self.nodes_map_ready:  # names already set for this batch (first file, template or user edits)
            self.activate_panel_3()
            return
        nodes_names_user=self.get_nodes_list(self.tracks_listWidget.item(0).text())
        self.activate_trackMode(nodes_names_user)

    def load_files_inList(self,files_listWidget,valid_extensions):
        dir_path = QFileDialog.getExistingDirectory(self, 'Select a folder:','', QFileDialog.ShowDirsOnly)

        if os.path.isdir(dir_path):
            # If it's a folder, list all files inside the folder
            for root, dirs, files in os.walk(dir_path):
                for file_name in files:
                    if file_name.lower().endswith(valid_extensions):
                        file_path=os.path.join(root, file_name)
                        item = QListWidgetItem(file_path)
                        item.setData(Qt.UserRole, 0)  # Start at 0% progress
                        files_listWidget.addItem(file_path)
            files_listWidget.files_changed.emit()
        else:
            _dbg("it's a single file, not a folder")

    def display_video(self,item_from_listView):
        self.file_type="videos"
        videoFile=item_from_listView.text()
        if videoFile!="" :
            if videoFile.lower().endswith(self.valid_video_extensions):
                try:
                    self.hide_scatter()

                    checked = self.read_video_parameters(videoFile)
                    if checked["nb_frames"] < 1 or not checked["framerate"] > 0:
                        QMessageBox.warning(self, "Video", f"Unable to read this video:\n{videoFile}", QMessageBox.Ok)
                        return
                    param_dict=self.get_video_parameters(videoFile) #TODO: test if framerate has changed
                    video_framerate=param_dict["framerate"]
                    _dbg("xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx")
                    _dbg(round(video_framerate))
                    _dbg("")
                    current_framerate=self.video_fps
                    if current_framerate != round(video_framerate):
                        buttonReply = QMessageBox.warning(self,'get framerate', "The framerate read from the video file \n is different from the value set for analysis. \n\n  Do you want to update the value for analysis ?",
                                                      QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
                        if buttonReply == QMessageBox.Yes:
                            self.update_fps(round(video_framerate))
                    self.update_median_filter()
                    _dbg('median_filter (display): ',self.median_filter_value)
                    #TODO : create a single behaviour for drag and open directory
                    self.timeLine_slider.setMaximum(int(self.video_nbFrames))
                    self.timeLine_slider.blockSignals(True)  # the slider follows the frame shown below (play_frame(1))
                    self.timeLine_slider.setValue(1)
                    self.timeLine_slider.blockSignals(False)
                    self.displayed_fps = video_framerate
                    self.videoCap=cv2.VideoCapture(videoFile)
                    self.displayed_video=videoFile
                    ret, frame = self.videoCap.read()
                    #TODO: test if roi size has changed
                    w,h,color=frame.shape
                    _dbg(w,h)
                    if self.imageView.roi.size()[0]<20 :
                        self.imageView.roi.setSize([h, w]) #tframe=cv2.transpose(frame[::-1,:]) for pyqtgraph
                        self.imageView.roi.setPos([0, 0])  # Position the ROI at the top-left corner of the image
                    _dbg("")

                    self.play_frame(1)
                    self.refresh_start_widgets()

                except cv2.error as e:
                    _dbg("error : ",e)
                    QMessageBox.warning(self,"Tracking",str(e),QMessageBox.Ok)

            else :
                _dbg('no video selected')

    def play_frame(self, frame_idx):

         threshold_frameDiff=self.dark_noise_threshold_spinbox.value()
         if self.videoCap is not None:
             self.update_time_position(frame_idx)
             self.videoCap.set(cv2.CAP_PROP_POS_FRAMES, frame_idx)
             ret, frame = self.videoCap.read()

             if not ret:
                 return
             else :
                 # Convert frame to grayscale
                 gray_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                 gray_frame=cv2.medianBlur(gray_frame, self.median_filter_value)

                 # Compute absolute difference with previous frame
                 if frame_idx > 0:
                     self.videoCap.set(cv2.CAP_PROP_POS_FRAMES, frame_idx - 1)
                     ret, prev_frame = self.videoCap.read()
                     if ret:
                         prev_gray_frame = cv2.cvtColor(prev_frame, cv2.COLOR_BGR2GRAY)
                         prev_gray_frame=cv2.medianBlur(prev_gray_frame, self.median_filter_value)

                         frame_diff = cv2.absdiff(prev_gray_frame,gray_frame)
                         _, thresh_frame_diff = cv2.threshold(frame_diff, threshold_frameDiff, 255, cv2.THRESH_BINARY)

                         # Create a colored overlay
                         overlay= cv2.cvtColor(gray_frame, cv2.COLOR_GRAY2RGB)

                         if self.frameDiff_noise_btn.isChecked()==True :
                            # Apply blue for frame_diff
                            overlay[thresh_frame_diff > 0] = [0, 0, 255]

                         # Display the frame with overlay
                         toverlay=cv2.transpose(overlay[::-1,:])
                         self.imageView.img.setImage(toverlay)
                     else:
                         return
                 else:
                     if len(frame.shape)>2 :
                         frame=cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                     tframe=cv2.transpose(frame[::-1,:])
                     self.imageView.img.setImage(tframe)
         else :
            _dbg("No video to display : select a video in the list")

    def update_time_position(self, frame_idx):
        """'current time / duration (frame / total)' next to the slider"""
        fps = self.displayed_fps
        total = int(self.video_nbFrames or 0)
        if fps > 0 and total > 0:
            self.time_position_label.setText(
                f"{self.format_mmss_tenth(frame_idx / fps)} / {self.format_mmss_tenth(total / fps)}"
                f"  ({frame_idx}/{total})")
        else:
            self.time_position_label.setText("")

    def calculate_background_level(self):
        """
        Calculate absdiff on 500 frames from the active one
        Propose as a background level the max value for non zero count< area/1000
        Parameters
        ----------
        video_item : self.videos_listWidget.selectedItems()
        roi : self.imageView.roi

        Returns
        -------
        None.

        """

        video_item = self.videos_listWidget.selectedItems()
        self.roi = self.imageView.roi

        bkgLevel=1
        diff_values_per_frame = []
        prev_gray_frame = None

        if len(video_item)>0 :
            video_path=video_item[0].text()
            _dbg("pre-process background level:", video_path)

            cap = cv2.VideoCapture(video_path)

            frame_height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
            x0,y0=self.roi.pos()
            w,h=self.roi.size()
            area=w*h
            frame_id=0
            max_frames = 500  # Sample first 500 frames (adjust as needed)
            _dbg("Frames count:", max_frames )
            _dbg("Max non zero pix count: ",int(area/1000))

            current_frame_idx=self.timeLine_slider.value()
            self.videoCap.set(cv2.CAP_PROP_POS_FRAMES, current_frame_idx - 1)
            while frame_id < max_frames:
                ret, frame = cap.read()
                if not ret:
                    # raise ValueError("Unable to read video.")
                    break

                gray_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                gray_frame=cv2.medianBlur(gray_frame, self.median_filter_value)
                ycv2=frame_height-y0-h
                gray_frame = gray_frame[int(ycv2):int(ycv2+h), int(x0):int(x0+w)]

                if prev_gray_frame is not None:
                    # Calculate frame difference
                    frame_diff = cv2.absdiff(prev_gray_frame, gray_frame)
                    non_zero_count = np.count_nonzero((frame_diff>bkgLevel)&(frame_diff<100))
                    diff_values_per_frame.append((non_zero_count,bkgLevel))
                    # Collect statistics on pixel differences

                    if non_zero_count>int(area/1000): #0.1%
                            bkgLevel+=1

                else:
                    prev_gray_frame=gray_frame

                prev_gray_frame=gray_frame
                frame_id+=1

            cap.release()
            _dbg(diff_values_per_frame)
            bkgLevel_threshold = bkgLevel #statistics.median(diff_values_per_frame)
            _dbg("Background level threshold:", bkgLevel_threshold)

        else :
            QMessageBox.warning(self, "Warning",
                                "Select a video file to test background level",
                                buttons=QMessageBox.StandardButton.Ok
                                )

    def update_noiseThresh(self,value):

        self.play_frame(self.timeLine_slider.value())

    def update_median_filter(self):
        min_size = 320*240
        frame_size=self.video_height*self.video_width
        _dbg("min size, frame size : ",min_size,frame_size)
        _dbg(self.median_filter_size_comboBox.currentText())
        if self.median_filter_size_comboBox.currentText()=="Gentle":

            if frame_size<= min_size*4 :
                self.median_filter_value=1 #no effect
            elif frame_size<= min_size*16 :
                self.median_filter_value=3
            else :
                self.median_filter_value=5

        elif self.median_filter_size_comboBox.currentText()=="Moderate":
            if frame_size<= min_size*4 :
                self.median_filter_value=3
            elif frame_size<= min_size*16 :
                self.median_filter_value=5
            else :
                self.median_filter_value=7

        elif self.median_filter_size_comboBox.currentText()=="Strong":
            if frame_size<= min_size*4 :
                self.median_filter_value=5
            elif frame_size<= min_size*16 :
                self.median_filter_value=7
            else :
                self.median_filter_value=9

        elif self.median_filter_size_comboBox.currentText()=="Heavy":
            if frame_size<= min_size*4 :
                self.median_filter_value=7
            elif frame_size<= min_size*16 :
                self.median_filter_value=9
            else :
                self.median_filter_value=11

        elif self.median_filter_size_comboBox.currentText()=="No filter":
            self.median_filter_value=1
        else :
            _dbg("median filter can't be defined !")

        _dbg("median filter: ",self.median_filter_value)

    def update_fps(self,value):
        if value==True :
            self.fps_slider.setEnabled(True)
            self.fps_slider.setVisible(True)
        elif value==False :
            self.fps_slider.setEnabled(False)
            self.fps_slider.setVisible(False)
        elif value!=True and value!=False :
            text=f"{value}\nfps"
            self.fps_btn.setText(text)
            self.fps_slider.setValue(value)
            self.video_fps=value
            self.check_loaded_files()

    def update_freezDuration(self,value):
        if value==True :
            self.freezing_duration_slider.setEnabled(True)
            self.freezing_duration_slider.setVisible(True)
        elif value==False :
            self.freezing_duration_slider.setEnabled(False)
            self.freezing_duration_slider.setVisible(False)
        elif value!=True and value!=False :
            value_in_s=value/10
            text=f"{value_in_s}s"
            self.freezing_duration_btn.setText(text)
            self.freezing_min_duration=value_in_s

    def update_nodes_table(self):
        required_nodes_list=[]
        user_nodes_list=[]
        for key_name, user_node_name in self.nodes_dict.items():
            required_nodes_list.append(key_name)
            user_nodes_list.append(user_node_name)
        self.populate_nodes_map_table(required_nodes_list,user_nodes_list)
        return required_nodes_list,user_nodes_list

    def identify_file_extension(self, file_example):
        name = file_example.lower()
        if name.endswith(self.valid_track_extensions):
            return "tracks"
        if name.endswith(self.valid_video_extensions):
            return "videos"
        return "can't process this file"

    def get_nodes_list(self,track_file_example):
        """
        get user nodes name list from result csv file headers
        Parameters
        ----------
        track_file_example : result file (pose tracking) from DeepLabCut or SLEAP

        Returns
        -------
        names : user nodes names list

        """

        names=[]
        #test from wich software is the file (deeplabcut or sleap)
        # read csv directly instead of create dataframe with polars or pandas
        with open(track_file_example, 'r') as f:
            first_row = f.readline().strip()
        if "scorer" in first_row:
            self.tracker_software_comboBox.setCurrentText("DeepLabCut")
        else :
            self.tracker_software_comboBox.setCurrentText("SLEAP")

        if self.tracker_software_comboBox.currentText()=="DeepLabCut":
            #row0 : "scorer"
            #row1 : "bodyparts"
            #row2 : "coords"
            # Load only the header of the CSV to access multi-index columns
            df = pd.read_csv(track_file_example, header=[1, 1], nrows=0)
            # Extract bodyparts (first level of multiindex)
            bodyparts = df.columns.get_level_values(0)
            # Remove duplicates and exclude "bodyparts" if present
            names = [bp for bp in dict.fromkeys(bodyparts) if bp.lower() != "bodyparts"]

        elif self.tracker_software_comboBox.currentText()=="SLEAP":
            # Read the CSV file
            df = pd.read_csv(track_file_example)
            # Extract unique item names, excluding "frame_idx" and "track"
            names = sorted({col.split('.')[0] for col in df.columns
                            if col.split('.')[0] not in ["frame_idx", "track", "instance"]})
            _dbg("nodes list: ", names)
        else :
            _dbg("select a file format")
            error_dialog = QErrorMessage(self)
            error_dialog.showMessage('Select a file format DeepLabCut or SLEAP')

        return  names

    def read_video_parameters(self, video_file):
        """codec, size, frame count and framerate of a video (no side effect, cached until the file changes)"""
        try:
            key = (video_file, os.path.getmtime(video_file))
        except OSError:
            key = (video_file, None)
        if key not in self._video_params_cache:
            videoCap = cv2.VideoCapture(video_file)
            try:
                codec = int(videoCap.get(cv2.CAP_PROP_FOURCC)).to_bytes(4, byteorder=sys.byteorder).decode()
            except (OverflowError, UnicodeDecodeError):
                codec = "?"
            self._video_params_cache[key] = {
                "path": video_file,
                "codec": codec,
                "width": videoCap.get(cv2.CAP_PROP_FRAME_WIDTH),
                "height": videoCap.get(cv2.CAP_PROP_FRAME_HEIGHT),
                "nb_frames": videoCap.get(cv2.CAP_PROP_FRAME_COUNT),
                "framerate": round(videoCap.get(cv2.CAP_PROP_FPS), 2),
            }
            videoCap.release()
        return dict(self._video_params_cache[key])

    def get_video_parameters(self,video_file):
        """extract video parameters of a video and keep them as the current ones (size, codec, tooltip)"""
        if self.videos_listWidget.count() > 0:
            param_dict = self.read_video_parameters(video_file)
            self.video_codec = param_dict["codec"]
            self.video_width = param_dict["width"]
            self.video_height = param_dict["height"]
            self.video_nbFrames = param_dict["nb_frames"]
            real_fps = param_dict["framerate"]
            _dbg("real fps :",real_fps)
            self.imageView.setToolTip(f"Video size (WxH): {self.video_width}x{self.video_height} \n Codec: {self.video_codec} \n Nb frames: {self.video_nbFrames} \n Framerate: {real_fps}")
            return param_dict

    def check_loaded_files(self):
        """
        Duration / framerate (videos) and length (tracks) tests of the loaded files, done when the files are loaded
        and redone when the analysis window (start frames, duration), the fps or the tracker change.
        Warning icons are set on the outliers; the result is kept in self.batch_conformity for the Process button.
        """
        self.batch_conformity = {"videos": True, "tracks": True}
        if self.tracks_listWidget.count() == 0:
            self.nodes_map_ready = False  # empty list: next track file defines the nodes names again
        try:
            self.analysis_duration_seconds()
        except ValueError:
            return  # incomplete text being typed
        if self.videos_listWidget.count() > 0:
            self.batch_conformity["videos"] = self.check_video_parameters()
        if self.tracks_listWidget.count() > 0:
            self.batch_conformity["tracks"] = self.check_tracks_parameters()

    @staticmethod
    def format_size(path):
        """file size in a readable unit ('?' if the file can't be read)"""
        try:
            size = float(os.path.getsize(path))
        except OSError:
            return "?"
        for unit in ("B", "KB", "MB", "GB"):
            if size < 1024 or unit == "GB":
                return f"{size:.0f} {unit}" if unit == "B" else f"{size:.1f} {unit}"
            size /= 1024

    def track_shape(self, path, tracker):
        """(rows, columns) of a track csv as a DataFrame, without loading it (cached until the file changes); None if unreadable"""
        try:
            key = (path, tracker, os.path.getmtime(path))
            if key not in self._track_shape_cache:
                header_rows = 3 if tracker == "DeepLabCut" else 1
                rows = 0
                with open(path, newline="") as csv_file:
                    reader = csv.reader(csv_file)
                    for line_number, line in enumerate(reader, 1):
                        if line_number == header_rows:
                            columns = len(line)
                        elif line_number > header_rows and line:
                            rows += 1
                self._track_shape_cache[key] = (rows, columns)
            return self._track_shape_cache[key]
        except (OSError, UnboundLocalError, UnicodeDecodeError, csv.Error):
            return None

    def track_info_text(self, path, tracker):
        """tooltip text of a track row: size of the DataFrame (rows x columns)"""
        shape = self.track_shape(path, tracker)
        return f"DataFrame: {shape[0]} rows x {shape[1]} columns" if shape else "DataFrame: unreadable"

    def video_info_text(self, path, params):
        """tooltip text of a video row: frame size, duration, framerate, number of frames, file size"""
        fps = params["framerate"]
        if fps > 0 and params["nb_frames"] > 0:
            duration = f"{self.format_mmss_tenth(params['nb_frames'] / fps)}"
        else:
            duration = "?"
        return (f"Size (WxH): {int(params['width'])}x{int(params['height'])}\n"
                f"Duration: {duration} ({int(params['nb_frames'])} frames)\n"
                f"Framerate: {fps} fps\n"
                f"File: {self.format_size(path)}")

    @staticmethod
    def format_mmss_tenth(seconds):
        """seconds -> 'mm:ss.s'"""
        minutes, seconds = divmod(round(max(seconds, 0), 1), 60)
        return f"{int(minutes):02d}:{seconds:04.1f}"

    def start_tooltip(self, path):
        frame = self.start_frames.get(path, 0)
        return f"analysis starts at frame {frame} ({self.start_frame_time_text(frame)})" if frame else ""

    # ------------------------------------------------------------------ analysis window
    MIN_ANALYSIS_FRAMES = 3  # below, a video / track can't be analysed (pose correction, rolling median)

    @staticmethod
    def parse_mmss(text):
        """'mm:ss' -> seconds ('' -> 0)"""
        text = text.strip()
        if not text:
            return 0
        minutes, sep, seconds = text.partition(":")
        try:
            minutes, seconds = int(minutes or 0), int(seconds or 0)
        except ValueError:
            minutes = seconds = -1
        if not sep or minutes < 0 or not 0 <= seconds < 60:
            raise ValueError(f"Invalid analysis duration {text!r}: use mm:ss")
        return minutes * 60 + seconds

    @staticmethod
    def format_mmss(seconds):
        minutes, seconds = divmod(int(round(seconds)), 60)
        return f"{minutes:02d}:{seconds:02d}"

    def analysis_duration_seconds(self):
        """duration of the analysis (same for the batch) in seconds, 0 = until the end of each file"""
        return self.parse_mmss(self.analysis_duration_edit.text())

    @staticmethod
    def duration_frames(duration_s, framerate):
        """analysis duration in frames, None = until the end"""
        return max(int(round(duration_s * framerate)), 1) if duration_s > 0 else None

    def start_target_path(self):
        """file whose start frame is edited: the video shown in the preview / the selected track"""
        index = self.tabs.currentIndex()
        if index == 1:
            return self.displayed_video
        if index == 2:
            item = self.tracks_listWidget.currentItem()
            return item.text() if item is not None else None
        return None

    def set_start_from_preview(self):
        if self.tabs.currentIndex() != 1 or self.displayed_video is None:
            QMessageBox.warning(self, "Analysis start", "Display a video in the preview first", QMessageBox.Ok)
            return
        self.start_frame_spinbox.setValue(self.timeLine_slider.value())

    def start_frame_changed(self, value):
        path = self.start_target_path()
        if path is None:
            return
        if value:
            self.start_frames[path] = value
        else:
            self.start_frames.pop(path, None)
        self.update_start_label(value)
        self.check_loaded_files()  # the analysis window changed: duration tests and tooltips are redone

    def start_frame_time_text(self, frame):
        seconds = frame / self.video_fps if self.video_fps else 0
        return f"{int(seconds // 60):02d}:{seconds % 60:04.1f}"

    def update_start_label(self, frame):
        self.start_time_label.setText(f"= {self.start_frame_time_text(frame)}")

    def refresh_start_widgets(self):
        """show the start frame of the file being displayed / selected"""
        path = self.start_target_path()
        frame = self.start_frames.get(path, 0) if path else 0
        self.start_frame_spinbox.blockSignals(True)
        self.start_frame_spinbox.setValue(frame)
        self.start_frame_spinbox.blockSignals(False)
        self.start_frame_spinbox.setEnabled(path is not None)
        self.start_frame_btn.setEnabled(self.tabs.currentIndex() == 1 and path is not None)
        self.update_start_label(frame)

    def video_total_frames(self, video_path):
        """frame count of a video (cached by check_video_parameters)"""
        if video_path not in self._video_nb_frames:
            cap = cv2.VideoCapture(video_path)
            self._video_nb_frames[video_path] = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
            cap.release()
        return self._video_nb_frames[video_path]

    def check_video_parameters(self):
        """
        Read the parameters of all the videos, flag (warning icon) the framerate and duration outliers.
        Returns True when the batch is homogeneous.
        """
        video_param_list = []
        too_short = []
        max_frames = self.duration_frames(self.analysis_duration_seconds(), self.video_fps)
        for row in range(self.videos_listWidget.count()):
            item = self.videos_listWidget.item(row)
            path = item.text()
            self.videos_listWidget.file_items[path] = item
            params = self.read_video_parameters(path)
            self._video_nb_frames[path] = int(params["nb_frames"])
            self.videos_listWidget.set_file_info(path, self.video_info_text(path, params))
            # duration test on the analysis window (start frame -> duration), not on the whole video
            params["nb_frames"] = FDWP.window_length(params["nb_frames"], self.start_frames.get(path, 0), max_frames)
            self.videos_listWidget.set_warning_icon(path, has_warning=False, tooltip_text=self.start_tooltip(path))
            if params["nb_frames"] < self.MIN_ANALYSIS_FRAMES:
                too_short.append(path)
                self.videos_listWidget.set_warning_icon(
                    path, has_warning=True,
                    tooltip_text=f"only {params['nb_frames']} frame(s) after the start frame: the video will be skipped")
            else:
                video_param_list.append(params)

        if not video_param_list:
            return False
        if self.video_width is None:  # no video displayed yet: size / codec of the first readable one (median filter size)
            self.get_video_parameters(video_param_list[0]["path"])
        framerate_outliers = self.find_framerate_outliers(video_param_list, threshold=2)
        max_duration, duration_outliers = self.find_duration_outliers(video_param_list, threshold=0.10)
        self.ref_duration_for_bin_calculation = max_duration

        for outlier in duration_outliers:
            _dbg(f"File {outlier['path']}: duration = {outlier['nb_frames']} "
                  f"(diff from median: {outlier['percent_difference']:.2f}%)")
            self.videos_listWidget.set_warning_icon(
                outlier["path"], has_warning=True,
                tooltip_text=f"the duration differs from the median value by {outlier['percent_difference']:.2f}%")

        for outlier in framerate_outliers:
            _dbg(f"File {outlier['path']}: framerate = {outlier['framerate']} "
                  f"(diff from median: {outlier['difference_from_median']:.2f})")
            self.videos_listWidget.set_warning_icon(
                outlier["path"], has_warning=True,
                tooltip_text=f"the framerate differs from the median value by {outlier['difference_from_median']:.2f}")

        return not (duration_outliers or framerate_outliers or too_short)

    def count_track_frames(self, file_path, tracker, start_frame=0, max_frames=None):
        """number of frames of a track csv in the analysis window, without loading the whole file; None if unreadable"""
        try:
            key = (file_path, tracker, os.path.getmtime(file_path))
            if key not in self._track_frame_idx_cache:
                if tracker == "DeepLabCut":
                    frame_idx = pd.read_csv(file_path, header=[1, 2], usecols=[0]).iloc[:, 0]
                else:
                    frame_idx = pd.read_csv(file_path, usecols=["frame_idx"])["frame_idx"]
                self._track_frame_idx_cache[key] = frame_idx
            frame_idx = self._track_frame_idx_cache[key]
            in_window = frame_idx >= start_frame
            if max_frames is not None:
                in_window &= frame_idx < start_frame + max_frames
            return int(in_window.sum())
        except Exception as exc:
            log.warning("%s: can't read the number of frames (%s)", file_path, exc)
            return None

    def check_tracks_parameters(self):
        """
        Same test as check_video_parameters, on the number of frames of the track files in the analysis window:
        flag (warning icon) the duration outliers and take the longest track as reference for the bins.
        Returns True when the batch is homogeneous.
        """
        tracker = self.tracker_software_comboBox.currentText()
        max_frames = self.duration_frames(self.analysis_duration_seconds(), self.video_fps)
        param_list = []
        too_short = []
        unreadable = []
        for row in range(self.tracks_listWidget.count()):
            item = self.tracks_listWidget.item(row)
            path = item.text()
            self.tracks_listWidget.file_items[path] = item
            self.tracks_listWidget.set_file_info(path, self.track_info_text(path, tracker))
            self.tracks_listWidget.set_warning_icon(path, has_warning=False, tooltip_text=self.start_tooltip(path))
            nb_frames = self.count_track_frames(path, tracker, self.start_frames.get(path, 0), max_frames)
            if nb_frames is None:
                unreadable.append(path)
                self.tracks_listWidget.set_warning_icon(path, has_warning=True, tooltip_text="the file can't be read")
            elif nb_frames < self.MIN_ANALYSIS_FRAMES:
                too_short.append(path)
                self.tracks_listWidget.set_warning_icon(
                    path, has_warning=True,
                    tooltip_text=f"only {nb_frames} frame(s) after the start frame: too short to be analysed, the file will be skipped")
            else:
                param_list.append({"path": path, "nb_frames": nb_frames, "framerate": self.video_fps})

        if not param_list:
            return False
        max_duration, duration_outliers = self.find_duration_outliers(param_list, threshold=0.10)
        self.ref_duration_for_bin_calculation = max_duration

        for outlier in duration_outliers:
            _dbg(f"File {outlier['path']}: duration = {outlier['nb_frames']} "
                 f"(diff from median: {outlier['percent_difference']:.2f}%)")
            self.tracks_listWidget.set_warning_icon(
                outlier["path"], has_warning=True,
                tooltip_text=f"the duration differs from the median value by {outlier['percent_difference']:.2f}%")
        return not (duration_outliers or too_short or unreadable)

    def find_framerate_outliers(self,dict_list, threshold):
        """
        Find dictionaries with framerate values that are outliers.
        If standard deviation > 1, identifies values that differ by more than
        'threshold' from the median.
        """
        # Extract all framerate values to calculate standard deviation
        framerates = [d.get('framerate') for d in dict_list if 'framerate' in d]

        if len(framerates) < 2:
            return []
        # Calculate standard deviation
        std_dev = statistics.stdev(framerates)
        _dbg(f"Standard deviation: {std_dev:.2f}")

        # Only look for outliers if std_dev > 1
        if std_dev <= 1:
            _dbg("Standard deviation <= 1, no outliers to report")
            return []

        # Calculate median
        median_fps = statistics.median(framerates)
        _dbg(f"Median framerate: {median_fps}")

        # Find outliers (differ by more than threshold from median)
        outliers = []
        for i, video_params in enumerate(dict_list):
            if 'framerate' not in video_params:
                continue

            current_fps = video_params['framerate']
            diff = abs(current_fps - median_fps)

            if diff > threshold:
                outliers.append({
                    'path': video_params["path"],
                    'dict': video_params,
                    'framerate': current_fps,
                    'difference_from_median': diff
                })

        return outliers

    def find_duration_outliers(self, dict_list, threshold):
        # default threshold = 10% in frames duration
        # Extract all duration values
        # Find shortest and longest
        shortest = min(dict_list, key=lambda x: x['nb_frames'])
        longest = max(dict_list, key=lambda x: x['nb_frames'])
        max_difference = longest['nb_frames'] - shortest['nb_frames']

        _dbg(f"There is a maximum difference of {max_difference} frames between the videos")

        # Calculate median duration
        durations = [v['nb_frames'] for v in dict_list]
        median_duration = statistics.median(durations)

        # Find outliers (duration differs by more than threshold % from median)
        outliers = []
        for video in dict_list:
            diff_from_median = abs(video['nb_frames'] - median_duration)
            percent_diff = (diff_from_median / median_duration) * 100

            if percent_diff > (threshold * 100):
                outliers.append({
                    'path': video['path'],
                    'nb_frames': video['nb_frames'],
                    'framerate': video['framerate'],
                    'percent_difference': percent_diff
                })
        return longest['nb_frames'],outliers

    def get_system_capabilities(self):
        """Detect system hardware capabilities."""
        capabilities = {}

        # Get CPU info
        capabilities["cpu_count"] = psutil.cpu_count(logical=True)
        capabilities["cpu_freq"] = psutil.cpu_freq().max  # Max frequency in MHz

        # Get RAM info
        mem = psutil.virtual_memory()
        capabilities["total_ram"] = mem.total  # Total memory in bytes

        return capabilities

    def freezing_analysis(self):
        #---------------------------------self.file_type=="videos":
        batch_conformity=False
        _dbg("batch_conformity:",batch_conformity)
        try:
            self.analysis_duration_seconds()
        except ValueError as exc:
            QMessageBox.warning(self, "Analysis duration", str(exc), QMessageBox.Ok)
            return

        if self.videos_listWidget.count() > 0:
            #check video_batch uniformity
            batch_conformity=self.check_video_parameters()  # already done at loading: cached, cheap
            _dbg("batch_conformity:",batch_conformity)
            #check roi.size
            if self.imageView.roi.size()[0]<20 :
                buttonReply = QMessageBox.warning(self,'video processing', "The roi size is very small, do you confirm ?",
                                                  QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
                if buttonReply == QMessageBox.No:
                    return
            if not batch_conformity:
                buttonReply = QMessageBox.warning(self,'video processing', "Some videos have a different framerate or duration (see the warning icons) \n Videos with fewer than "
                                                  f"{self.MIN_ANALYSIS_FRAMES} frames after the start frame are skipped. \n Do you want to process anyway ?",
                                                  QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
                if buttonReply == QMessageBox.No:
                    return

            self.start_processing_animation()
            self.batch_videos_analysis()

        #----------------------------------self.file_type=="tracks":
        elif self.tracks_listWidget.count() > 0:
            # same duration test as for the videos (outliers get a warning icon)
            tracks_conformity = self.check_tracks_parameters()  # already done at loading: cached, cheap
            buttonReply = QMessageBox.warning(self,'tracks processing', "Do you confirm that the names of the reference nodes match yours?",
                                              QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            if buttonReply == QMessageBox.No:
                return
            if not tracks_conformity:
                buttonReply = QMessageBox.warning(self, 'tracks processing',
                                                  "Some tracks have a duration that differs from the others (see the warning icons)\n"
                                                  f"Tracks with fewer than {self.MIN_ANALYSIS_FRAMES} frames after the start frame can't be analysed and are skipped.\n"
                                                  "Do you want to process anyway ?",
                                                  QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
                if buttonReply == QMessageBox.No:
                    return
            self.start_processing_animation()
            self.batch_tracks_analysis()
        else :
            _dbg("can't process these files")

    def _update_progress_overlay(self, *_):
        """Show the current GIF frame, centred on the preview image (about 40% of its smaller side)."""
        qimg = self.iceCube_gif.currentImage()
        if qimg.isNull():
            return
        qimg = qimg.convertToFormat(QImage.Format_RGBA8888)
        w, h = qimg.width(), qimg.height()
        ptr = qimg.constBits()
        ptr.setsize(qimg.byteCount())
        rgba = np.frombuffer(ptr, np.uint8).reshape(h, qimg.bytesPerLine() // 4, 4)[:, :w]
        # same orientation as the preview images (pyqtgraph is column-major, y axis pointing up)
        self.progress_overlay.setImage(np.ascontiguousarray(rgba[::-1].transpose(1, 0, 2)),
                                       autoLevels=False, levels=(0, 255))
        img_w, img_h = self.imageView.img.width() or 1, self.imageView.img.height() or 1
        scale = 0.4 * min(img_w, img_h) / max(w, h)
        self.progress_overlay.setRect(QRectF((img_w - w * scale) / 2, (img_h - h * scale) / 2,
                                             w * scale, h * scale))

    def start_processing_animation(self):
        """animated GIF over the preview, Process button disabled until the end of the processing"""
        self.process_btn.setEnabled(False)
        self.progress_overlay.setVisible(True)
        self.iceCube_gif.start()
        self._update_progress_overlay()

    def stop_processing_animation(self):
        self.iceCube_gif.stop()
        self.progress_overlay.setVisible(False)
        self.process_btn.setEnabled(True)

    def get_optimal_thread_count(self):
        """Determine the optimal number of parallel threads based on CPU cores and available RAM."""
        cpu_count = multiprocessing.cpu_count()  # Get number of logical CPUs

        return max(1, cpu_count - 1)

    # ------------------------------------------------------------------ background jobs
    def _run_in_background(self, job, on_done):
        """job(progress) runs in the thread pool; on_done(result) runs in the GUI thread"""
        self._pipeline_on_done = on_done
        worker = PipelineWorker(job)
        self._pipeline_signals = worker.signals
        worker.signals.progress.connect(self.update_progress_listView)
        worker.signals.finished.connect(self._pipeline_finished)
        worker.signals.failed.connect(self._pipeline_failed)
        self.thread_pool.start(worker)

    def _pipeline_finished(self, result):
        try:
            self._pipeline_on_done(result)
        except Exception:
            self._pipeline_failed(traceback.format_exc())

    def _pipeline_failed(self, message):
        self.stop_processing_animation()
        log.error(message)
        QMessageBox.critical(self, "Processing error",
                             f"{message.strip().splitlines()[-1]}\n\n(details in the log)", QMessageBox.Ok)

    def update_progress_listView(self, item, value):
        item = getattr(item, "item", item)  # _ItemProxy -> list item
        item.setData(Qt.UserRole, value)
        list_widget = item.listWidget()
        list_widget.update(list_widget.indexFromItem(item))
        _dbg(f"Processing {item.text()}: {value}%")

    # ------------------------------------------------------------------ pixel analysis
    def batch_videos_analysis(self):
        """
        pixel difference analysis. The widgets are read here (GUI thread), the processing runs in the
        thread pool and the results are applied by finish_pix_results (GUI thread).
        """
        self.diff_values_per_video = {}
        self.pix_freezing_values_dict_list = []
        self.update_median_filter()
        frameDiff_noise_threshold = self.dark_noise_threshold_spinbox.value()
        median_filter_value = self.median_filter_value
        roi = self.imageView.roi
        self.roi_pos = [roi.pos()[0], roi.pos()[1]]
        self.roi_size = [roi.size()[0], roi.size()[1]]

        frame_skip = 1
        # actually frame_skip is frame_step (1 means each frame)
        # TODO : manage frame skipping for frame rate > 30
        max_ram_fraction = 0.8

        _dbg("start video processing...")
        _dbg("check hardware system capabilities...")
        _dbg(self.get_system_capabilities())

        video_items = [self.videos_listWidget.item(x) for x in range(self.videos_listWidget.count())]
        _dbg("files to analyze = ", len(video_items))

        # analysis window: start frame per video, same duration for all (relative frame indices in the results)
        duration_s = self.analysis_duration_seconds()
        max_frames = self.duration_frames(duration_s, self.video_fps)
        start_frames = {item.text(): self.start_frames.get(item.text(), 0) for item in video_items}
        skipped = [item.text() for item in video_items
                   if FDWP.window_length(self.video_total_frames(item.text()), start_frames[item.text()],
                                         max_frames) < self.MIN_ANALYSIS_FRAMES]
        video_items = [item for item in video_items if item.text() not in skipped]
        if not video_items:
            self.stop_processing_animation()
            QMessageBox.warning(self, "Freezing analysis",
                                f"No video long enough to be analysed (at least {self.MIN_ANALYSIS_FRAMES} frames "
                                "after the start frame)", QMessageBox.Ok)
            return
        self._pix_context = {"start_frames": start_frames, "duration_s": duration_s, "skipped": skipped}

        if not self.multi_proc_btn.isChecked():
            _dbg("video processing with preloading in RAM (80%)")
            proxies = [_ItemProxy(item) for item in video_items]
            analyzer = FDWP.FrameDifferenceAnalyzer(_RoiSnapshot(self.roi_pos, self.roi_size),
                                                    median_filter_value, max_ram_fraction)
            analyzer.progress_signal.connect(self.update_progress_listView)
            roi_pos = [int(v) for v in self.roi_pos]
            roi_size = [int(v) for v in self.roi_size]

            def job(progress):
                # results is a dict with videopath as key and the frame differences as value
                results = analyzer.analyze_videos(proxies, frameDiff_noise_threshold, median_filter_value, frame_skip,
                                                  start_frames, max_frames)
                return self.compute_pix_results(results, frameDiff_noise_threshold, roi_pos, roi_size,
                                                start_frames, duration_s, skipped)

            self._run_in_background(job, self.finish_pix_results)
        else:  # one worker per video in the thread pool
            self.active_workers = len(video_items)
            self._video_order = [item.text() for item in video_items]
            for video_item in video_items:
                worker = FDWP.VideoProcessingWorker(video_item, frameDiff_noise_threshold, self.roi_pos,
                                                    self.roi_size, median_filter_value, frame_skip,
                                                    start_frames[video_item.text()], max_frames)
                worker.signals.progress_signal.connect(self.update_progress_listView)
                worker.signals.finished_signal.connect(self.pix_worker_finished)
                self.thread_pool.start(worker)

    def pix_worker_finished(self, video_path, diff_per_frames, frameDiff_noise_threshold):
        """Called (GUI thread) when a worker finishes processing a video."""
        self.diff_values_per_video[video_path] = diff_per_frames
        _dbg(f"Finished {video_path}: {len(diff_per_frames)} frames analyzed")
        self.active_workers -= 1

        if self.active_workers == 0:  # all workers are done: final results in the background
            _dbg("Processing completed.")
            # same order as the list (the workers finish in any order)
            results = {path: self.diff_values_per_video[path] for path in self._video_order}
            roi_pos = [int(v) for v in self.roi_pos]
            roi_size = [int(v) for v in self.roi_size]
            context = dict(self._pix_context)
            self._run_in_background(
                lambda progress: self.compute_pix_results(
                    results, frameDiff_noise_threshold, roi_pos, roi_size,
                    context.get("start_frames"), context.get("duration_s", 0), context.get("skipped", ())),
                self.finish_pix_results)

    def compute_pix_results(self, results, frameDiff_noise_threshold, roi_pos, roi_size,
                            start_frames=None, duration_s=0, skipped=()):
        """
        Automatic threshold, freezing detection, measurements and files (csv, json) of all the videos.
        No widget access: can run in a worker thread. Returns what finish_pix_results needs.
        The frame indices of `results` are relative to the start frame of each video (start_frames);
        the csv files get the frame index of the video back.
        """
        start_frames = start_frames or {}
        if not results:
            raise ValueError("No video result to process")
        framerate = self.video_fps
        freezing_min_duration = self.freezing_min_duration
        min_width = freezing_min_duration * framerate

        # optimal number of non zero pixel when no movement, defined by "inverse watershed"
        pix_thresholds = []
        for video_path, diff_byframe_list in results.items():
            _dbg("")
            _dbg(video_path)
            # DataFrame with columns "frame_idx" and "activity" from the tuple list
            df = pd.DataFrame(diff_byframe_list, columns=['frame_idx', 'activity'])
            pixThresh = self.find_freezing_threshold(df, 'frame_diff', min_width)
            # remove 0 / None values (no threshold)
            if pixThresh: pix_thresholds.append(pixThresh)
            results[video_path] = df

        if len(pix_thresholds) > 1:
            pixel_count_tolerance_threshold = int(np.median(pix_thresholds))
            # TODO : get median or min value ?
        elif len(pix_thresholds) == 1:
            pixel_count_tolerance_threshold = pix_thresholds[0]
        else:
            pixel_count_tolerance_threshold = 0
        freezing_threshold = int(pixel_count_tolerance_threshold)
        _dbg("automatic pixel count threshold : ", pixel_count_tolerance_threshold)

        values_dict_list = []
        video_files_list = []
        for video_path, df in results.items():
            df_freezing = self.calculate_pix_freezing(df, pixel_count_tolerance_threshold, freezing_min_duration)
            # difference between raw and post-processed freezing
            sum_rawfreezing = df_freezing['raw_freezing'].sum()
            sum_pixfreezing = df_freezing['pix_freezing'].sum()
            ratio_raw_pix = round((sum_rawfreezing - sum_pixfreezing) / sum_rawfreezing, 2)

            # freezing results and parameters, one dict per animal
            values_dict_list.append(self.pix_freezing_measurements(
                video_path, df_freezing, "pix_freezing", roi_pos, roi_size,
                frameDiff_noise_threshold, freezing_threshold, framerate, ratio_raw_pix, freezing_min_duration,
                start_frames.get(video_path, 0)))

            parent_folder = os.path.dirname(video_path)
            video_name = os.path.splitext(os.path.basename(video_path))[0]  # without extension
            freezing_results_path = self.save_dataframe_tocsv(parent_folder, video_name, 'pix_freezing', df_freezing,
                                                              start_frames.get(video_path, 0))
            video_files_list.append(video_path)

        pix_parameters_dict = self.create_pix_parameters_dict(
            video_files_list, "pix_freezing", roi_pos, roi_size, frameDiff_noise_threshold,
            freezing_threshold, framerate, freezing_min_duration, duration_s)
        # parameters (template) and results as JSON files, then the csv summary
        json_parameters, json_freezing_values = self.save_results_asjson(
            pix_parameters_dict, values_dict_list, freezing_results_path)
        self._write_results_csv(json_freezing_values, freezing_results_path)

        return {"threshold": freezing_threshold, "roi_pos": roi_pos, "roi_size": roi_size,
                "values_dict_list": values_dict_list, "json_parameters": json_parameters, "skipped": list(skipped)}

    def finish_pix_results(self, out):
        """GUI thread: apply the results of compute_pix_results"""
        self.stop_processing_animation()
        self.freezing_threshold = out["threshold"]
        self.freezing_threshold_value_label.setText(str(self.freezing_threshold))
        self.roi_pos, self.roi_size = out["roi_pos"], out["roi_size"]
        self.pix_freezing_values_dict_list = out["values_dict_list"]

        self.template_file = out["json_parameters"]
        self.init_pixel_analysis_param_from_template(self.template_file)
        self.pixel_template_isLoaded = True
        self.show_completion_message(out.get("skipped", []), "video")

    def process_final_results(self, results, frameDiff_noise_threshold):
        """synchronous version (compute + apply) of the final results of the pixel analysis"""
        roi = self.imageView.roi
        out = self.compute_pix_results(results, frameDiff_noise_threshold,
                                       [int(roi.pos()[0]), int(roi.pos()[1])],
                                       [int(roi.size()[0]), int(roi.size()[1])])
        self.finish_pix_results(out)

    def calculate_pix_freezing(self,df, freezing_threshold, freezing_min_duration):
        """
        apply freezing_threshold on (frame_diff) activity -->raw freezing frames
        process raw_freezing --> freezing
        """
        df_rawfreezing= self.detect_freezing_from_activity(df,freezing_threshold)
        df_freezing=self.pix_freezing_processing(df_rawfreezing, freezing_min_duration)
        return df_freezing

    def pix_freezing_measurements(self,
                                  video_path,
                                  df,
                                  freezing_col,
                                  roi_pos, roi_size,
                                  noise_threshold,
                                  freez_threshold,
                                  framerate,
                                  ratio_raw_pix,
                                  freezing_min_duration,
                                  start_frame=0):
        """
        measure freezing values and put them in a dictionnary
        """
        df,freezing_sequences_list,mean_freezing_length = self.find_freezing_sequences(df)

        mean_freezing_length=mean_freezing_length/framerate

        #calculate total freezing time
        # Filter out rows where 'sequence' is not assigned (freezing == False)
        df_freezing = df.dropna(subset=['sequence'])

        # Keep only sequences longer than freezing_min_duration
        valid_sequences = df_freezing[df_freezing['length'] >= freezing_min_duration*framerate]['sequence'].unique()

        # Filter original dataframe to only include these sequences
        df_filtered = df_freezing[df_freezing['sequence'].isin(valid_sequences)]
        total_freezing_time = round(df_filtered[freezing_col].sum()/framerate,2)

        bin_freezing_list=self.calculate_freezing_per_bin(df,framerate,freezing_min_duration)
        max_frame = df['frame_idx'].max()
        total_duration = max_frame/framerate

        #---------------------------------------------------------
        #parse filename
        # animal,exp_condition,exp_day,box=extract_description_from_name(fileName)
        #TODO : create a way to let the user define the nomenclature of his files name
        #---------------------------------------------------------
        # create a dictionnary with all the result values and list

        freezing_values_dict=self.create_pixFreez_dict_perVideo(video_path,freez_threshold,
                                                                noise_threshold,
                                                                framerate,
                                                                freezing_min_duration,
                                                                roi_pos, roi_size,
                                                                total_freezing_time,
                                                                total_duration,
                                                                ratio_raw_pix,
                                                                freezing_sequences_list,
                                                                mean_freezing_length,
                                                                bin_freezing_list,
                                                                start_frame)

        return freezing_values_dict

    # ----------------------------------------------------------------freezing analysis by nodes---------------------------------------------------------------------

    def batch_tracks_analysis(self):
        """
        freezing analysis from nodes tracks (sleap, deeplabcut), nodes velocity threshold
        need
            - framerate
            - pixel size
        The widgets are read here (GUI thread), the processing runs in the thread pool
        (files in parallel when the multiprocessing button is checked) and the results are
        applied by finish_track_results (GUI thread).
        """
        self.nodes_freezing_values_dict_list = []
        pixel_size = float(self.pixel_size_text.text())

        _dbg("start tracks processing...")
        _dbg("check hardware system capabilities...")
        _dbg(self.get_system_capabilities())

        tracker = self.tracker_software_comboBox.currentText()
        if tracker not in ("DeepLabCut", "SLEAP"):
            QMessageBox.warning(self, "Format error", "Can't load this format", QMessageBox.Ok)
            self.stop_processing_animation()
            return
        if self.tracks_listWidget.count() == 0:
            self.stop_processing_animation()
            return

        track_files = [(item, item.text()) for item in
                       (self.tracks_listWidget.item(i) for i in range(self.tracks_listWidget.count()))]
        self.track_node_dict = {}
        self.track_thresholds_nodes.clear()
        nodes_dict = dict(self.nodes_dict)
        centroid_nodes = [nodes_dict['nose'], nodes_dict['ear_left'], nodes_dict['ear_right'],
                          nodes_dict['hip_left'], nodes_dict['hip_right'], nodes_dict['tail_root']]
        # TODO : take in account the case of a node is missing, hip for example
        # -->create a function to select the maximum needed nodes and test whether the minimum requirements have been met
        velocity_nodes = centroid_nodes + ['centroid']
        # (don't take in account hips, detection not accurate enough)
        freezing_nodes = [nodes_dict['nose'], nodes_dict['ear_left'], nodes_dict['ear_right'], nodes_dict['tail_root']]
        parallel = self.multi_proc_btn.isChecked()
        max_workers = self.thread_pool.maxThreadCount()
        duration_s = self.analysis_duration_seconds()
        start_frames = {path: self.start_frames.get(path, 0) for _, path in track_files}

        def job(progress):
            return self.compute_track_results(track_files, tracker, nodes_dict, centroid_nodes, velocity_nodes,
                                              freezing_nodes, pixel_size, parallel, max_workers, progress,
                                              start_frames, duration_s)

        self._run_in_background(job, self.finish_track_results)

    @staticmethod
    def _crop_track(df, start_frame, max_frames):
        """rows of the analysis window; frame_idx becomes relative to the start frame (0 = first analysed frame)"""
        if not start_frame and max_frames is None:
            return df
        frame_idx = df['frame_idx']
        in_window = frame_idx >= start_frame
        if max_frames is not None:
            in_window &= frame_idx < start_frame + max_frames
        cropped = df.loc[in_window].copy()
        cropped['frame_idx'] = cropped['frame_idx'] - start_frame
        return cropped.reset_index(drop=True)

    def compute_track_results(self, track_files, tracker, nodes_dict, centroid_nodes, velocity_nodes,
                              freezing_nodes, pixel_size, parallel, max_workers, progress,
                              start_frames=None, duration_s=0):
        """
        Tracks -> activity, automatic threshold, freezing detection, measurements and files for all the files.
        track_files: [(list item, file path)]. No widget access: can run in a worker thread.
        Each track is analysed from its start frame (start_frames, {path: frame}) for duration_s seconds
        (0 = to the end); frame_idx is relative to the start frame, the csv files get the original one back.
        """
        framerate = self.video_fps
        self._check_framerate(framerate)
        start_frames = start_frames or {}
        max_frames = self.duration_frames(duration_s, framerate)
        freezing_min_duration = self.freezing_min_duration
        min_width = freezing_min_duration * framerate
        freez_min_duration_frames = int(freezing_min_duration * framerate)
        load = {"DeepLabCut": self.load_DLC_results_csv_file, "SLEAP": self.load_SLEAP_results_csv_file}[tracker]

        def analyze(entry):
            item, file_path = entry
            _dbg('entry : ', file_path)
            rawDataFrame = self._crop_track(load(file_path), start_frames.get(file_path, 0), max_frames)
            progress(item, 10)
            if len(rawDataFrame) < self.MIN_ANALYSIS_FRAMES:
                log.warning("%s: %d frame(s) in the analysis window, too short to be analysed: skipped",
                            file_path, len(rawDataFrame))
                progress(item, 100)
                return file_path, None, None
            df_enhanced = self.tracks_analyzer.track_process_n_analyze(
                item, file_path, rawDataFrame, nodes_dict, centroid_nodes, velocity_nodes,
                freezing_nodes, framerate, pixel_size)
            df_enhanced = self._repair_frame_idx(df_enhanced, file_path)
            if df_enhanced['frame_idx'].isna().all():
                log.warning("%s: no valid frame_idx after the analysis: skipped", file_path)
                progress(item, 100)
                return file_path, None, None
            progress(item, 20)
            # automatic threshold from the activity (sum of nodes displacement): "inverse watershed"
            # TODO : depend on the unit for velocity
            threshold = self.find_freezing_threshold(df_enhanced, 'nodes_disp', min_width)
            progress(item, 40)
            return file_path, df_enhanced, threshold

        if parallel:
            with ThreadPoolExecutor(max_workers=max(1, min(max_workers, len(track_files)))) as pool:
                analyzed = list(pool.map(analyze, track_files))
        else:
            analyzed = [analyze(entry) for entry in track_files]

        skipped = [file_path for file_path, df, _ in analyzed if df is None]
        analyzed = [entry for entry in analyzed if entry[1] is not None]
        if not analyzed:
            raise ValueError("No track long enough to be analysed (at least "
                             f"{self.MIN_ANALYSIS_FRAMES} frames are needed)")
        track_node_dict = {file_path: df for file_path, df, _ in analyzed}
        thresholds = [threshold for _, _, threshold in analyzed if threshold is not None]
        freezing_threshold = np.median(thresholds)
        _dbg("automatic nose velocity threshold : ", freezing_threshold)

        # ---------------------------------------------- freezing detection from the nodes displacement
        values_dict_list = []
        track_files_list = []
        items = dict((path, item) for item, path in track_files)
        for file_path, df_enhanced in track_node_dict.items():
            item = items[file_path]
            df_freezing = self.detect_freezing_from_activity(df_enhanced, freezing_threshold)
            progress(item, 50)

            df_freezing['nodes_freezing'] = df_freezing['raw_freezing'].copy()
            df_freezing = self.post_process_rawfreezing(df_freezing, 'nodes_freezing', freezing_min_duration)
            progress(item, 60)

            df_freezing = self.identify_freezing_sequences(df_freezing, "nodes_freezing")
            df_processed = self.reprocess_low_confidence_sequences(df_freezing, 'nodes_freezing', 'raw_freezing', 'raw_dilate')

            # Remove True sequences shorter than min_freez_duration
            arr = df_processed['nodes_freezing'].to_numpy(dtype=bool)
            df_processed['nodes_freezing'] = self.correct_isolate_freezing_sequences(arr, freez_min_duration_frames)

            df_processed, freezing_sequences_list, mean_freezing_length = self.find_freezing_sequences(df_processed)
            mean_freezing_length = mean_freezing_length / framerate

            # keep only the sequences longer than freezing_min_duration
            df_freezing = df_processed.dropna(subset=['sequence'])
            valid_sequences = df_freezing[df_freezing['length'] >= freez_min_duration_frames]['sequence'].unique()
            df_filtered = df_freezing[df_freezing['sequence'].isin(valid_sequences)]
            total_freezing_time = round(df_filtered['nodes_freezing'].sum() / framerate, 2)
            _dbg(f"Total freezing time: {total_freezing_time:.2f} seconds")
            progress(item, 70)

            bin_freezing_list = self.calculate_freezing_per_bin(df_processed, framerate, freezing_min_duration)
            bin_speed_list = self.calculate_speed_per_bin(df_processed, nodes_dict['nose'], framerate)
            progress(item, 80)

            # immobility = no body movement but head
            immobility_nodes = [nodes_dict['hip_left'], nodes_dict['hip_right'], nodes_dict['tail_root']]
            df_processed = self.tracks_analyzer.immobility_analysis(df_processed, file_path, immobility_nodes, framerate)
            # TODO : maybe move this in the main interface with a dedicated button

            bodySize_wmean_freezing = self.tracks_analyzer.extract_bodysize_by_freezingsequences(df_processed)
            bodySize_wmean_freezBin_list = self.tracks_analyzer.extract_bodysize_by_binned_freezingsequences(df_processed, framerate)
            total_distance = self.tracks_analyzer.calculate_total_distance(df_processed, "centroid", pixel_size)
            mean_centroid_speed = self.tracks_analyzer.calculate_mean_velocity(df_processed, 'centroid')
            progress(item, 90)

            parent_folder = os.path.dirname(file_path)
            file_name = os.path.splitext(os.path.basename(file_path))[0]  # without extension
            freezing_results_path = self.save_dataframe_tocsv(parent_folder, file_name, 'nodes_freezing', df_processed,
                                                              start_frames.get(file_path, 0))

            total_duration = df_processed['frame_idx'].max() / framerate

            # one dict per animal with all results
            values_dict_list.append(self.create_nodeFreez_dict_perVideo(
                file_name, freezing_threshold, framerate, pixel_size, nodes_dict,
                freezing_min_duration, total_freezing_time, total_duration,
                freezing_sequences_list, mean_freezing_length, bin_freezing_list,
                total_distance, mean_centroid_speed, bin_speed_list,
                bodySize_wmean_freezing, bodySize_wmean_freezBin_list, start_frames.get(file_path, 0)))
            track_files_list.append(file_path)
            progress(item, 100)

        nodes_parameters_dict = self.create_nodes_parameters_dict(
            track_files_list, "nodes_freezing", nodes_dict, pixel_size, freezing_threshold,
            framerate, freezing_min_duration, duration_s)
        json_parameters, json_freezing_values = self.save_results_asjson(
            nodes_parameters_dict, values_dict_list, freezing_results_path)
        self._write_results_csv(json_freezing_values, freezing_results_path)

        return {"threshold": freezing_threshold, "thresholds": thresholds, "track_node_dict": track_node_dict,
                "values_dict_list": values_dict_list, "json_parameters": json_parameters, "skipped": skipped}

    def finish_track_results(self, out):
        """GUI thread: apply the results of compute_track_results"""
        self.stop_processing_animation()
        self.freezing_threshold = out["threshold"]
        self.freezing_threshold_value_label.setText(str(self.freezing_threshold))
        self.track_thresholds_nodes[:] = out["thresholds"]
        self.track_node_dict = out["track_node_dict"]
        self.nodes_freezing_values_dict_list = out["values_dict_list"]

        self.template_file = out["json_parameters"]
        self.init_track_analysis_param_from_template(self.template_file)
        self.nodes_template_isLoaded = True
        self.show_completion_message(out.get("skipped", []), "track")

    def show_completion_message(self, skipped, kind):
        if skipped:
            names = "\n".join(os.path.basename(path) for path in skipped)
            QMessageBox.warning(self, "Freezing analysis",
                                f"Freezing analysis completed, but {len(skipped)} {kind}(s) too short were skipped:\n{names}",
                                QMessageBox.Ok)
        else:
            QMessageBox.warning(self, "Freezing analysis", "Freezing analysis completed !", QMessageBox.Ok)

    def find_freezing_threshold(self, df, activity_type, min_width):
        """
        Automatic threshold ("inverse watershed"): epsilon grows from 0 as long as the plateaus of
        |activity| < epsilon (at least `min_width` frames long) grow without getting more variable.

        activity_type: 'frame_diff' (pixel count, step 1) or 'nodes_disp' (step 1/framerate)
        min_width: in frames
        Returns the threshold, 0 if no plateau was found, None if the search range was empty.
        """
        if activity_type == 'frame_diff':
            epsilon_increment = 1
        elif activity_type == 'nodes_disp':
            # TODO: increment for nodes depends on the speed unit -> apply conversion
            epsilon_increment = 1 / self.video_fps
        else:
            raise ValueError(f"Unexpected activity_type: {activity_type}")

        activity = df['activity'].to_numpy(dtype=float)
        abs_activity = np.abs(activity)
        epsilon_cutoff = df['activity'].max()
        _dbg("epsilon_cutoff: ", epsilon_cutoff)

        epsilon = 0
        best_threshold = None
        best_size = 0
        best_variation = float('inf')
        freezing_plateau = 0

        while epsilon < epsilon_cutoff:
            starts, stops = _true_runs(abs_activity < epsilon)
            lengths = stops - starts
            wide_enough = lengths >= min_width

            if wide_enough.any():
                plateaus_size = int(lengths[wide_enough].sum())
                values = activity[_mask_from_runs(len(activity), starts[wide_enough], stops[wide_enough])]
                plateaus_variation = values.std(ddof=1) if len(values) > 1 else float('nan')
                _dbg(plateaus_variation)

                freezing_plateau = 0
                if plateaus_size >= best_size and plateaus_variation <= best_variation:
                    best_size = plateaus_size
                    best_variation = plateaus_variation
                    best_threshold = epsilon
                else:
                    break
            else:
                freezing_plateau += 1
                if freezing_plateau > epsilon_cutoff / 10:
                    best_threshold = 0
                    _dbg('auto thresh not found, default value =0')
                    break

            epsilon += epsilon_increment

        if best_threshold is None:
            _dbg("No qualifying plateau found within the epsilon search range.")
        else:
            _dbg(f"Optimal threshold found: {best_threshold} (min plateau width {min_width})")
        return best_threshold

    def detect_freezing_from_activity(self, df, freezing_threshold=0):
        """apply threshold to define the raw freezing frames"""
        _dbg("apply new threshold :", freezing_threshold)
        df["raw_freezing"] = df['activity'] <= freezing_threshold
        return df

    def reprocess_low_confidence_sequences(self, df, freezing_col, raw_col, close_col, confidence=0.5):
        """
        Confidence < 0.5 means that freezing is over-detecting compared to raw:
        for those sequences, fall back to the more conservative 'close' signal.
        Sequences and confidence are recomputed afterwards.
        """
        low_confidence_sequences = (
            df[df['sequence'].notna() & (df['confidence'] < confidence)]['sequence']
            .dropna()
            .unique()
        )
        mask = df['sequence'].isin(low_confidence_sequences)
        df.loc[mask, freezing_col] = df.loc[mask, close_col]

        df.drop(columns=['sequence', 'std', 'confidence'], inplace=True)
        return self.identify_freezing_sequences(df, freezing_col)

    def post_process_rawfreezing(self, df_freezing, freezing_col, freezing_min_duration):
        """
        Adds 'raw_dilate' (closing with a 3 frames window + median filter) to `df_freezing`
        and returns a copy whose `freezing_col` is closed (framerate dependent window) and median filtered.
        """
        framerate = self.video_fps
        window_size = closing_window_size(framerate)
        freez_min_duration_frames = int(freezing_min_duration * framerate)

        arr = df_freezing[freezing_col].to_numpy(dtype=bool)

        raw_dilate = binary_closing(arr, structure=np.ones(3)).astype(bool)
        df_freezing['raw_dilate'] = median_filter(raw_dilate.astype(float), size=3, mode="reflect") > 0.5

        df_processed = df_freezing.copy()
        df_processed[freezing_col] = self.post_process_rawfreezing_array(arr, window_size, freez_min_duration_frames)
        return df_processed

    def post_process_rawfreezing_array(self, arr: np.ndarray, window_size: int,
                                       freez_min_duration_frames: int) -> np.ndarray:
        """
        Closing (fill gaps shorter than window_size) then median filter (remove isolated frames)
        on a boolean 1D array. `freez_min_duration_frames` is kept for API compatibility.
        """
        arr = binary_closing(arr.astype(bool), structure=np.ones(window_size)).astype(bool)
        return median_filter(arr.astype(float), size=3, mode="reflect").astype(bool)

    def post_process_rawfreezing_manualthreshold(self, df, freezing_col, framerate, freezing_min_duration):
        """
        Closing of the freezing column, padded with False (min duration / 2) at both ends.
        Returns a copy of `df`. (`framerate` is ignored: self.video_fps is used.)
        """
        framerate = self.video_fps
        window_size = closing_window_size(framerate)
        pad = int((freezing_min_duration / 2) * framerate)

        df_processed = df.copy()
        df_processed[freezing_col] = _close_with_padding(df[freezing_col].to_numpy(dtype=bool), window_size, pad)
        return df_processed

    def pix_freezing_processing(self, df_rawfreezing, freezing_min_duration):
        """raw freezing -> post-processed freezing, sequences, confidence correction, warning column"""
        df_rawfreezing['pix_freezing'] = df_rawfreezing['raw_freezing'].copy()
        df_freezing = self.post_process_rawfreezing(df_rawfreezing, 'pix_freezing', freezing_min_duration)

        df_freezing = self.identify_freezing_sequences(df_freezing, "pix_freezing")
        df_processed = self.reprocess_low_confidence_sequences(df_freezing, 'pix_freezing', 'raw_freezing', 'raw_dilate')
        df_processed, _freezing_sequences, _mean_length = self.find_freezing_sequences(df_processed)

        return self.raw_vs_processed(df_processed)

    def raw_vs_processed(self, df):
        """'warning' column (0/1): frame in a freezing sequence whose post-processed value differs from raw"""
        in_sequence = df['sequence'].fillna(0).astype(float) > 0
        df['warning'] = (in_sequence & (df['pix_freezing'] != df['raw_freezing'])).astype(int)
        return df

    # ------------------------------------------------------------------ per-minute bins
    @staticmethod
    def _check_framerate(framerate):
        if not (np.isfinite(framerate) and framerate > 0):
            raise ValueError(f"Invalid framerate ({framerate!r} fps): set the fps of the videos before processing")

    @staticmethod
    def _repair_frame_idx(df, file_path=""):
        """frame_idx must be a finite increasing index: fill the gaps (NaN / inf) by interpolation"""
        frame_idx = df['frame_idx']
        bad = ~np.isfinite(frame_idx.to_numpy(dtype=float))
        if bad.any():
            log.warning("%s: %d non-finite frame_idx values interpolated", file_path or "tracks", int(bad.sum()))
            df['frame_idx'] = frame_idx.where(~bad).interpolate(limit_direction="both")
        return df

    @staticmethod
    def _minute_bin(frame_idx, framerate):
        """minute index (0 for 0-59 s, 1 for 60-119 s, ...) of each frame index"""
        return (frame_idx // (framerate * 60)).astype(int)

    @staticmethod
    def _zero_bins(df, framerate):
        """[(minute, 0), ...] for the duration of df (empty list if frame_idx is all NaN)"""
        max_frame = df['frame_idx'].max()
        if pd.isna(max_frame):
            return []
        return [(minute, 0) for minute in range(int(max_frame // (framerate * 60)) + 1)]

    def _fill_missing_bins(self, per_minute, df, framerate):
        """
        Reindex the per-minute values on all the bins (missing = 0) as [(index_bin, value), ...].
        Number of bins comes from the longest video (ref_duration_for_bin_calculation) when known.
        """
        ref_duration = self.ref_duration_for_bin_calculation
        last_frame = ref_duration if ref_duration is not None else df['frame_idx'].max()
        max_minute = int(last_frame // (framerate * 60))
        return list(per_minute.reindex(range(max_minute + 1), fill_value=0).items())

    def calculate_speed_per_bin(self, df, node, framerate):
        """mean `node` velocity per minute bin, over the frames that are not freezing"""
        # TODO: define experiment duration, start, stop
        not_freezing = df[df['nodes_freezing'] == False]  # noqa: E712 (nullable/bool column)
        if not_freezing.empty:
            return self._zero_bins(df, framerate)

        velocity_col = f'{node}_velocity'
        frames = not_freezing[['frame_idx', velocity_col]].copy()
        frames['minute_bin (H)'] = self._minute_bin(frames['frame_idx'], framerate)
        per_minute_mean_speed = frames.groupby('minute_bin (H)')[velocity_col].mean()

        bin_speed_list = self._fill_missing_bins(per_minute_mean_speed, df, framerate)
        _dbg("bin speed list:", bin_speed_list)
        return bin_speed_list

    def calculate_freezing_per_bin(self, df, framerate, min_duration):
        """
        number of freezing frames per minute bin, for sequences at least `min_duration` (s) long
        returns [(index_bin1, nb_frames_b1), (index_bin2, nb_frames_b2), ...]
        """
        # TODO: define experiment duration, start, stop
        min_length = min_duration * framerate
        valid_sequences = df[(df['length'] >= min_length) & (df['sequence'].notnull())]
        if valid_sequences.empty:
            return self._zero_bins(df, framerate)

        frames = valid_sequences[['frame_idx']].copy()
        frames['minute_bin (H)'] = self._minute_bin(frames['frame_idx'], framerate)
        per_minute_counts = frames.groupby('minute_bin (H)').size()

        bin_freezing_list = self._fill_missing_bins(per_minute_counts, df, framerate)
        _dbg("bin freezing list:", bin_freezing_list)
        return bin_freezing_list

    def save_dataframe_tocsv(self, parent_folder, file_name, freezing_type, df, start_frame=0):
        """
        save df in <parent_folder>/<pix|nodes>FreezResults/<file_name>_freezing.csv; returns that folder.
        frame_idx is relative to the analysis start: `start_frame` gives back the index of the video frame
        """
        suffixes = {'pix_freezing': "pixFreezResults", 'nodes_freezing': "nodesFreezResults"}
        if freezing_type not in suffixes:
            raise ValueError(f"Unexpected freezing_type: {freezing_type}")
        freezing_results_path = os.path.join(parent_folder, suffixes[freezing_type])
        os.makedirs(freezing_results_path, exist_ok=True)
        if start_frame:
            df = df.assign(frame_idx=df['frame_idx'] + start_frame)
        df.to_csv(os.path.join(freezing_results_path, file_name + "_freezing.csv"))
        return freezing_results_path

    # ------------------------------------------------------------------ result dictionaries
    @staticmethod
    def _count_long_sequences(freezing_sequences_list, min_frames):
        """number of (start, end, length) sequences longer than min_frames"""
        return sum(1 for sequence in freezing_sequences_list if sequence[2] > min_frames)

    @staticmethod
    def _bin_fields(bin_freezing_list, framerate, total_duration):
        """freez_binN (s) then freez_%binN entries (key order is the csv column order)"""
        seconds = {f"freez_bin{i} (s)": count / framerate for i, (_, count) in enumerate(bin_freezing_list, 1)}
        percent = {f"freez_%bin{i}": round((count / framerate) / total_duration * 100, 2)
                   for i, (_, count) in enumerate(bin_freezing_list, 1)}
        return {**seconds, **percent}

    def create_pixFreez_dict_perVideo(self, video_path, threshold,
                                      framediff_noise_threshold,
                                      framerate,
                                      min_freezing_duration,
                                      roi_pos,
                                      roi_size,
                                      total_freezing_time,
                                      total_duration,
                                      ratio_raw_pix,
                                      freezing_sequences_list,
                                      mean_freezing_length,
                                      bin_freezing_list,
                                      start_frame=0):
        return {
            "animal": os.path.basename(video_path),
            "freezing_threshold": threshold,
            "framerate": framerate,
            "start_frame": start_frame,
            "start_time (s)": round(start_frame / framerate, 2),
            "analyzed_duration (s)": round(total_duration, 2),
            "framediff_noise_threshold": framediff_noise_threshold,
            "freezing_min_duration (s)": min_freezing_duration,
            "total_freezing_time (s)": total_freezing_time,
            "total_freezing_%time": round(total_freezing_time / total_duration * 100, 2),
            "ratio_postproc_raw_diff": ratio_raw_pix,
            "freezing_count": self._count_long_sequences(freezing_sequences_list,
                                                         min_freezing_duration * framerate),
            "freezing_mean_length (s)": round(mean_freezing_length, 2),
            **self._bin_fields(bin_freezing_list, framerate, total_duration),
        }

    def create_nodeFreez_dict_perVideo(self, fileName, threshold,
                                       framerate, pixel_size, map_nodes_dict,
                                       min_freezing_duration,
                                       total_freezing_time,
                                       total_duration,
                                       freezing_sequences_list,
                                       mean_freezing_length,
                                       bin_freezing_list,
                                       total_distance,
                                       mean_centroid_speed,
                                       bin_speed_list,
                                       bodySize_wmean_freezing,
                                       bodySize_wmean_freezBin_list,
                                       start_frame=0):
        # TODO: let the user define the nomenclature of the file names
        return {
            "animal": os.path.basename(fileName),
            "freezing_threshold": threshold,
            "framerate": framerate,
            "start_frame": start_frame,
            "start_time (s)": round(start_frame / framerate, 2),
            "analyzed_duration (s)": round(total_duration, 2),
            "pixel_size": pixel_size,
            "freezing_min_duration (s)": min_freezing_duration,
            "total_freezing_time (s)": total_freezing_time,
            "total_freezing_%time": round(total_freezing_time / total_duration * 100, 2),
            "freezing_count": self._count_long_sequences(freezing_sequences_list,
                                                         min_freezing_duration * framerate),
            "freezing_mean_length (s)": round(mean_freezing_length, 2),
            **self._bin_fields(bin_freezing_list, framerate, total_duration),
            "total_distance": round(total_distance, 2),
            "mean_speed": round(mean_centroid_speed, 2),
            **{f"mean_speed_bin{i}": round(speed, 2) for i, (_, speed) in enumerate(bin_speed_list, 1)},
            "bodySize_Wmean_freezing": bodySize_wmean_freezing,
            **{f"bodySize_wmean_freezBin{i}": value for i, value in enumerate(bodySize_wmean_freezBin_list, 1)},
        }

    def start_main_software(self):
        # Close the splash screen
        self.close()

        # Launch the main application window
        self.launchSignal.emit()
        _dbg("Emit launch signal")

    def load_file(self, file_extension):
        """open a file dialog; returns the selected path, "" if the user cancelled"""
        file_dialog = QFileDialog(self)
        file_dialog.setWindowTitle("Open File")
        file_dialog.setFileMode(QFileDialog.FileMode.ExistingFile)
        file_dialog.setViewMode(QFileDialog.ViewMode.Detail)
        if file_extension == "json":
            file_dialog.setNameFilter("JSON files(*.json)")

        if not file_dialog.exec():
            return ""
        selected_file = file_dialog.selectedFiles()[0]
        _dbg("Selected File:", selected_file)
        return selected_file

    def load_pixel_template(self):
        """
        Open and read the template JSON file (freezing_template.json written by a previous analysis)
        """
        json_file = self.load_file("json")
        if json_file.lower().endswith('template.json'):
            with open(json_file, 'r') as file:
                json_data = json.load(file)
            _dbg("load json file ", json_file)
            self.init_pixel_analysis_param_from_template(json_data)
            self.pixel_template_isLoaded = True

    def init_pixel_analysis_param_from_template(self,json_data):
        self.freezing_threshold = json_data["freezing_threshold"]
        self.freezing_threshold_value_label.setText(str(self.freezing_threshold))
        #TODO : apply same freezing threshold or recalculate it ?
        self.freezing_min_duration = json_data["freezing_min_duration"] #in second
        framerate = json_data["framerate"]
        frameDiff_noise_threshold = json_data["framediff_noise_threshold"]
        self.roi_pos = json_data["roi_pos"]
        self.roi_size = json_data["roi_size"]

        self.dark_noise_threshold_spinbox.setValue(frameDiff_noise_threshold)
        self.update_noiseThresh(frameDiff_noise_threshold)
        self.fps_slider.setValue(framerate)
        self.update_fps(framerate) # -->self.video_fps
        self.freezing_duration_slider.setValue(int(self.freezing_min_duration*10))
        self.set_analysis_duration_from_template(json_data)

    def set_analysis_duration_from_template(self, template):
        if "analysis_duration" in template:
            self.analysis_duration_edit.setText(self.format_mmss(template["analysis_duration"]))

    def load_track_template(self):
        """
        Open and read the template JSON file (freezing_template.json written by a previous analysis)
        """
        json_file = self.load_file("json")
        if json_file:
            with open(json_file, 'r') as file:
                freezing_nodes_data = json.load(file)
            self.init_track_analysis_param_from_template(freezing_nodes_data)
            self.nodes_template_isLoaded = True

    def init_track_analysis_param_from_template(self,template_file):
        """
        template_file = json-->dictionnary
         with open(json_file, 'r') as file:
             freezing_nodes_data = json.load(file)
             self.template_file = freezing_nodes_data[0]
        """
        self.template_file=template_file
        self.freezing_threshold = template_file["freezing_threshold"]
        self.freezing_threshold_value_label.setText(str(self.freezing_threshold))
        min_freezing_duration = template_file["freezing_min_duration"] #in second
        framerate = template_file["framerate"]
        pixel_size = template_file["pixel_size"]
        nodes_name_map = template_file["nodes_map"]
        _dbg("------------nodes map--------------------------")
        _dbg(nodes_name_map)
        _dbg("-----------------------------------------------")

        self.freezing_min_duration=min_freezing_duration #value_in_s
        self.update_fps(framerate) # -->self.video_fps
        self.pixel_size_text.setText(str(pixel_size))
        self.sync_pixel_size()
        self.set_analysis_duration_from_template(template_file)
        #TODO : add pixel unit to json
        self.nodes_dict=nodes_name_map
        self.activate_trackMode(None) #use self.nodes_dict by default

    def define_new_threshold_by_completion(self, df, activity_col, freezing_col, framerange,
                                           current_threshold, min_freezing_duration):
        """
        Lowest threshold (from the minimum of the selected range, step 1 for pixels, 1/framerate
        for nodes) for which the post-processed freezing covers the whole `framerange`.
        Returns (threshold, confidence).
        """
        if freezing_col == "pix_freezing":
            threshold_increment = 1
        elif freezing_col == "nodes_freezing":
            threshold_increment = 1 / self.video_fps
        else:
            raise ValueError(f"Unexpected freezing_col: {freezing_col}")

        subset = df.loc[framerange[0]:framerange[1], activity_col]
        activity = subset.to_numpy(dtype=float)
        threshold = subset.min()
        if len(activity) and np.isnan(threshold):
            raise ValueError("No valid activity value in the selected range")

        window_size = closing_window_size(self.video_fps)
        pad = int((min_freezing_duration / 2) * self.video_fps)
        total = len(activity)
        _dbg("start threshold = ", threshold)

        while True:
            raw = activity <= threshold
            freezing = _close_with_padding(raw, window_size, pad)
            _dbg(f"Threshold: {threshold:.2f}, Number of False values: {total - freezing.sum()}/{total}")
            if freezing.sum() == total:
                break
            threshold += threshold_increment

        count_freezing = freezing.sum()
        count_raw = raw.sum()
        confidence = 1 - ((count_freezing - count_raw) / count_freezing)
        _dbg(f"Final threshold: {threshold:.2f} with confidence: {confidence}")
        return threshold, confidence

    def frame_diff_new_threshold(self, df, framerange, current_threshold, min_freezing_duration):
        return self.define_new_threshold_by_completion(
            df, 'activity', 'pix_freezing', framerange, current_threshold, min_freezing_duration)

    def node_velocity_new_threshold(self, df, framerange, current_threshold, min_freezing_duration):
        return self.define_new_threshold_by_completion(
            df, 'activity', 'nodes_freezing', framerange, current_threshold, min_freezing_duration)

    @staticmethod
    def _flip_short_runs(arr: np.ndarray, value: bool, min_length: int, inclusive: bool) -> np.ndarray:
        """copy of `arr` where the runs of `value` shorter than min_length (<= if inclusive) are flipped"""
        arr = arr.copy()
        if len(arr) == 0:
            return arr
        starts, stops = _run_edges(arr)
        lengths = stops - starts
        short = (lengths <= min_length) if inclusive else (lengths < min_length)
        short &= arr[starts] == value
        arr[np.repeat(short, lengths)] = not value
        return arr

    def correct_isolate_freezing_sequences(self, arr: np.ndarray, minLength: int) -> np.ndarray:
        """True runs of length <= minLength are flipped to False (boolean 1D array in, new array out)"""
        return self._flip_short_runs(arr, True, minLength, inclusive=True)

    def correct_invert_isolate_freezing_sequences(self, arr: np.ndarray, minLength: int) -> np.ndarray:
        """False runs of length < minLength are flipped to True (boolean 1D array in, new array out)"""
        return self._flip_short_runs(arr, False, minLength, inclusive=False)

    def child_false_lengths_per_sequence(self, df, raw_col='raw_dilate', seq_col='sequence'):
        """for each freezing sequence: lengths of the False blocks of `raw_col` (count / mean / blocks)"""
        results = {}
        for seq_id, group in df.dropna(subset=[seq_col]).groupby(seq_col):
            arr = group[raw_col].to_numpy(dtype=bool)
            edges = np.diff(np.concatenate(([True], arr, [True])).astype(int))
            lengths = np.flatnonzero(edges == -1) - np.flatnonzero(edges == 1)
            results[seq_id] = {
                'blocks': lengths.tolist(),
                'mean_length': lengths.mean() if len(lengths) else 0.0,
                'count': len(lengths),
            }
        return results

    def identify_freezing_sequences(self, df, freezing_col):
        """
        Label the freezing sequences ('sequence', Int64, NaN when not freezing), their 'std' and a
        'confidence' = 1 - (count_freezing - count_raw) / count_freezing, per sequence.
        """
        is_freezing = df[freezing_col]
        block = (is_freezing != is_freezing.shift()).cumsum()
        df['sequence'] = block.where(is_freezing).rank(method='dense').astype('Int64')

        df['std'] = df['sequence'].map(df.groupby('sequence')[freezing_col].std())

        count_freezing = df.groupby('sequence')[freezing_col].sum()
        count_raw = df.groupby('sequence')['raw_freezing'].sum()
        confidence_per_sequence = 1 - ((count_freezing - count_raw) / count_freezing)
        confidence_per_sequence = confidence_per_sequence.replace([float('inf'), float('-inf')], float('nan'))
        df['confidence'] = df['sequence'].map(confidence_per_sequence)
        return df

    def find_freezing_sequences(self, df):
        """
        Adds 'length' (frames of the sequence the row belongs to, 0 if none).
        Returns df, [(start_frame, end_frame, length), ...] and the mean sequence length (frames).
        """
        df_filtered = df.dropna(subset=['sequence'])
        block_ranges = df_filtered.groupby('sequence')['frame_idx'].agg(
            [('start_frame', 'first'), ('end_frame', 'last')])
        block_ranges['length'] = block_ranges['end_frame'] - block_ranges['start_frame'] + 1

        freezing_sequences = list(block_ranges.itertuples(index=False, name=None))
        df['length'] = df['sequence'].map(block_ranges['length'].to_dict()).fillna(0).astype(int)

        lengths = block_ranges['length'].tolist()
        mean_freezing_length = sum(lengths) / len(lengths) if lengths else 0

        _dbg(f"freezing sequences: {freezing_sequences}")
        _dbg(f"number of freezing sequences : {len(freezing_sequences)} with mean length : {mean_freezing_length}")
        return df, freezing_sequences, mean_freezing_length

    def create_pix_parameters_dict(self,video_files_list,
                              freezing_analysis_type,
                              roi_pos, roi_size,
                              frameDiff_noise_threshold,
                              freezing_threshold,
                              framerate,
                              freezing_min_duration,
                              analysis_duration=0):
        #create dictionnary
        parameters_dict={"video_files":video_files_list,
                         "framerate":framerate,
                         "freezing_mode":freezing_analysis_type,
                         "roi_pos":roi_pos,
                         "roi_size":roi_size,
                         "framediff_noise_threshold":frameDiff_noise_threshold,
                         "freezing_threshold":freezing_threshold,
                         "freezing_min_duration":freezing_min_duration,
                         "analysis_duration":analysis_duration}  # seconds, 0 = until the end
        return parameters_dict

    def create_nodes_parameters_dict(self,track_files_list,
                              freezing_analysis_type,
                              nodes_dict,
                              pixel_size,
                              freezing_threshold,
                              framerate,
                              freezing_min_duration,
                              analysis_duration=0):
        parameters_dict={"track_files":track_files_list,
                         "nodes_map":nodes_dict,
                         "framerate":framerate,
                         "freezing_mode":freezing_analysis_type,
                         "pixel_size":pixel_size,
                         "freezing_threshold":freezing_threshold,
                         "freezing_min_duration":freezing_min_duration,
                         "analysis_duration":analysis_duration}  # seconds, 0 = until the end

        return parameters_dict

    def save_results_asjson(self, parameters_dict, freezing_values_dict_list, raw_folder):
        """
        write freezing_template.json (parameters) and summary_freezing_Results.json (values) in raw_folder
        returns : parameters json and summary_results json (as read back from the files)
        """
        outputs = {"freezing_template.json": parameters_dict,
                   "summary_freezing_Results.json": freezing_values_dict_list}
        saved = {}
        for file_name, content in outputs.items():
            path = os.path.join(raw_folder, file_name)
            with open(path, "w") as outfile:
                json.dump(content, outfile, indent=4)
            with open(path, "r") as openfile:
                saved[file_name] = json.load(openfile)
        return saved["freezing_template.json"], saved["summary_freezing_Results.json"]

    @staticmethod
    def _write_results_csv(JSONresults, path):
        """freezing_Results.csv from the JSON results (list of dicts): columns are the keys of the first dict"""
        freezing_results_path = os.path.join(path, 'freezing_Results.csv')
        with open(freezing_results_path, mode='w', newline='') as file:
            writer = csv.writer(file)
            for row_number, result in enumerate(JSONresults):
                if row_number == 0:
                    writer.writerow(result.keys())
                writer.writerow(result.values())
        _dbg(f"CSV file '{freezing_results_path}' created successfully!")
        return freezing_results_path

    def save_JSONresults_as_csv(self, JSONresults, path):
        """create freezing_Results.csv (see _write_results_csv) and tell the user"""
        self._write_results_csv(JSONresults, path)
        QMessageBox.warning(self, "Freezing analysis", "Freezing analysis completed !", QMessageBox.Ok)


def resource_path(relative_path):
    """ Get absolute path to resource, works for dev and for PyInstaller """
    if getattr(sys, 'frozen', False):  # Check if the app is frozen
        base_path = sys._MEIPASS
    else:
        base_path = os.path.abspath(".")
    return os.path.join(base_path, relative_path)


if __name__ == '__main__':

    # create pyqt5 app
    # Enable high DPI scaling
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)
    app = QApplication(sys.argv)

    qss = QSSHelper.open_qss(os.path.join('Imagys_blue', 'Imagys-blue.qss'))
    app.setStyleSheet(qss)

    # Connect the signal from DotManager to ListManager's update method
    # create the instance of our Window
    splash_screen = SplashScreen()

    splash_screen.show()

    # start the app
    sys.exit(app.exec())
