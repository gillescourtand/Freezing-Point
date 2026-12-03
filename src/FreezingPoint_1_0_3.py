# -*- coding: utf-8 -*-
"""
Freezing Point

Created on sept 2024

@author: Annachiara Guglietti & Gilles courtand

Application for freezing analysis in mice based on markerless tracking (sleap/deeplabcut)
- video player (frame by frame, zoom)
- plot visualisation (speed, freezing sequences)
- nodes display in situation (video overlay)
- outlier nodes detection
- scale definition
- composite interface (Dock)


version python 3.5, opencv3, 64bit et GUI Qt5, pyqtgraph
GUI skinning based on the use of style sheets (qss)

This version use pyqtgraph's dock widget system.
The dockarea system allows the design of user interfaces which can be rearranged by
the user at runtime. Docks can be moved, resized, stacked, and torn out of the main
window. This is similar in principle to the docking system built into Qt, but
offers a more deterministic dock placement API (in Qt it is very difficult to
programatically generate complex dock arrangements). Additionally, Qt's docks are
designed to be used as small panels around the outer edge of a window. Pyqtgraph's
docks were created with the notion that the entire window (or any portion of it)
would consist of dockable components.


2024 -
v2 : add splash screen with drag'n drop to pre-process files/video
v3 : -auto threshold
     - refinement by user
     - release for windows
v4 : - Display freezing sequences when double-click on file
     - Resize detailview/tableview
     - display smoothed version of frame_diff
     - display detailed frame_diff curve
     - add threshold, std, warning in table view
     - calculate new optimal threshold (median value)

v7 : from v6b2
    - remove fiber processing
    - re-implement track analysis
    - correct user refine threshold
v7a : use modified/corrected framerate (sometime the framerate get from video is uncorrect = playing famerate)
v7b : implement multiprocessing framediff as an option
v7b4 : split function batch_video_analysis (in process_freezing_7b4) to have independants methods
        - calculate_freezing function
        - pix_freezing_measurements
        (can be used for user refined threshold too)
v7d : update gui and adapt function to process_freezing_7b4 - split videos and tracks listWidgets
v7d1 : correct user new threshold apply for nodes analysis
v8 : - fuse manual scoring and result file
v8b : -use new multiprocessing with thread to free the gui
      -ice-cube progress-gif
      -frame size adaptable median filter
v8b1 : correction plot display indexed on frame_idx : allow display non continuous frames values

v8b2 : correct node manual threshold
      adapt threshold increment to nose velocity
      #TODO: implement pixelSize (not yet...)
v8b3 :
    - correct linear region behavior
    -
v8b6 :
    - correct map nodes bug and displace function tracks analysis
    - user threshold finaly corrected (preview)

v8c :
    - auto load json file if no template is loaded
v9 :
    - filter column headers to show in create_listView_with_dataFrame_headers
    - sort listview by name (not path !!!)
    #TODO : rename "pix_freezing" and "nodes_freezing" as FREEZING--> must change the name everywhere in the software !!!

v9c : use frame_diff_preload_or_multi_8b6 with interpolation_nearest to resize

v1.0.0 : - correct bug on preview user threshold : apply find-freezing_sequence to calculate length column
        - sort results files and video after analysis in the main gui
        - create a "dilated rawfreezing" to visualize some freezing sequence not taken in account
        (just visual help)
        - correct bug to automatically load template file
        - correct refresh nodes display when no node is deselected
        - TODO : --rename "pix_freezing" and "nodes_freezing" as FREEZING--> must change the name everywhere in the software !!!

v1.0.1d : - implement a new json parameters file as template
          - correct a bug in calculate_user_freezing_threshold (now use : result.dataframe.copy())
          - create a new folder when apply new treshold (stop overwriting)
v1.0.1e : - correction deeplabcut load file
          - put min freezing duration with manual threshold
          - replace doubleclick by simpleclick to display video or load result file
v1.0.1f : - implement treeview instead of listview for measurement display
      f1  - dpi scaling
          - correct color for node threshold preview
      f2  - change listview behavior : sorting and filename display
      f3  - some code improvement
          - modification sleap file format (file with missing frames)

v1.0.1g : - implement add_manual_scoring
v1.0.1g2: - check framerate homogeneity in video batch
            - display video after load/drag
            - replace framediff by activity
            - correct a bug in load data (nodes freezing results don't have to be reindexed like sleap_analysis')
v1.0.1g3: - correct freezing preview (--> self.min_freezing_duration_preview_btn.clicked.connect(self.preview_user_freezing_threshold)
)
v1.0.1g4: - correct user_manual_threshold apply() (individual freezing result not correctly updated)
v1.0.2:
    - replace std in find_threshold by first derivative
    - simplify post processing with close + median + reprocess_low_confidence
    - implement variable 'confidence' as (freezing-raw)/raw and replace sequences lower than 1 by 'closed'raw
    - correct manual threshold calculation
v1.0.2a:
    - remove keyboard library
    - correct some exact icons path (PNG-->png)
v1.0.2c:
    - fix total freezing result after applying new user threshold

v1.0.3 : behaviour-identical cleanup (same GUI)
    - uses process_freezing_1_0_3, video_player_7, process_manual_scoring_1_0_0
    - print replaced by logging (debug level); dead commented code and unused imports removed
    - total freezing time computed by one helper (total_freezing_seconds)
    - preview_freezing_threshold: one code path for pixel and nodes freezing
    fixes:
    - create_new_freezing_summary: read the file path from the item data (the text is only the file name),
      nodes branch was crashing (missing total_duration, undefined fileName/self.nodes_dict,
      tracks_analyzer.calculate_speed_per_bin) and the template is reloaded with the matching loader
    - apply new threshold keeps the analysis window of the automatic analysis (start frame, duration): the start
      frame of every result file is read from summary_freezing_Results.json (or deduced from the first frame_idx of
      the csv), the calculations (bins, durations) are done from the start of the window, the csv files keep the
      frame index of the video and start_frame / start_time / analyzed_duration / analysis_duration are saved
    - load_resultFile_inList: no more NameError when the selection is not a folder
    - calculate_user_freezing_threshold / apply_user_freezing_threshold / add_user_freezing_threshold:
      no more UnboundLocalError when the result file type is not a freezing type; apply stops when
      the directory dialog is cancelled
"""

r"""  ***<unknown>:56: SyntaxWarning: invalid escape sequence '\D'--> use r'''...'''
create exe app:
pyinstaller
pyinstaller --onefile --splash D:\Developpements\Python\Freezing\version_1.0.2\Imagys_blue\splash_cube_mouse_pano_102.png --add-data "D:\Developpements\Python\Freezing\version_1.0.2\Imagys_blue\*;Imagys_blue" --icon="D:\Developpements\Python\Freezing\version_1.0.2\Imagys_blue\freezed_mouse.ico" FreezingPoint_1_0_2a.py
Test the exe : cmd my_app.exe>>"logfile.txt"

pipreqs is a tool that generates a requirements.txt file for your Python project based on imports in your project and not just the packages installed in your Python environment. This often results in a cleaner and more accurate requirements.txt file.
Installing pipreqs:
pip install pipreqs

Generating requirements.txt with pipreqs:
pipreqs /path/to/project

"""

"""folders organisation :
root_folder
- folder Imagys_blue
- folder modules
-- video_player_6.py
- file process_freezing.py
- file FreezingPoint.py

"""


import logging
import os
import sys

import pickle
import json
import time
from PyQt5.QtWidgets import (QWidget,QMainWindow, QApplication, QMessageBox, QFileDialog,
                             QPushButton, QLineEdit, QSlider, QLabel, QSplitter,
                             QComboBox, QSpinBox, QCheckBox,
                             QVBoxLayout,QHBoxLayout,QMenu, QColorDialog, QAction, QFrame,
                             QListWidget, QListWidgetItem, QTableWidget, QTableWidgetItem, QTreeView
                             ) #QDoubleSpinBox, QGroupBox, QListView, QTableView, QInputDialog,

from PyQt5.QtCore import Qt, QDir, pyqtSignal
import pyqtgraph as pg
from PyQt5.QtGui import QStandardItem, QStandardItemModel, QColor, QIcon, QDragEnterEvent, QDropEvent
import pyqtgraph.ThreadsafeTimer
from pyqtgraph.dockarea import DockArea as DockArea
from pyqtgraph.dockarea import Dock as Dock

import numpy as np
import math


import pandas as pd


#chemin du dossier contenant le module video
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from modules import video_player_7 as vp
from modules import process_manual_scoring_1_0_0 as process_manual_scoring
from Imagys_blue.qsshelper import QSSHelper
import process_freezing_1_0_3 as process_freezing

log = logging.getLogger(__name__)


def _dbg(*args):
    """Replacement of the former print calls: debug-level log (enable with logging.DEBUG)."""
    log.debug(" ".join(str(a) for a in args))


calculationsDict = {}
""" dictionnaire des calculs à éffectuer sur les données
- en clé : le nom de la mesure
- en valeurs : une liste : [type de mesure, point1,point2,point3,point4]
pour chaque point son nom ou None
"""


class ResultsData : #DLCdata, sleapdata:
    """define variables used to manage dataframes
    """
    def __init__(self):
        self.csvfilePath=""
        self.dataFrame=[]
        self.xCorrected=()
        self.lastClicked = []
        self.corrSelectedTrackersList=[]
        self.datasSelectedTrackersList=[]
        self.dataFrameCorrected=[]
        self.xValuesSubgnd=[]
        self.xValuesFiltered=[]
        self.dataFrameRelativeCoord=[]


class Measure_Var :
    """ define variables used for measurements
    """
    def __init__(self):
        self.noTarget=True
        self.phaseTimer=0
        self.phaseNumber=0
        self.currentEventInList=0
        self.var=[]

        self.measuredLivefps=00
        self.measuredPlayfps=00
        self.frameCount=0
        self.timeToUpdate=0
        self.idxResultArray=0

        self.scale=1
        self.scaleUnit="pixel"

        self.timeStart=0
        self.timeEnd=0

        self.cropArea=[]

        self.batchFiles=[]


class Analysis_Settings :
    """ define settings used for analysis
    """
    def __init__(self):
        self.framerateFactor=1

        self.scale=1
        self.scaleUnit="pixel"

        self.duration=60
        self.nbFramesToAnalyze=0


def update_toolTip(item):
    videoInfo='{0} \n size : {1}, {2} \n frames : {3} at {4} fps'.format(video.path,int(video.width),int(video.height),int(video.nbFrames),int(video.fps))
    item.setToolTip(videoInfo)


def display_video(item_from_listView):
    _dbg(f"Load video {item_from_listView.text()}")
    videoFile = item_from_listView.data(Qt.UserRole)  # Retrieve full path
    _dbg(videoFile)
    if videoFile!="" :
        video.path=videoFile
        videoDisplay_Widget.plotView.setTitle(videoFile)
        videoPlayer_Widget.init_video(str(videoFile))
        #activation de l'interface
        activate_interface("load video")

def activate_interface(context):
    """rend accessible les boutons pour la lecture de la video"""
    if context=="load video":
        videoPlayer_Widget.playVideo_btn.setEnabled(True)
        videoPlayer_Widget.playVideo_btn.setChecked(False)
        videoPlayer_Widget.timeLine_slider.setEnabled(True)
        videoPlayer_Widget.stepFwdVideo_btn.setEnabled(True)
        videoPlayer_Widget.stepBwdVideo_btn.setEnabled(True)

#------------------------------------------------------------------------------------

def debounce(s):
    """Decorator ensures function that can only be called once every `s` seconds.
    """
    def decorate(f):
        t = None

        def wrapped(*args, **kwargs):
            nonlocal t
            t_ = time.time()
            if t is None or t_ - t >= s:
                result = f(*args, **kwargs)
                t = time.time()
                return result
        return wrapped
    return decorate

#--------------------------------------------------------------------------------------------

def frame_processing(iframe):
    # videoPlauer_widget.analysisSignal
    #tester si un fichier data est ouvert
    if len(ui.resultsData.dataFrame)>0 :
        trackersToDisplayList=load_markers(videoPlayer_Widget.timeLine_slider.value())
        if len(trackersToDisplayList)>0 :
            set_mark_DLC(trackersToDisplayList)
        # else :


def get_selected_trackers():
    """
    create nodes list from checked item in listview
    """
    trackersList=[]

    model = ui.treeView_dataMarker.model()
    if model!=None:

        for index in range(model.rowCount()):
            item = model.item(index)
            # Check if this is a parent item (group)
            if (item.text()=="position" and
                item.checkState()==Qt.Checked):
                for child_index in range(item.rowCount()):
                    child_item = item.child(child_index)
                    pointName = child_item.text()
                    pointColor = child_item.data(Qt.DecorationRole).getRgb()
                    trackersList.append((pointName, pointColor))

            if item.hasChildren():
                # Iterate through children of this group
                for child_index in range(item.rowCount()):
                    child_item = item.child(child_index)
                    if child_item.checkState() == Qt.Checked:
                        pointName = child_item.text()
                        pointColor = child_item.data(Qt.DecorationRole).getRgb()
                        trackersList.append((pointName, pointColor))
            else:
                if item.checkState() == Qt.Checked:
                    pointName = item.text()
                    pointColor=item.data(1).getRgb()
                    trackersList.append((pointName,pointColor))

        return trackersList
    else :
        return []


def trackers_listView_changed():
    """
    update listview and refresh plot
    """
    create_markers_list()
    plot_selected_datas()


def plot_selected_datas():
    """
    plot checked node/result
    """
    reset_plot()
    plotList=get_selected_trackers() #plotlist = [pointName,pointColor]
    if len(plotList)>0 :
        plot_data_frame(plotList)
        trackersToDisplayList=load_markers(videoPlayer_Widget.timeLine_slider.value())
        if ui.result_file_type_comboBox.currentText()!="Video freezing file":
            set_mark_DLC(trackersToDisplayList)

def plot_data_frame(pointsList):
    """
    pointsList : tuple list [(column_name,color)]
    """
    df=ui.resultsData.dataFrame.copy()
    numDatas=[]
    numDatax=[]
    numDatay=[]
    position_checked=False

    for tracker in pointsList :
        pointName=tracker[0]
        pointColor=tracker[1]
        if pointName=="position" :
            position_checked=True

    for tracker in pointsList :
        pointName=tracker[0]
        pointColor=tracker[1]

        if ui.result_file_type_comboBox.currentText()=="DLC file (.csv)":
            #récupérer les entêtes de colonne/sous colonne
            # séparés par une virgule dans la listView

            nodex=pointName.replace("_xy",",x")
            nodey=pointName.replace("_xy",",y")
            nodexTuple=nodex.split(",")
            nodeyTuple=nodey.split(",")

            datax=df.loc[0:,(nodexTuple[0],nodexTuple[1])].astype(float).values
            datay=df.loc[0:,(nodeyTuple[0],nodeyTuple[1])].astype(float).values
            numDatax=datax.tolist()
            numDatay=datay.tolist()
            pen=pg.mkPen(pointColor,width=2)
            ui.plot5.plot(numDatax,pen=pen,clear=False)
            penDash=pg.mkPen(pointColor,width=2,style=Qt.DashLine)
            ui.plot5.plot(numDatay,pen=penDash,clear=False)
            datasize=len(numDatax)

        elif ui.result_file_type_comboBox.currentText()=="Sleap file (.csv)" :
            #récupérer les entêtes de colonne

            if ".xy" in pointName :
                nodex=pointName.replace(".xy",".x")
                nodey=pointName.replace(".xy",".y")
                datax=df.loc[0:,(nodex)].astype(float).values
                datay=df.loc[0:,(nodey)].astype(float).values
                numDatax=datax.tolist()
                numDatay=datay.tolist()
                pen=pg.mkPen(pointColor,width=2)
                ui.plot5.plot(numDatax,pen=pen,clear=False)
                penDash=pg.mkPen(pointColor,width=2,style=Qt.DashLine)
                ui.plot5.plot(numDatay,pen=penDash,clear=False)
                datasize=len(numDatax)

            else :
                datas=df.loc[0:,(pointName)].astype(float).values
                _dbg(" ")
                numDatas=datas.tolist()
                pen=pg.mkPen(pointColor,width=2)
                ui.plot5.plot(numDatas,pen=pen,clear=False)
                datasize=len(numDatas)

        elif ui.result_file_type_comboBox.currentText()=="Track freezing file":
            #récupérer les entêtes de colonne

            if pointName=="nodes_freezing" :
                create_freezing_linearRgn(df,pointColor,ui.seqRgn)
                datasize=df["frame_idx"].size
            elif pointName=="warning":
                #add vertical line for each 1 value
                color_pen=pg.mkPen(pointColor, width=0.5, alpha=100)
                plot_from_singleValue_dataframe(df, 'warning', 'frame_idx', 'activity', ui.plot5, color_pen)

            # elif pointName=="Start frame":

            elif pointName=="raw_freezing":
                color_pen=pg.mkPen(pointColor, width=0.5, alpha=100)
                plot_from_boolean_dataframe(df, 'raw_freezing', 'frame_idx', 'activity', ui.plot5,color_pen)

            elif pointName=="manual_scoring":

                datas=df.loc[0:,(pointName)].astype(float).values
                _dbg(" ")
                numDatas=datas.tolist()

                y_min, y_max = 0, df['activity'].max()
                y_max=y_max/2
                numDatas = [i * y_max for i in numDatas]
                pen=pg.mkPen(pointColor,width=2)
                ui.plot5.plot(numDatas,pen=pen,clear=False)

                datasize=len(numDatas)

            elif ".xy" in pointName and position_checked==False:
                nodex=pointName.replace(".xy",".x")
                nodey=pointName.replace(".xy",".y")
                datax=df.loc[0:,(nodex)].astype(float).values
                datay=df.loc[0:,(nodey)].astype(float).values
                numDatax=datax.tolist()
                numDatay=datay.tolist()
                pen=pg.mkPen(pointColor,width=2)
                ui.plot5.plot(numDatax,pen=pen,clear=False)
                penDash=pg.mkPen(pointColor,width=2,style=Qt.DashLine)
                ui.plot5.plot(numDatay,pen=penDash,clear=False)
                datasize=len(numDatax)

            else :
                datas=df.loc[0:,(pointName)].astype(float).values
                _dbg(" ")
                numDatas=datas.tolist()
                pen=pg.mkPen(pointColor,width=2)
                ui.plot5.plot(numDatas,pen=pen,clear=False)
                datasize=len(numDatas)

        else : #pix freezing analysis file

            # display pix_freezing as "linear regions"
            if pointName=="pix_freezing":
                create_freezing_linearRgn(df,pointColor,ui.seqRgn)
                datasize=df["frame_idx"].size

            elif pointName=='activity' :#"frame_diff":
                # add a column in dataframe with smoothed frame_diff
                window_size = 12  # Adjust as needed
                df['smooth_frame_diff']=moving_average(df['activity'].values, window_size)
                ydatas=df.loc[0:,('smooth_frame_diff')].astype(float).values
                xdatas=df.loc[0:,('frame_idx')].astype(float).values
                ynumDatas=ydatas.tolist()
                xnumDatas=xdatas.tolist()
                pen=pg.mkPen(pointColor,width=2)
                ui.plot5.plot(xnumDatas,ynumDatas,pen=pen,clear=False)
                datasize=len(xnumDatas)

            elif pointName=="warning":
                #add vertical line for each 1 value
                color_pen=pg.mkPen(pointColor, width=0.5, alpha=100)
                plot_from_singleValue_dataframe(df, 'warning', 'frame_idx', 'activity', ui.plot5, color_pen)

            # elif pointName=="Start frame":

            elif pointName=="raw_freezing":
                color_pen=pg.mkPen(pointColor, width=0.5, alpha=100)
                plot_from_boolean_dataframe(df, 'raw_freezing', 'frame_idx', 'activity', ui.plot5,color_pen)

            elif pointName=="manual_scoring":

                datas=df.loc[0:,(pointName)].astype(float).values
                _dbg(" ")
                numDatas=datas.tolist()

                y_min, y_max = 0, df['activity'].max()
                y_max=y_max/2
                numDatas = [i * y_max for i in numDatas]
                pen=pg.mkPen(pointColor,width=2)
                ui.plot5.plot(numDatas,pen=pen,clear=False)

                datasize=len(numDatas)

            else :

                ydatas=df.loc[0:,(pointName)].astype(float).values#sauter la première ligne "coords"
                xdatas=df.loc[0:,("frame_idx")].astype(float).values#sauter la première ligne "coords"
                _dbg(" ")
                ynumDatas=ydatas.tolist()
                xnumDatas=xdatas.tolist()
                pen=pg.mkPen(pointColor,width=2)
                ui.plot5.plot(xnumDatas,ynumDatas,pen=pen,clear=False)
                datasize=len(xnumDatas)

        #TODO: afficher en abscisse les numéros de frame si la sequence résultat ne démarre pas à 0

    redraw_interactives_plotLines(datasize)

#TODO: open H5 format + use polars for dataframe
def format_dlc_data(df):
    """
    remove useless column : likelihood
    """
    _dbg("")

    #delete "likelihood" columns : in multiindex use level
    if 'likelihood' in df.columns:
        df.drop('likelihood', axis=1, level=1, inplace=True)
    # else:

    return df

def format_sleap_data(df):
    """
    remove useless column : *.score
    """
    #convert string to float #pas nécessaire
    _dbg("")

    #in sleap when no node is detected the row corresponding to the frame with no value is not created ()
    #so the index is not continuous (1,2,3,4,5,6,11,12)
    #in sleap gui select export video "with all frames"... if possible !!!

    #reindex the datas
    # Set 'frame_idx' as the index
    df.set_index('frame_idx', inplace=True)
    # If you need to access frame_idx as a column, avoid setting it as the index

    #duplicated values in index raises an error when reindexing
    _dbg("Duplicated index values found : ",df[df.index.duplicated()])
    df = df[~df.index.duplicated()]

    # Reindex the DataFrame based on the maximum frame_idx
    max_frame_idx = df.index.max()

    # Reindex the DataFrame from 0 to max_frame_idx
    new_index = range(0, max_frame_idx+1)  # Start at 0

    df_reindexed = df.reindex(new_index).reset_index()

    # Interpolate missing values
    df_reindexed = df_reindexed.interpolate(method='linear')
    # Fill any remaining NaN at the beginning with 0
    df_reindexed = df_reindexed.fillna(0)

    #delete ".score" columns
    df_reindexed.drop(df_reindexed.columns[df_reindexed.columns.str.contains('.score')], axis=1, inplace=True)

    return df_reindexed

def format_pixel_analysis_file(df):
    _dbg("")
    return df

def format_track_analysis_data(df):
    _dbg("")
    return df

def create_markers_list():
    """
    create list resultsData.corrSelectedTrackersList
    with checked nodes and corresponding color
    """
    # get the names and color list of the selected in the listView
    trackersList=get_selected_trackers()

    if len(trackersList)>0 :
        ui.resultsData.corrSelectedTrackersList.clear()
        for item in trackersList :
            if ui.result_file_type_comboBox.currentText()=="DLC file (.csv)":
                if "_xy" in item[0] :
                    nodeName=item[0].replace("_xy","")
                    ui.resultsData.corrSelectedTrackersList.append((nodeName,item[1]))
            elif (ui.result_file_type_comboBox.currentText()=="Sleap file (.csv)"
                  or ui.result_file_type_comboBox.currentText()=="Track freezing file"):
                if ".xy" in item[0] :
                    nodeName=item[0].replace(".xy","")
                    ui.resultsData.corrSelectedTrackersList.append((nodeName,item[1]))
    # else :


def load_markers(index):
    """
    load checked nodes (position and color) and show overlay on the video
    return : ui.resultsData.datasSelectedTrackersList
    """
    create_markers_list()

    #récupérer les données correspondant à chaque tracker
    selectedDatas=[]
    if ui.result_file_type_comboBox.currentText()=="DLC file (.csv)":
        for tracker in ui.resultsData.corrSelectedTrackersList :
            #corriger les coordonnées y pour l'affichage dans pyqtgraph'
            selectedDatas.append((ui.resultsData.dataFrame.loc[index,(tracker[0],'x')],
                                 video.height-ui.resultsData.dataFrame.loc[index,(tracker[0],'y')]))
        #prendre la 2e ligne à partir de l'index 1 donc +1 pour le numéro de frame (à partir de 0)

    elif (ui.result_file_type_comboBox.currentText()=="Sleap file (.csv)"
          or ui.result_file_type_comboBox.currentText()=="Track freezing file"):

        # Filter the DataFrame to get the corresponding 'x' and 'y' values
        result = ui.resultsData.dataFrame[ui.resultsData.dataFrame['frame_idx'] == index]

        for tracker in ui.resultsData.corrSelectedTrackersList :
            #corriger les coordonnées y pour l'affichage dans pyqtgraph'
            #vérifier que les données sélectionnées sont des coordonnées pour positionner le marqueur
            #les courbes de velocité, distance ne produisent pas de marqueur
            try :

                selectedDatas.append((result[tracker[0]+'.x'].values[0] if not result.empty else 0,
                                      video.height-result[tracker[0]+'.y'].values[0] if not result.empty else 0))
                #TODO: le marqueur peut être manquant dans le fichier : non détecté
            except :
                pass
    else : pass

    ui.resultsData.datasSelectedTrackersList=tuple(zip(ui.resultsData.corrSelectedTrackersList,selectedDatas))
    return ui.resultsData.datasSelectedTrackersList


# Moving Average
def moving_average(data, window_size):
    return np.convolve(data, np.ones(window_size) / window_size, mode='same')


def create_freezing_linearRgn(df,color,actual_seqRgn):
    freezing_sequences=[]

    framerate=splash_screen.video_fps
    min_length=ui.min_freezing_duration_slider.value()/10
    min_length_inFrames=min_length*framerate
    freezing_sequences=ui.select_freezing_sequence_by_length(df,min_length_inFrames)

    fill_color=(color[0],color[1],color[2],80)

    for item in actual_seqRgn :
        ui.plot5.removeItem(item)
    actual_seqRgn.clear()
    for seq in freezing_sequences :
        actual_seqRgn.append(pg.LinearRegionItem([seq[0],seq[1]],movable=False,brush=fill_color,pen=fill_color))
        ui.plot5.addItem(actual_seqRgn[-1])


def redraw_interactives_plotLines(lenDatasToPlot) :
    ui.plot5.addItem(ui.lineFrame5V, ignoreBounds=True)
    ui.plot5.addItem(ui.lineFrame5H, ignoreBounds=True)
    #récupérer la largeur de la linear Region (interval)
    edgeMin,edgeMax=ui.regionlr.getRegion()
    ui.plot5.removeItem(ui.regionlr)
    #positionner la framelineV en fonction de la timeLine
    ui.lineFrame5V.setValue(videoPlayer_Widget.timeLine_slider.value())

    ui.regionlr = pg.LinearRegionItem([edgeMin,edgeMax], bounds=[0,lenDatasToPlot], movable=True)
    ui.regionlr.sigRegionChangeFinished.connect(update_detail_Plot)
    ui.plot5.addItem(ui.regionlr)


def plot_from_singleValue_dataframe(df, value_column, x_column, y_column, plot_widget,color_pen):
    """
    Standalone function to add vertical lines to existing plot

    Args:
        df: pandas DataFrame
        bool_column: name of boolean column
        x_column: name of x-axis column
        y_column: name of y-axis column for determining line height
        plot_widget: pyqtgraph PlotWidget instance
    """
    # Get x-positions where boolean is True
    true_mask = df[value_column]> 0
    x_positions = df.loc[true_mask, x_column].values

    if len(x_positions) == 0:
        return

    # Get y-range
    # y_min, y_max = df[y_column].min(), df[y_column].max()
    y_min, y_max = 0, df[y_column].max()
    # y_min -= margin

    # Create line segments
    x_coords = np.repeat(x_positions, 2)
    y_coords = np.tile([y_min, y_max], len(x_positions))
    connect = np.ones(len(x_coords), dtype=bool)
    connect[1::2] = False

    # Add to plot
    lines = pg.PlotDataItem(
        x=x_coords,
        y=y_coords,
        pen=color_pen,#pg.mkPen((20,110,100), width=0.5, alpha=100)
        connect=connect
    )
    plot_widget.addItem(lines)

    return lines

def plot_from_boolean_dataframe(df, bool_column, x_column, y_column, plot_widget,color_pen):
    """
    Standalone function to add vertical lines to existing plot

    Args:
        df: pandas DataFrame
        bool_column: name of boolean column
        x_column: name of x-axis column
        y_column: name of y-axis column for determining line height
        plot_widget: pyqtgraph PlotWidget instance
    """
    # Get x-positions where boolean is True
    true_mask = df[bool_column]== True
    x_positions = df.loc[true_mask, x_column].values

    if len(x_positions) == 0:
        return

    # Get y-range
    # y_min, y_max = df[y_column].min(), df[y_column].max()
    y_min, y_max = 0, df[y_column].max()
    y_max=y_max/2

    # Create line segments
    x_coords = np.repeat(x_positions, 2)
    y_coords = np.tile([y_min, y_max], len(x_positions))
    connect = np.ones(len(x_coords), dtype=bool)
    connect[1::2] = False

    # Add to plot
    lines = pg.PlotDataItem(
        x=x_coords,
        y=y_coords,
        pen=color_pen,#pg.mkPen((20,110,100), width=0.5, alpha=100)
        connect=connect
    )
    plot_widget.addItem(lines)

    return lines


def apply_correction():
    """
    save new coordinates after manual node correction
    """
    frameIndex=videoPlayer_Widget.timeLine_slider.value()
    #récupérer les coordonnées des points

    if ui.result_file_type_comboBox.currentText()=="DLC file (.csv)" :

        for pointIndex in range(len(markDLC.text)):
            limb=markDLC.text[pointIndex]
            posX=markDLC.pos[pointIndex][0]
            posY=video.height-markDLC.pos[pointIndex][1]

            ui.resultsData.dataFrame.at[frameIndex,(limb,'x')]=posX
            ui.resultsData.dataFrame.at[frameIndex,(limb,'y')]=posY

    elif ui.result_file_type_comboBox.currentText()=="Sleap file (.csv)" :
        #TODO : à adapter plus proprement avec le nom des nodes de sleap
        for pointIndex in range(len(markDLC.text)):
            limb=markDLC.text[pointIndex]
            posX=markDLC.pos[pointIndex][0]
            posY=video.height-markDLC.pos[pointIndex][1]

            ui.resultsData.dataFrame.at[frameIndex,(limb+'.x')]=posX
            ui.resultsData.dataFrame.at[frameIndex,(limb+'.y')]=posY

    plot_selected_datas()
    #rafraichir l'affichage haute résolution


#---------------------------------------------------------------------------------------------------------------


def display_node_track():

   try :
       if ui.nodeTrackDisplay_checkBox.isChecked()==True :
           nodeName="nose"

           datasX=ui.resultsData.dataFrame[f'{nodeName}.x']
           datasY=video.height-ui.resultsData.dataFrame[f'{nodeName}.y']

           #les valeurs dans le dataframe sont des string
           #transformation en liste pour plot
           datasX=datasX.tolist()
           datasY=datasY.tolist()

           track_curve.setData(datasX,datasY)

       else :
           datasX = []
           datasY = []
           track_curve.setData(datasX,datasY)

       #color trace with distance value
       #PyQtGraph does not natively support coloring the curve based on data values
   except:
        _dbg("something went wrong")

def plot_freezing_heatmap():
    if ui.nodeMapDisplay_checkBox.isChecked()==True :
        # Use only freezing frames (optional: skip if you want to plot all points)
        df_freezing = ui.resultsData.dataFrame[ui.resultsData.dataFrame['nodes_freezing']].copy()
        # Define your desired alpha value (0 = fully transparent, 255 = fully opaque)
        alpha = 50
        # Normalize 'length' to [0, 1]
        lengths = df_freezing['sequence'].values.astype(float)
        norm_lengths = (lengths - lengths.min()) / (lengths.max() - lengths.min())

        # Map to a colormap (e.g., 'hot', 'viridis', etc.)
        colormap = pg.colormap.get('CET-L12') #colormaps.get_cmap('hot')
        # --- Map normalized values to QColor objects ---
        # The `mode='qcolor'` returns QColor objects.
        qcolors = [colormap.map(val, mode='qcolor') for val in norm_lengths]

        # --- Apply a uniform alpha value to all colors ---
        for qc in qcolors:
            qc.setAlpha(alpha)

        # --- Convert QColor to pyqtgraph brushes ---
        brushes = [pg.mkBrush(qc) for qc in qcolors]

        # Plot the scatter with color based on freezing sequence duration
        # )
        # Update the scatter plot
        freezMap_scatter.setData(
                        x=df_freezing['centroid.x'].values,
                        y=video.height-df_freezing['centroid.y'].values,
                        brush=brushes
    )

    else :
        freezMap_scatter.setData(
                        x=[],
                        y=[],
                        brush=None)


def init_and_run_player():
    if videoPlayer_Widget.playVideo_btn.isChecked()==False :
        videoPlayer_Widget.playVideo_btn.setChecked(True)
        #activer la lecture de la vidéo
        video.playing=True
        videoPlayer_Widget.playpause_video()

def bufferSizeMB_update() :
    if video.frameWeight>0:
        ui.bufferSizeValMB_label.setText(str(round(ui.bufferSizeValue_slider.value()*video.frameWeight,2))+"MB")


def reset_plot():

    dataArray = np.asarray([])
    ui.plot5.clear()
    ui.plot5.plot(dataArray,clear=True)

def update_frameLine_onPlot(iframe):
    ui.lineFrame5V.setPos(int(iframe))


def display_Frame_From_Plot5():
    #déplacement du slider
    if video.nbFrames!=None:
        videoPlayer_Widget.timeLine_slider.setValue(int(ui.lineFrame5V.value()))#+1)
        trackersToDisplayList=load_markers(videoPlayer_Widget.timeLine_slider.value())
        if ui.result_file_type_comboBox.currentText()!="Video freezing file":
            set_mark_DLC(trackersToDisplayList)
    else :
        return


def update_detail_Plot():
    """
    update macro view plot
    update first and last values (to calculate user threshold)
    """

    if len(ui.resultsData.dataFrame)>0 :
        df=ui.resultsData.dataFrame.copy()
        #déplacement des limites de la zone de visualisation
        posStart, posEnd = ui.regionlr.getRegion()

        if posEnd-posStart >1:
            ui.setFirstFrameForCorrection_label.setText(str(round(posStart)))
            ui.setLastFrameForCorrection_label.setText(str(round(posEnd)))
        else:
            posEnd=posStart+2
            ui.regionlr.setRegion((posStart,posEnd))
            return

        # create subset of frame_diff
        # Create a subset based on the user-defined range
        subset_df = df[(df['frame_idx'] >= round(posStart)) & (df['frame_idx'] <= round(posEnd))]
        # Ensure the subset is valid and prepare data
        if subset_df.empty:
            _dbg("No data in the specified range.")
            return

        else:
            if 'activity' in df.columns:
                subset_df = subset_df.reset_index(drop=True)  # Reset index for safety
                frame_idx = subset_df['frame_idx'].to_numpy()  # Convert to numpy array
                activity = subset_df['activity'].to_numpy()  # Convert to numpy array

        if video.nbFrames!=None:
            # Plot the subset
            penDiff=pg.mkPen((150,40,140),width=2)
            ui.frameDiff_view_plot.plot(frame_idx, activity, pen=penDiff,clear=True)

            # Adjust the view range dynamically
            x_min, x_max = frame_idx.min(), frame_idx.max()
            y_min, y_max = activity.min(), activity.max()
            if not np.isnan(x_min) and not np.isnan(x_max) and not np.isnan(y_min) and not np.isnan(y_max):
                ui.frameDiff_view_plot.setRange(xRange=(x_min, x_max), yRange=(y_min, y_max), padding=0.1)

        else :
            return


def mouseClicked_plot5(evt):

    pos = evt[0].scenePos() #coordonnée relative au plot

    #conversion des coordonnées en coordonnées de scene
    if ui.plot5.sceneBoundingRect().contains(pos):
        mousePoint = ui.viewBox5.mapSceneToView(pos)
        #coordonnées dans le plot lié à l'image

        if evt[0].button() == 1 and video.nbFrames!=None:
            #déplacement du slider
            videoPlayer_Widget.timeLine_slider.setValue(int(mousePoint.x())+1)
            ui.lineFrame5V.setPos(int(mousePoint.x()))
            display_Frame_From_Plot5()
        else :
            return

    else:
        _dbg("plot symbol clicked")
        _dbg(pos)

        return

#------------------------------------------------------------------------------------------
#----------------------------------------------------------------------------------------

class graphMark(pg.GraphItem):
    def __init__(self):
        self.dragPoint = None
        self.dragOffset = None
        self.textItems = []
        pg.GraphItem.__init__(self)
        self.scatter.sigClicked.connect(self.clicked)
        #liste des données décrivants les positions précédentes des marqueurs
        self.lastConformation=[]
        self.size=0

    def setData(self, **kwds):
        self.text = kwds.pop('text', [])
        self.data = kwds
        if 'pos' in self.data:
            npts = self.data['pos'].shape[0]
            self.data['data'] = np.empty(npts, dtype=[('index', int)])
            self.data['data']['index'] = np.arange(npts)
        self.setTexts(self.text)
        self.updateGraph()

    def setTexts(self, text):
        for i in self.textItems:
            i.scene().removeItem(i)
        self.textItems = []
        for t in text:
            item = pg.TextItem(t,color="g")
            self.textItems.append(item)
            item.setParentItem(self)

    def updateGraph(self):
        pg.GraphItem.setData(self, **self.data)
        for i,item in enumerate(self.textItems):
            item.setPos(*self.data['pos'][i])

    def mouseDragEvent(self, ev):

        if ev.button() != Qt.LeftButton:
            ev.ignore()
            return

        if ev.isStart():
            # We are already one step into the drag.
            # Find the point(s) at the mouse cursor when the button was first
            # pressed:
            pos = ev.buttonDownPos()
            pts = self.scatter.pointsAt(pos)
            if len(pts) == 0:
                ev.ignore()
                return
            self.dragPoint = pts[0]
            ind = pts[0].data()[0]
            self.dragOffset = self.data['pos'][ind] - pos
        elif ev.isFinish():
            self.dragPoint = None
            _dbg("point has moved")
            #mise à jour des coordonnées dans le dataframe
            apply_correction()
            return
        else:
            if self.dragPoint is None:
                ev.ignore()
                return

        ind = self.dragPoint.data()[0]
        self.data['pos'][ind] = ev.pos() + self.dragOffset
        self.updateGraph()
        #affichage des valeurs dans l'interface
        update_appLabels()
        ev.accept()

    def clicked(self, pts):
        _dbg("clicked: %s" % pts)


def update_appLabels():
    """
    calcul de la distance en pixels entre le premier et le deuxième point du segment d'échelle
    """
    if ui.scale_btn.isChecked():
        scaleVect= markScale.data['pos'][1]-markScale.data['pos'][0]
        scaleSize=int(math.sqrt(scaleVect[0]**2+scaleVect[1]**2))
        ui.scaleSize_label.setText(str(scaleSize))


#----------------------------------------------------------------------------gestion de l'affichage de l'image dans un plot


def mouse_clicked(evt):
    """
    ajouter un marqueur ou une roi sur l'image
    """
    """
    #indépendamment du zoom ou du pan
    mousePoint = view.mapSceneToView(pos)
    _dbg(mousePoint)
    """

    pos = evt[0].scenePos()

    #conversion des coordonnées en coordonnées de scene
    if videoDisplay_Widget.plotView.sceneBoundingRect().contains(pos):
        """
        mousePoint = ui.viewBox.mapSceneToView(pos)
        x,y = int(mousePoint.x()),int(mousePoint.y())
        """
        mousePointFromScene=videoDisplay_Widget.gviewBox.mapToView(pos)
        #coordonnées dans le plot lié à l'image
        x0,y0=mousePointFromScene.x(),mousePointFromScene.y()
        """#ça marche aussi quand une image est chargée
        mouseImg=ui.img.mapFromScene(pos)
        _dbg(mouseImg.x(),mouseImg.y())
        """

        if evt[0].button() == 1 and ui.scale_btn.isChecked():#-----------------------------------------------------------Mark
            #calibration de l'échelle-------------------------------------------
            set_mark_scale(x0,y0)

        else :
            return
    else:
        _dbg("evt ignore")
        return

    """
    mapFromItemToView(item, obj)
        Maps obj from the local coordinate system of item to the view coordinates

    mapFromView(obj)
        Maps from the coordinate system displayed inside the ViewBox to the local coordinates of the ViewBox

    mapFromViewToItem(item, obj)
        Maps obj from view coordinates to the local coordinate system of item.

    mapSceneToView(obj)
        Maps from scene coordinates to the coordinate system displayed inside the ViewBox

    mapToView(obj)
        Maps from the local coordinates of the ViewBox to the coordinate system displayed inside the ViewBox

    mapViewToScene(obj)
        Maps from the coordinate system displayed inside the ViewBox to scene coordinates

    """
#----------------------------------------------------------------------------------

def init_scale():
    """
    déplace la barre de mesure d'échelle hors de la zone d'analyse
    """
    if ui.scale_btn.isChecked()==False : set_mark_scale(-1,-1)


def set_mark_scale(x0,y0):
    """
    affiche une barre déplaçable par l'utilisateur pour établir l'echelle de son image
    """
    pos = np.array([
            [x0,y0],
            [x0+80,y0]
            ], dtype=float)
    adj = np.array([
        [0,1]
        ])
    symbols = ['+','+']#,'o']#,'o','t','+']

    symbolBrushes=[(0,255,0),(0,255,0)]

    lines = np.array([(255,255,0,255,3),
        ], dtype=[('red',np.ubyte),('green',np.ubyte),('blue',np.ubyte),('alpha',np.ubyte),('width',float)])

    _dbg("update scale")
    markScale.setData(pos=pos, adj=adj, pen=lines, size=6, symbolBrush=symbolBrushes,symbolPen='w',symbol=symbols, pxMode=False)


def set_mark_DLC(markerList):
    """
    affiche et positionne les marqueurs sur la video en fonction des données du dataframe chargé
    l'utilisateur peut cliquer et replacer les marqueurs pour corriger les positions
    markerList=((limbName,(colorR,G,B,a)),(x,y),...)
    """
    #TODO : rafraichir l'affichage en cas de changement de couleur d'un point
    #créer le tableau de positions

    markerSize= ui.poseMarkerSize_spinbox.value()
    #adapter la taille du marker
    posList=[]
    if len(markerList)>0:
        for point in markerList :
            posList.append([point[1][0],point[1][1]])
        pos=np.asarray(posList,dtype=float)

        symbols=['o']*len(pos)

        symbolBrushes=[]
        for point in markerList :
            symbolBrushes.append(point[0][1])

        texts=[]
        for point in markerList :
            texts.append(point[0][0])
        markDLC.setData(pos=pos, size=markerSize, symbolBrush=symbolBrushes,symbolPen='w',symbol=symbols, pxMode=False, text=texts)
    else : #no marker selected
        markDLC.setData(
            pos=np.empty((0, 2)),
            size=0,
            symbolBrush=[],
            symbolPen=[],
            symbol=[],
            text=[]
            )


#--------------------------------------------------------------------------------------------------------------
#--------------------------------------------------------------------------------------------------------------


def setScale():

    if testIfNumber(ui.knownDistance_text.text())==True :
        sizeInPixel=int(ui.scaleSize_label.text())
        sizeInUnit=float(ui.knownDistance_text.text())
        varM.scale=round(sizeInUnit/sizeInPixel,2)
        varM.scaleUnit=ui.scaleUnit_comboBox.currentText()
        ui.pixelSizeValue_label.setText(str(varM.scale)+varM.scaleUnit)


def testIfNumber(value):
    try:
        float(value)
        return True
    except ValueError:
        _dbg("You must enter a number")
        message="You must enter a number"
        QMessageBox.warning(ui,"warning",message,QMessageBox.Ok)
        return False


def total_freezing_seconds(df, freezing_col, min_duration, framerate):
    """freezing time (s) of the sequences lasting at least `min_duration` seconds"""
    sequences = df.dropna(subset=['sequence'])
    valid = sequences[sequences['length'] >= min_duration * framerate]['sequence'].unique()
    return round(sequences[sequences['sequence'].isin(valid)][freezing_col].sum() / framerate, 2)


def select_directory(dir_path):
    directoryName = QFileDialog.getExistingDirectory(ui, "Select a directory",dir_path,QFileDialog.DontUseNativeDialog)
    _dbg("selected directory : ",directoryName)
    return directoryName

def open_file(fileType,fileFormat):
    """
    video : fileType= "Video file", fileFormat =  "(*.avi;*.mpg;*.mp4;*.mov;*.flv)"
    data : fileType = "Data file", fileFormat = "(*.csv)"    -->"Data file", "(*.csv)"
    state : fileType="Workspace state file", fileFormat="(*.wkp)"
    """
    filePath,_=QFileDialog.getOpenFileName(
            ui,
            "Open "+ fileType,
            QDir.homePath(),
            fileType + fileFormat
                )
    _dbg("open :", filePath)
    return filePath


#--------------------------------------------------------------------------------------------------------BATCH MODE


def convert_bytes(num):
    """
    this function will convert bytes to MB.... GB... etc
    """
    for x in ['bytes', 'KB', 'MB', 'GB', 'TB']:
        if num < 1024.0:
            return "%3.1f %s" % (num, x)
        num /= 1024.0


"""
change color of the pyqtgraph tabs (purple by default)
"""
# class gDock(Dock):

# class gDockLabel(DockLabel):


#---------------------------------------------------------------------------------------------------------------
#---------------------------------------------------------------------------------------------------------------


class CustomVideoListWidget(QListWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        # Enable drag and drop
        self.setDragEnabled(True)
        self.setAcceptDrops(True)
        self.setDropIndicatorShown(True)
        self.setDragDropMode(QListWidget.InternalMove)
        self.setDefaultDropAction(Qt.MoveAction)
        self.valid_extensions = ('.mp4', '.avi', '.mkv', '.mov', '.flv', '.wmv', '.mpeg')

    # Drag Enter Event to accept file drag
    def dragEnterEvent(self, event: QDragEnterEvent):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
        else:
            event.ignore()

    # Drop Event to handle file drop
    def dropEvent(self, event: QDropEvent):
        paths = [url.toLocalFile() for url in event.mimeData().urls()]
        new_items = []

        paths.sort(key=lambda x: (os.path.dirname(x), os.path.basename(x)))
        for path in paths:
            if os.path.isdir(path):
                # If it's a folder, list all files inside the folder
                for root, dirs, files in os.walk(path):
                    for file_name in files:
                        # Check if the file has a video extension
                        if file_name.lower().endswith(self.valid_extensions):
                            file_path = os.path.join(root, file_name)
                            item = QListWidgetItem(os.path.basename(file_name))  # Display only filename
                            item.setData(Qt.UserRole, file_path)  # Store full path
                            item.setToolTip(file_path)
                            new_items.append(item)

            else:
                # If it's a single file, add to the list
                if path.lower().endswith(self.valid_extensions):
                    item = QListWidgetItem(os.path.basename(path))  # Display only filename
                    item.setData(Qt.UserRole, path)  # Store full path
                    item.setToolTip(path)
                    new_items.append(item)

        for item in new_items:
            self.addItem(item)

    def contextMenuEvent(self, event):
        menu = QMenu(self)

        delete_action = QAction('Delete Selected', self)
        clear_action = QAction('Clear All', self)

        delete_action.triggered.connect(self.delete_selected)
        clear_action.triggered.connect(self.clear_all)

        menu.addAction(delete_action)
        menu.addAction(clear_action)

        menu.exec_(event.globalPos())

    def delete_selected(self):
        for item in self.selectedItems():
            self.takeItem(self.row(item))

    def clear_all(self):
        self.clear()

class CustomCSVListWidget(QListWidget):
    json_Signal=pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        # Enable drag and drop
        self.setDragEnabled(True)
        self.setAcceptDrops(True)
        self.setDropIndicatorShown(True)
        self.setDragDropMode(QListWidget.InternalMove)
        self.setDefaultDropAction(Qt.MoveAction)
        self.valid_extensions=('.csv')
        self.json_message=False

    # Drag Enter Event to accept file drag
    def dragEnterEvent(self, event: QDragEnterEvent):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
        else:
            event.ignore()

    # Drop Event to handle file drop
    def dropEvent(self, event: QDropEvent):
        paths = [url.toLocalFile() for url in event.mimeData().urls()]

        paths.sort(key=lambda x: (os.path.dirname(x), os.path.basename(x)))

        for path in paths:
            if os.path.isdir(path):
                # If it's a folder, list all files inside the folder
                for root, dirs, files in os.walk(path):
                    for file_name in files:
                        # Check if the file has a video extension
                        if file_name.lower().endswith(self.valid_extensions):
                            file_path=os.path.join(root, file_name)
                            item = QListWidgetItem(os.path.basename(file_name))  # Display only filename
                            item.setData(Qt.UserRole, file_path)  # Store full path
                            item.setToolTip(file_path)
                            self.addItem(item)

                        elif (file_name.lower().endswith('template.json') and self.json_message==False
                              and (ui.result_file_type_comboBox.currentText()=="Track freezing file"
                              or ui.result_file_type_comboBox.currentText()=="Video freezing file")):
                            message="A template file was found, \n Do you want to load it ?"
                            buttonReply = QMessageBox.warning(self,'json file', message,
                                                              QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
                            if buttonReply == QMessageBox.Yes:
                                self.json_Signal.emit(path)
            else:
                # If it's a single file, add to the list
                if path.lower().endswith(self.valid_extensions):
                    item = QListWidgetItem(os.path.basename(path))  # Display only filename
                    item.setData(Qt.UserRole, path)  # Store full path
                    item.setToolTip(path)
                    self.addItem(item)

    def contextMenuEvent(self, event):
        # Create a context menu
        menu = QMenu(self)

        # Add actions to the context menu
        delete_action = QAction('Delete Selected', self)
        clear_action = QAction('Clear All', self)

        # Connect actions to their respective slots
        delete_action.triggered.connect(self.delete_selected)
        clear_action.triggered.connect(self.clear_all)

        # Add actions to the context menu
        menu.addAction(delete_action)
        menu.addAction(clear_action)

        # Show the context menu at the cursor position
        menu.exec_(event.globalPos())

    def delete_selected(self):
        # Delete selected item(s)
        for item in self.selectedItems():
            self.takeItem(self.row(item))

    def clear_all(self):
        # Clear the entire list
        self.clear()


class PyqtgWindow(QMainWindow):
    def __init__(self, icon_path, parent=None):
        QMainWindow.__init__(self, parent=None)

        self.raw_freezing_color=(20,110,100)
        self.nodes_freezing_color=(0,200,255)
        self.pix_freezing_color=(0,200,255)
        self.activity_color=(150,40,140)
        self.warning_color=(255,170,0)

        self.roi_pos=None
        self.roi_size=None
        self.framerate=None
        self.freezing_min_duration=None
        self.confidence=0.5

        self.resultsData=ResultsData()

        self.setAcceptDrops(True)

        icon_path=os.path.join("Imagys_blue",'freezed_mouse-4-112.jpg')
        icon_path = resource_path(icon_path)
        self.setWindowIcon(QIcon(icon_path))
        lock_icon_path=os.path.join("Imagys_blue",'lock_40.png' )
        lock_icon_path= resource_path(lock_icon_path)

        self.area = DockArea()
        self.setCentralWidget(self.area)
        self.resize(1500,900)
        self.setWindowTitle('Freezing Point - beta')

        self.d1 = Dock("Image", size=(600,400))
        self.d2 = Dock("Settings", size=(500,200))#(1, 1))     ## give this dock the minimum possible size
        self.d5 = Dock("Data plot", size=(500,300))
        self.d12 = Dock("Scale", size=(500,200))
        self.d14 = Dock("Refine freezing threshold", size=(420,200))
        self.d15 = Dock("Explore data", size=(80,200))
        self.d18 = Dock("Add manual scoring", size=(300,600))
        self.d19 = Dock("files list", size=(300,600))

        self.area.addDock(self.d1, 'left')
        self.area.addDock(self.d5, 'bottom', self.d1)## place d2 at bottom edge of d3
        self.area.addDock(self.d2, 'bottom', self.d5)
        self.area.addDock(self.d12, 'above', self.d2)
        self.area.addDock(self.d14, 'above', self.d12)
        self.area.addDock(self.d15, 'left', self.d14)
        self.area.addDock(self.d18, 'right', self.d1)
        self.area.addDock(self.d19, 'above', self.d18)

        """
        area.moveDock(d4, 'top', d2)     ## move d4 to top edge of d2
        area.moveDock(d6, 'above', d4)   ## move d6 to stack on top of d4
        area.moveDock(d5, 'top', d2)     ## move d5 to top edge of d2
        """

        # """

        #-----------------------------------------------------------------------------------------------------------------------

        #general settings or infos
        self.w2 = pg.LayoutWidget()
        self.label = QLabel(""" -- DockArea use --
        This window has 7 Dock widgets in it. Each dock can be dragged
        by its title bar to occupy a different space within the window.
        Additionally, the borders between docks may be dragged to resize. Docks that are dragged on top
        of one another are stacked in a tabbed layout. Double-click a dock title
        bar to place it in its own window.
        """)
        saveBtn = QPushButton('Save dock state')
        restoreBtn = QPushButton('Restore dock state')
        self.w2.addWidget(self.label, row=0, col=0)
        self.w2.addWidget(saveBtn, row=1, col=0)
        self.w2.addWidget(restoreBtn, row=2, col=0)
        self.d2.addWidget(self.w2)
        state = None
        def save(self):
            global state
            state = self.area.saveState()
            filename,_ = QFileDialog.getSaveFileName(self,"Save file", "", ".wkp")
            filename=filename+".wkp"
            with open(filename, 'wb') as f:
                pickle.dump(state, f)
            restoreBtn.setEnabled(True)
        def load(self):
            global state
            filename=open_file("Workspace state file", "(*.wkp)")
            if os.path.exists(filename):
                with open(filename, 'rb') as f:
                    state = pickle.load(f)

            self.area.restoreState(state)
        saveBtn.clicked.connect(save)
        restoreBtn.clicked.connect(load)

        self.poseMarkerSize_label = QLabel("marker size")
        self.poseMarkerSize_label.setMinimumWidth(140)
        self.poseMarkerSize_label.setMaximumWidth(140)
        self.poseMarkerSize_spinbox= QSpinBox(value=10, singleStep=1, minimum=4,maximum=20)
        self.poseMarkerSize_spinbox.setMinimumWidth(40)
        self.poseMarkerSize_spinbox.setMaximumWidth(40)
        self.poseMarkerSize_spinbox.setMaximumHeight(20)
        self.poseMarkerSize_spinbox.valueChanged.connect(frame_processing)
        splitter_poseMarkerSize= QSplitter()
        splitter_poseMarkerSize.setOrientation(Qt.Horizontal)
        splitter_poseMarkerSize.addWidget(self.poseMarkerSize_label)
        splitter_poseMarkerSize.addWidget(self.poseMarkerSize_spinbox)

        self.nodeTrackDisplay_checkBox = QCheckBox("show track")
        self.nodeTrackDisplay_checkBox.clicked.connect(display_node_track)

        self.nodeMapDisplay_checkBox = QCheckBox("show freezing map")
        self.nodeMapDisplay_checkBox.clicked.connect(plot_freezing_heatmap)

        self.line1 = QFrame()
        self.line1.width=20
        self.line1.midLineWidth=10
        self.line1.minimumWidth=10
        self.line1.setMaximumWidth(20)
        self.line1.setFrameShape(QFrame.VLine)
        self.d2.addWidget(self.line1, row=0,col=1,rowspan=5)
        splitter_break= QSplitter()
        self.d2.addWidget(splitter_break,row=0,col=2)
        splitter_poseMarkerSize.addWidget(self.nodeTrackDisplay_checkBox)
        splitter_poseMarkerSize.addWidget(self.nodeMapDisplay_checkBox)

        self.d2.addWidget(splitter_poseMarkerSize,row=0,col=3)

        #---------------------------------------------------------------------------------------------Tracker position plot

        self.w5 = pg.GraphicsLayoutWidget()
        self.w5.setWindowTitle('Tracker position')
        self.plot5=self.w5.addPlot()

        self.plot5.plot([0,0,0,0,0,0,0,0,0,0,0,0,0,0,0],clear=True)
        #ligne verticale "curseur" permettant à l'utilisateur de sélectionner les frames à modifier
        self.lineFrame5V = pg.InfiniteLine(angle=90, movable=True)
        self.lineFrame5V.sigPositionChangeFinished.connect(display_Frame_From_Plot5)
        #ligne horizontale "seuil" permettant à l'utilisateur de définir un seuil pour les valeurs aberrantes (détection des pics)
        #TODO : utiliser ce seuil pour définir les amplitudes minimales définissant un swing/stance
        self.lineFrame5H = pg.InfiniteLine(angle=0, movable=True)

        self.lineFrame5V.setZValue(10)
        self.plot5.addItem(self.lineFrame5V, ignoreBounds=True)
        self.lineFrame5H.setZValue(10)
        self.plot5.addItem(self.lineFrame5H, ignoreBounds=True)

        self.regionlr = pg.LinearRegionItem([0, 10], bounds=[0,1], movable=True)
        self.regionlr.sigRegionChangeFinished.connect(update_detail_Plot)
        self.plot5.addItem(self.regionlr)
        # define new threshold regions
        self.seqRgn=[]
        self.seqRgn_new=[]
        self.warning_lines=[]

        self.proxy5 = pg.SignalProxy(self.w5.scene().sigMouseClicked, rateLimit=60, slot=mouseClicked_plot5)
        self.viewBox5=self.plot5.vb
        self.d5.addWidget(self.w5)

        #---------------------------------------------------------------------------dock9 - VIDEO PLAYER

        #----------------------------------------------------------------------------------
        self.w18 = pg.LayoutWidget()
        self.manual_scoring_panel = process_manual_scoring.ManualScoringPanel()
        self.manual_scoring_panel.dataframe_updated.connect(self.on_dataframe_updated)
        self.w18.addWidget(self.manual_scoring_panel,row=0,col=0)
        self.d18.addWidget(self.w18)
        #-----------------------------------------------------------------------------dock19 - LISTVIEW video
        self.w19 = pg.LayoutWidget()

        self.load_video_inList_btn= QPushButton('Load videos')
        self.load_video_inList_btn.clicked.connect(self.load_video_inList)
        self.load_result_inList_btn= QPushButton('Load result list')
        self.load_result_inList_btn.clicked.connect(self.load_resultFile_inList)
        self.videos_listWidget=CustomVideoListWidget()
        self.videos_listWidget.setAcceptDrops(True)
        self.videos_listWidget.itemClicked.connect(display_video)

        self.resultFiles_listWidget=CustomCSVListWidget()
        self.resultFiles_listWidget.setAcceptDrops(True)
        self.resultFiles_listWidget.itemClicked.connect(self.load_data_from_resultList)
        self.resultFiles_listWidget.json_Signal.connect(self.load_json)

        self.result_file_type_comboBox = QComboBox()
        self.result_file_type_comboBox.addItem("Result file type...")
        self.result_file_type_comboBox.addItem("DLC file (.csv)")
        self.result_file_type_comboBox.addItem("Sleap file (.csv)")
        self.result_file_type_comboBox.addItem("Video freezing file")
        self.result_file_type_comboBox.addItem("Track freezing file")
        self.result_file_type_comboBox.activated.connect(self.refresh_load_result_combo)

        self.add_manual_scoring_btn = QPushButton("add manual scoring")
        self.add_manual_scoring_btn.clicked.connect(self.add_manual_scoring_to_result)
        self.add_manual_scoring_btn.setToolTip("""Open a txt file containing manual scoring \n
                                               for the selected file""")

        self.back_to_freezing_processing_btn = QPushButton('back to freezing processing')
        self.back_to_freezing_processing_btn.clicked.connect(self.back_to_freezing_processing)

        self.w19.addWidget(self.load_video_inList_btn,row=0,col=0)
        self.w19.addWidget(self.videos_listWidget,row=1,col=0)
        self.w19.addWidget(self.load_result_inList_btn,row=0,col=1)
        self.w19.addWidget(self.resultFiles_listWidget,row=1,col=1)
        self.w19.addWidget(self.result_file_type_comboBox,row=2,col=1)
        self.w19.addWidget(self.add_manual_scoring_btn,row=3,col=1)
        self.w19.addWidget(self.back_to_freezing_processing_btn,row=2,col=0)

        self.d19.addWidget(self.w19)
        #----------------------------------------------------------------------------------

    #---------------------------------------------------------------------------dock12 "Scale"
        self.w12 = pg.LayoutWidget()

        self.scale_btn = QPushButton('Scale')
        self.scale_btn.setCheckable(True)
        self.scale_btn.setChecked(False)
        self.scale_btn.clicked.connect(init_scale)

        splitterScale = QSplitter()
        splitterScale.setOrientation(Qt.Vertical)
        splitterScale.addWidget(self.scale_btn)
        self.labelScaleSize=QLabel("size in pixels : ")
        self.scaleSize_label = QLabel("size in pixel")
        self.scaleSize_label.setAlignment(Qt.AlignCenter)
        self.labelKnownDistance=QLabel("known distance : ")
        self.labelScaleUnit=QLabel("scale unit : ")
        self.scaleUnit_comboBox = QComboBox()
        self.scaleUnit_comboBox.addItem("pixel")
        self.scaleUnit_comboBox.addItem("cm")
        self.knownDistance_text = QLineEdit()
        self.btn_applyScale = QPushButton('Apply scale')
        self.btn_applyScale.clicked.connect(setScale)
        self.pixelSize_label= QLabel("pixel size : ")
        self.pixelSizeValue_label= QLabel("pixel size value ")
        labelEmpty= QLabel("                        ")
        splitter= QSplitter()
        splitter.setOrientation(Qt.Vertical)
        splitter.addWidget(labelEmpty)
        labelEmpty2= QLabel("                       ")
        splitter2= QSplitter()
        splitter2.setOrientation(Qt.Vertical)
        splitter2.addWidget(labelEmpty2)

        self.w12.addWidget(splitterScale,rowspan=3,col=0)
        self.w12.addWidget(splitter2,row=0,rowspan=3,col=1)
        self.w12.addWidget(self.labelScaleSize,row=0,col=2)
        self.w12.addWidget(self.scaleSize_label,row=0,col=3)
        self.w12.addWidget(self.labelKnownDistance,row=1,col=2)
        self.w12.addWidget(self.knownDistance_text,row=1,col=3)
        self.w12.addWidget(self.labelScaleUnit,row=2,col=2)
        self.w12.addWidget(self.scaleUnit_comboBox,row=2,col=3)
        self.w12.addWidget(splitter,row=0,rowspan=3,col=4)
        self.w12.addWidget(self.btn_applyScale,row=0,col=5,colspan=2)
        self.w12.addWidget(self.pixelSize_label,row=1,col=5)
        self.w12.addWidget(self.pixelSizeValue_label,row=1,col=6)

        self.d12.addWidget(self.w12)
        #-------------------------------------------------------------------------------------

        #--------------------------------------------------------------------------dock10 - "Adjust min freezing duration"

        def convert_duration():
            self.min_freezing_duration_value_label.setText(str(self.min_freezing_duration_slider.value()/10))

        def toggle_duration_lock():
            if self.min_freezing_duration_lock_btn.isChecked():
                self.min_freezing_duration_slider.setEnabled(False)
            else:
                self.min_freezing_duration_slider.setEnabled(True)

        self.min_freezing_duration_label = QLabel("min freezing duration (sec.)")
        self.min_freezing_duration_slider = QSlider(Qt.Horizontal)
        self.min_freezing_duration_slider.setMinimum(2) #200ms
        self.min_freezing_duration_slider.setMaximum(50) #5s
        self.min_freezing_duration_slider.setSingleStep(1)
        self.min_freezing_duration_slider.valueChanged.connect(convert_duration)
        self.min_freezing_duration_slider.setEnabled(False)
        self.min_freezing_duration_value_label = QLabel("0.5")
        self.min_freezing_duration_slider.setValue(5)
        self.min_freezing_duration_preview_btn = QPushButton("Preview")
        self.min_freezing_duration_preview_btn.setMaximumHeight(30)
        self.min_freezing_duration_preview_btn.clicked.connect(self.preview_user_freezing_threshold)
        self.min_freezing_duration_apply_btn = QPushButton("Apply")
        self.min_freezing_duration_apply_btn.clicked.connect(self.create_new_freezing_summary)
        self.min_freezing_duration_lock_btn = QPushButton()
        self.min_freezing_duration_lock_btn.setCheckable(True)
        self.min_freezing_duration_lock_btn.setChecked(True)
        self.min_freezing_duration_lock_btn.setIcon(QIcon(lock_icon_path))
        self.min_freezing_duration_lock_btn.clicked.connect(toggle_duration_lock)
        layout_min_freezing_duration=QHBoxLayout()
        layout_min_freezing_duration.addWidget(self.min_freezing_duration_label)
        layout_min_freezing_duration.addWidget(self.min_freezing_duration_slider)
        layout_min_freezing_duration.addWidget(self.min_freezing_duration_value_label)
        layout_min_freezing_duration.addWidget(self.min_freezing_duration_preview_btn)
        layout_min_freezing_duration.addWidget(self.min_freezing_duration_lock_btn)
        layout_min_freezing_duration.setAlignment(Qt.AlignCenter)
        container_min_freezing_duration=QWidget()
        container_min_freezing_duration.setLayout(layout_min_freezing_duration)

        #-----------------------------------------------------------------------------------------------------------------

        #--------------------------------------------------------------------------dock14 - refine threshold
        self.w14 = pg.LayoutWidget()

        def get_Current_Frame(limit):
            #get region limits
            rgnStart, rgnEnd = self.regionlr.getRegion()
            first=int(self.setFirstFrameForCorrection_label.text())
            last=int(self.setLastFrameForCorrection_label.text())
            if limit=='first':
                first=int(videoPlayer_Widget.timeLine_slider.value())
                self.regionlr.setRegion([first,last])
                self.setFirstFrameForCorrection_label.setText(str(first))

            else :
                last=int(videoPlayer_Widget.timeLine_slider.value())
                self.regionlr.setRegion([first,last])
                self.setLastFrameForCorrection_label.setText(str(last))

        button_size=40
        self.setFirstFrameForCorrection_btn=QPushButton('set first')
        self.setFirstFrameForCorrection_btn.setMinimumHeight(button_size)
        self.setFirstFrameForCorrection_btn.setMaximumHeight(button_size)
        self.setFirstFrameForCorrection_label = QLabel('0')
        self.setLastFrameForCorrection_btn=QPushButton('set last')
        self.setLastFrameForCorrection_btn.setMinimumHeight(button_size)
        self.setLastFrameForCorrection_btn.setMaximumHeight(button_size)
        self.setLastFrameForCorrection_label = QLabel('0')
        self.setFirstFrameForCorrection_btn.clicked.connect(lambda:get_Current_Frame('first'))
        self.setLastFrameForCorrection_btn.clicked.connect(lambda:get_Current_Frame('last'))
        self.recalculate_freezing_threshold_btn=QPushButton('threshold')
        self.recalculate_freezing_threshold_btn.setToolTip('calculate threshold from the selected sequence')
        self.recalculate_freezing_threshold_btn.setMinimumHeight(button_size)
        self.recalculate_freezing_threshold_btn.setMaximumHeight(button_size)
        self.recalculate_freezing_threshold_btn.clicked.connect(self.calculate_user_freezing_threshold)
        self.new_freezing_threshold_label = QLabel('00')
        self.preview_new_threshold_btn=QPushButton('preview')
        self.preview_new_threshold_btn.setMinimumHeight(button_size)
        self.preview_new_threshold_btn.setMaximumHeight(button_size)
        self.preview_new_threshold_btn.clicked.connect(self.preview_user_freezing_threshold)
        self.add_new_threshold_btn=QPushButton('add')
        self.add_new_threshold_btn.setMinimumHeight(button_size)
        self.add_new_threshold_btn.setMaximumHeight(button_size)
        self.add_new_threshold_btn.clicked.connect(self.add_user_freezing_threshold)
        layout_user_threshold=QHBoxLayout()
        layout_user_threshold.addWidget(self.setFirstFrameForCorrection_btn)
        layout_user_threshold.addWidget(self.setFirstFrameForCorrection_label)
        layout_user_threshold.addWidget(self.setLastFrameForCorrection_btn)
        layout_user_threshold.addWidget(self.setLastFrameForCorrection_label)
        layout_user_threshold.addWidget(self.recalculate_freezing_threshold_btn)
        layout_user_threshold.addWidget(self.new_freezing_threshold_label)
        layout_user_threshold.addWidget(self.preview_new_threshold_btn)
        layout_user_threshold.addWidget(self.add_new_threshold_btn)

        container_user_threshold=QWidget()
        container_user_threshold.setLayout(layout_user_threshold)
        self.apply_new_threshold_btn=QPushButton('apply')
        self.apply_new_threshold_btn.setToolTip("Apply new threshold to all files")
        self.apply_new_threshold_btn.setMinimumHeight(button_size)
        self.apply_new_threshold_btn.setMaximumHeight(button_size)
        self.apply_new_threshold_btn.clicked.connect(self.apply_user_freezing_threshold)

        container_user_refine=QWidget()
        container_user_refine.setMaximumWidth(550)
        layout_user_refine=QVBoxLayout()
        layout_user_refine.addWidget(container_user_threshold)
        layout_user_refine.addWidget(container_min_freezing_duration)
        layout_user_refine.addWidget(self.apply_new_threshold_btn)
        container_user_refine.setLayout(layout_user_refine)

        # plot detail framediff
        self.frameDiff_view_plot = pg.PlotWidget(title="Activity")

        def show_context_menu(position):
            # Create a context menu
            context_menu = QMenu(self)
            preview_action = context_menu.addAction("Preview")
            context_menu.addAction("")
            delete_action = context_menu.addAction("Delete Row")

            # Execute the context menu at the cursor position
            action = context_menu.exec_(self.userThresh_tableWidget.viewport().mapToGlobal(position))

            # If "Delete Row" is selected, delete the currently selected row
            if action == preview_action:
                selected_row = self.userThresh_tableWidget.currentRow() # Index of Row
                _dbg(selected_row)
                item = self.userThresh_tableWidget.item(selected_row, 0)  # Get the item from the first column
                if item is not None:
                    try:
                        value = float(item.text())  # Convert the text to a float
                        self.preview_table_freezing_threshold(value)
                    except ValueError:
                        pass  # Ignore non-numeric values

            elif action == delete_action:
                self.delete_selected_row()

        # Create QTableWidget
        self.userThresh_tableWidget = QTableWidget()
        self.userThresh_tableWidget.setColumnCount(3)  # Set number of columns
        self.userThresh_tableWidget.setHorizontalHeaderLabels(["threshold", "std", "warning"])
        # Enable custom context menu
        self.userThresh_tableWidget.setContextMenuPolicy(Qt.CustomContextMenu)
        self.userThresh_tableWidget.customContextMenuRequested.connect(show_context_menu)
        self.userThresh_tableWidget.itemClicked.connect(self.select_threshold_on_table)
        self.userThresh_tableWidget.insertRow(-1)
        self.userThresh_tableWidget.setMaximumWidth(350)

        splitter_plot_table= QSplitter()
        splitter_plot_table.setOrientation(Qt.Horizontal)
        splitter_plot_table.addWidget(self.frameDiff_view_plot)
        splitter_plot_table.addWidget(container_user_refine)
        splitter_plot_table.addWidget(self.userThresh_tableWidget)

        self.w14.addWidget(splitter_plot_table)

        self.d14.addWidget(self.w14)
        #-------------------------------------------------------------------------------------

        #--------------------------------------------------------------------------dock15 - explore data
        self.w15 = pg.LayoutWidget()

        self.treeView_dataMarker = QTreeView()
        self.treeView_dataMarker.setHeaderHidden(True)
        self.treeView_dataMarker.setContextMenuPolicy(Qt.CustomContextMenu)

        def onCustomContextMenuRequested(point):
            """
            affichage d'un menu contextuel pour modifier la couleur du marqueur
            et du tracé
            """
            _dbg("context menu click : ",point)

            my_menu = QMenu(self)
            act_change_color = QAction('Change color', self)
            my_menu.addAction(act_change_color)
            action = my_menu.exec_(self.treeView_dataMarker.mapToGlobal(point))
            if action == act_change_color:
                for ix in self.treeView_dataMarker.selectedIndexes():
                    color = QColorDialog.getColor()
                    if color.isValid():
                        _dbg(color.name())
                        self.treeView_dataMarker.model().setData(ix,QColor(color),Qt.DecorationRole)
                self.treeView_dataMarker.clearSelection()
            # elif action == act_delete_all:

        self.treeView_dataMarker.customContextMenuRequested.connect(onCustomContextMenuRequested)

        self.w15.addWidget(self.treeView_dataMarker, row=0,rowspan=5, col=0)
        self.d15.addWidget(self.w15)

        #--------------------------------------------------------------------------------


    #-----------------------------------------------------------------------------------------DATAFRAME

    def load_data_from_resultList(self,item_in_list):
        freezing_type=self.test_freezing_type()
        if freezing_type==None :
            return
        # test if a template file is loaded:
        if (splash_screen.pixel_template_isLoaded==False
            and splash_screen.nodes_template_isLoaded==False
            and self.resultFiles_listWidget.json_message==False) :
            folder_path=os.path.dirname(item_in_list.data(Qt.UserRole))
            # looking in parent folder if a json exist
            for file_name in os.listdir(folder_path):
                if os.path.isfile(os.path.join(folder_path, file_name)):
                    if file_name.lower().endswith('template.json'):
                        message="A template file was found, \n Do you want to load it ?"
                        buttonReply = QMessageBox.warning(self,'json file', message,
                                                          QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
                        if buttonReply == QMessageBox.Yes:
                            json_path=os.path.join(folder_path,file_name)
                            self.load_json(json_path)
                        else :
                            message="No template file loaded, \n Some calculations may not be relevant or create error !"
                            QMessageBox.warning(self,'json file', message,QMessageBox.Ok)
                            self.resultFiles_listWidget.json_message=True
                            break
                    if self.resultFiles_listWidget.json_message==True :
                        break

        self.resultsData.csvFilePath=item_in_list.data(Qt.UserRole)
        self.resultsData.dataFrame=self.load_data(self.resultsData.csvFilePath)
        self.manual_scoring_panel.set_app_dataframe(self.resultsData.dataFrame)

        #récupérer les noms des différents points enregistrés lors du pointage des vidéos
        if self.resultsData.dataFrame.empty == False:
            self.create_listView_with_dataFrame_headers(self.resultsData.dataFrame)

    def refresh_load_result_combo(self):
        self.result_file_type_comboBox.setCurrentText(self.result_file_type_comboBox.currentText())

    def load_data(self,dataFile):
        """ open data file generate by deepLabCut or sleap (csv format) with pandas
        #TODO : open H5
        """
        with open(dataFile) as csvfile :
            if self.result_file_type_comboBox.currentText()=="DLC file (.csv)" :
                #skip first row "scorer", multi-header = rows 1 and 2 : "bodyparts" and "coords"
                originalDataFrame = pd.read_csv(csvfile, header = [1,2])#,decimal=",")

                #remove likelihood columns
                resultsDataFrame=format_dlc_data(originalDataFrame)

            elif self.result_file_type_comboBox.currentText()=="Sleap file (.csv)" :
                originalDataFrame = pd.read_csv(csvfile,index_col=0)
                resultsDataFrame=format_sleap_data(originalDataFrame)

            elif self.result_file_type_comboBox.currentText()=="Video freezing file" :
                # define first column as index
                originalDataFrame = pd.read_csv(csvfile,index_col=0)
                resultsDataFrame = format_pixel_analysis_file(originalDataFrame)

            elif self.result_file_type_comboBox.currentText()=="Track freezing file" :
                # define first column as index
                originalDataFrame = pd.read_csv(csvfile,index_col=0)
                resultsDataFrame=format_track_analysis_data(originalDataFrame)

            else :
                """
                select a type of result file
                """
                message="You must choose a type of result file"
                QMessageBox.warning(self,"warning",message,QMessageBox.Ok)
                data=[]
                resultsDataFrame = pd.DataFrame(data)

            _dbg("--------------------------------- resultsData.dataFrame")
            _dbg("---------------------------------")

            return resultsDataFrame

    def create_listView_with_dataFrame_headers(self,dataFrame):
       """
        get nodes names and put them in listview
        check_box allow the user to select and display corresponding datas plot

        "DLC file (.csv)"
        "Sleap file (.csv)"
        "Video freezing file" and "Track freezing file":
            remove useless columns : frame_idx, platau_label, sequence, std, length
                                    and headers containing (H) in name
       """
       model = QStandardItemModel()
       model.setHorizontalHeaderLabels(['Data Headers'])

       if self.result_file_type_comboBox.currentText()=="Video freezing file":
           #filter headers containing (H) to Hide
           cols_to_drop = dataFrame.columns[dataFrame.columns.str.contains('(H)', regex=False)]
           # Drop the columns containing the string "(H)"
           dataFrame.drop(cols_to_drop, axis=1, inplace=True)
           for columnHeader in dataFrame :
                if columnHeader=="pix_freezing":
                    item = QStandardItem(columnHeader[0:])
                    color = self.pix_freezing_color + (255,)
                    item.setCheckState(2)
                elif columnHeader=="raw_freezing":
                    item = QStandardItem(columnHeader[0:])
                    color = self.raw_freezing_color + (255,)
                elif columnHeader=="activity":
                    item = QStandardItem(columnHeader[0:])
                    color = self.activity_color + (255,)
                    item.setCheckState(2)
                elif columnHeader=="warning":
                    item = QStandardItem(columnHeader[0:])
                    color = self.warning_color + (150,)
                elif (columnHeader=="frame_idx"
                     or columnHeader=="plateau_label"
                     or columnHeader=="sequence"
                     or columnHeader=="std"
                     or columnHeader=="length"):
                         item=None
                else :
                    item = QStandardItem(columnHeader[0:])
                    color=tuple(np.random.randint(256, size=3))
                    color=color+(255,)

                if item!= None :
                    item.setCheckable(True)
                    item.setSelectable(True)
                    colorFormat=QColor.fromRgb(color[0],color[1],color[2],color[3])
                    item.setData(QColor(colorFormat),Qt.DecorationRole)
                    model.appendRow(item)

       elif self.result_file_type_comboBox.currentText()=="Track freezing file":
           header_groups={'position':[],
                          'velocity':[],
                          'displacement':[],
                          'acceleration':[],
                          'nodes relation':[],
                          'body ratio':[]}
           group_items = {}
           for group_name in header_groups.keys():
                group_item = QStandardItem(group_name)
                if group_name=='position':
                    group_item.setCheckable(True)  # Optional: make groups checkable
                model.appendRow(group_item)
                group_items[group_name] = group_item

           #filter headers containing (H) to Hide
           cols_to_drop = dataFrame.columns[dataFrame.columns.str.contains('(H)', regex=False)]
           # Drop the columns containing the string "(H)"
           dataFrame.drop(cols_to_drop, axis=1, inplace=True)
           for columnHeader in dataFrame :
                if columnHeader=="nodes_freezing":
                    item = QStandardItem(columnHeader[0:])
                    color = self.nodes_freezing_color + (255,)
                    item.setCheckState(2)
                elif columnHeader=="raw_freezing":
                    item = QStandardItem(columnHeader[0:])
                    color = self.raw_freezing_color + (255,)
                elif columnHeader=="activity":
                    item = QStandardItem(columnHeader[0:])
                    color = self.activity_color + (255,)
                    item.setCheckState(2)
                elif columnHeader=="warning":
                    item = QStandardItem(columnHeader[0:])
                    color = self.warning_color + (150,)
                elif columnHeader=="Start frame" or columnHeader=="Stop frame" :
                    item = QStandardItem(columnHeader[0:])
                    color = (190,255,0,255)
                    item.setCheckState(2)
                    _dbg("columheader")

                elif ".y" in columnHeader :
                    item = None #don't take in account "node.y" just take node and put x and y curves on the same plot
                elif ".x" in columnHeader :
                    coord_pos_text=columnHeader[0:]+"y"
                    item = QStandardItem(coord_pos_text)
                    color=tuple(np.random.randint(256, size=3))
                    color=color+(255,)
                    item.setCheckable(True)
                    item.setSelectable(True)
                    colorFormat=QColor.fromRgb(color[0],color[1],color[2],color[3])
                    item.setData(QColor(colorFormat),Qt.DecorationRole)
                    header_groups['position'].append(coord_pos_text)
                    group_items['position'].appendRow(item)
                    item=None

                elif "_disp" in columnHeader :
                    item = QStandardItem(columnHeader[0:])
                    color=tuple(np.random.randint(256, size=3))
                    color=color+(255,)
                    item.setCheckable(True)
                    item.setSelectable(True)
                    colorFormat=QColor.fromRgb(color[0],color[1],color[2],color[3])
                    item.setData(QColor(colorFormat),Qt.DecorationRole)
                    header_groups['displacement'].append(columnHeader[0:])
                    group_items['displacement'].appendRow(item)
                    item=None

                elif "_velocity" in columnHeader :
                    item = QStandardItem(columnHeader[0:])
                    color=tuple(np.random.randint(256, size=3))
                    color=color+(255,)
                    item.setCheckable(True)
                    item.setSelectable(True)
                    colorFormat=QColor.fromRgb(color[0],color[1],color[2],color[3])
                    item.setData(QColor(colorFormat),Qt.DecorationRole)
                    header_groups['velocity'].append(columnHeader[0:])
                    group_items['velocity'].appendRow(item)
                    item=None

                elif "_acc" in columnHeader :
                    item = QStandardItem(columnHeader[0:])
                    color=tuple(np.random.randint(256, size=3))
                    color=color+(255,)
                    item.setCheckable(True)
                    item.setSelectable(True)
                    colorFormat=QColor.fromRgb(color[0],color[1],color[2],color[3])
                    item.setData(QColor(colorFormat),Qt.DecorationRole)
                    header_groups['acceleration'].append(columnHeader[0:])
                    group_items['acceleration'].appendRow(item)
                    item=None

                elif ("_dist" in columnHeader or "_var" in columnHeader) :
                    item = QStandardItem(columnHeader[0:])
                    color=tuple(np.random.randint(256, size=3))
                    color=color+(255,)
                    item.setCheckable(True)
                    item.setSelectable(True)
                    colorFormat=QColor.fromRgb(color[0],color[1],color[2],color[3])
                    item.setData(QColor(colorFormat),Qt.DecorationRole)
                    header_groups['nodes relation'].append(columnHeader[0:])
                    group_items['nodes relation'].appendRow(item)
                    item=None

                elif "_ratio" in columnHeader :
                    item = QStandardItem(columnHeader[0:])
                    color=tuple(np.random.randint(256, size=3))
                    color=color+(255,)
                    item.setCheckable(True)
                    item.setSelectable(True)
                    colorFormat=QColor.fromRgb(color[0],color[1],color[2],color[3])
                    item.setData(QColor(colorFormat),Qt.DecorationRole)
                    header_groups['body ratio'].append(columnHeader[0:])
                    group_items['body ratio'].appendRow(item)
                    item=None

                elif (columnHeader=="frame_idx"
                     or columnHeader=="plateau_label"
                     or columnHeader=="sequence"
                     or columnHeader=="std"
                     or columnHeader=="length"):
                        item=None
                else :
                    item = QStandardItem(columnHeader[0:])
                    color=tuple(np.random.randint(256, size=3))
                    color=color+(255,)

                if item!= None :
                    item.setCheckable(True)
                    item.setSelectable(True)
                    colorFormat=QColor.fromRgb(color[0],color[1],color[2],color[3])
                    item.setData(QColor(colorFormat),Qt.DecorationRole)
                    model.appendRow(item)

       elif self.result_file_type_comboBox.currentText()=="DLC file (.csv)":
           #dlc file has MultiIndex : [('head','x'),('head','y'),('tail','x'),('tail','y')]

           # Drop the columns containing the string "scorer"
           dataFrame.drop('bodyparts', axis=1, inplace=True)
           dataFrame.drop('likelihood', axis=1, level=1, inplace=True)
           for columnHeader in dataFrame :
                if 'y' in columnHeader[1]:
                    item=None
                elif 'x' in columnHeader[1] :
                    item = QStandardItem(columnHeader[0]+"_xy")
                    color=tuple(np.random.randint(256, size=3))
                    color=color+(255,)

                if item!= None :
                    item.setCheckable(True)
                    item.setSelectable(True)
                    colorFormat=QColor.fromRgb(color[0],color[1],color[2],color[3])
                    item.setData(QColor(colorFormat),Qt.DecorationRole)
                    model.appendRow(item)

       elif self.result_file_type_comboBox.currentText()=="Sleap file (.csv)":
            for columnHeader in dataFrame :
                if ".y" in columnHeader :
                    item = None #don't take in account "node.y" just take node and put x and y curves on the same plot

                elif ".x" in columnHeader :
                    item = QStandardItem(columnHeader[0:]+"y")
                    color=tuple(np.random.randint(256, size=3))
                    color=color+(255,)

                elif columnHeader=="nodes_freezing":
                    item = QStandardItem(columnHeader[0:])
                    color = self.nodes_freezing_color + (255,)
                    item.setCheckState(2)

                else :
                    item = QStandardItem(columnHeader[0:])
                    color=tuple(np.random.randint(256, size=3))
                    color=color+(255,)

                if item!= None :

                    item.setCheckable(True)
                    item.setSelectable(True)
                    colorFormat=QColor.fromRgb(color[0],color[1],color[2],color[3])
                    item.setData(QColor(colorFormat),Qt.DecorationRole)
                    model.appendRow(item)

       self.treeView_dataMarker.setModel(model)
       self.treeView_dataMarker.model().dataChanged.connect(trackers_listView_changed)
       plot_selected_datas()

    def load_video_inList(self):
        dir_path = QFileDialog.getExistingDirectory(self, 'Select a folder:','', QFileDialog.ShowDirsOnly)
        valid_extensions=self.videos_listWidget.valid_extensions

        if os.path.isdir(dir_path):
            # If it's a folder, list all files inside the folder
            for root, dirs, files in os.walk(dir_path):
                for file_name in files:
                    # Check if the file has a video extension
                    if file_name.lower().endswith(valid_extensions):
                        file_path=os.path.join(root, file_name)
                        self.videos_listWidget.addItem(file_path)
        else:
            _dbg("it's a single file, not a folder, open it with load video")

    def load_resultFile_inList(self):
        dir_path = QFileDialog.getExistingDirectory(self, 'Select a folder:', '', QFileDialog.ShowDirsOnly)
        valid_extensions = self.resultFiles_listWidget.valid_extensions

        if not os.path.isdir(dir_path):
            _dbg("no folder selected")
            return
        for root, dirs, files in os.walk(dir_path):
            for file_name in files:
                if file_name.lower().endswith(valid_extensions):
                    self.resultFiles_listWidget.addItem(os.path.join(root, file_name))

    #-----------------------------------FREEZING SPECIFIC FUNCTIONS------------------------------------------

    def add_manual_scoring_to_result(self):
        #transfert current freezing dataframe to manual_scoring class
        # called by load_data_from_resultList
        self.manual_scoring_panel.set_framerate(self.framerate)
        #TODO: add a text_box for framerate in manual_scoring_panel--> user can adjust it
        #open manual scoring panel
        self.d18.raiseDock()

    def on_dataframe_updated(self, merged_dataframe):
        """Receives merged dataframe and refreshes display"""
        self.resultsData.dataFrame = merged_dataframe
        # Refresh your plots here
        self.create_listView_with_dataFrame_headers(self.resultsData.dataFrame)

   #---------------------------------------------------------------------------------------------------------
   #-----------------------------------FREEZING SPECIFIC FUNCTIONS------------------------------------------
   #---------------------------------------------------------------------------------------------------------

    def save_results(self,result_f,filePath):
        _dbg("saving...not implemented")

    def create_new_freezing_summary(self):
        """
        new summary by applying a new min freezing duration to the loaded result files
        TODO: append to the same summary csv
        """
        message = "The previous results file will be overwrited, \n Do you want to proceed ?"
        buttonReply = QMessageBox.warning(self, 'Saving new freezing results...', message,
                                          QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if buttonReply != QMessageBox.Yes:
            return
        freezing_type = self.test_freezing_type()
        if freezing_type not in ("pix_freezing", "nodes_freezing"):
            return

        freezing_min_duration = self.min_freezing_duration_slider.value() / 10
        framerate = splash_screen.video_fps
        min_length = int(freezing_min_duration * framerate)
        pixel_size = splash_screen.video_pixelSize
        current_threshold = float(self.new_freezing_threshold_label.text())
        noise_threshold = splash_screen.dark_noise_threshold_spinbox.value()  # TODO: get values from json
        roi_pos, roi_size = splash_screen.roi_pos, splash_screen.roi_size

        new_freezing_values_dict_list = []
        files_list = []

        for index in range(self.resultFiles_listWidget.count()):
            self.resultsData.csvFilePath = self.resultFiles_listWidget.item(index).data(Qt.UserRole)
            file_name = os.path.basename(self.resultsData.csvFilePath)
            df = self.load_data(self.resultsData.csvFilePath)
            self.resultsData.dataFrame = df.copy()

            # keep only sequences longer than min_length
            df_freezing = df.dropna(subset=['sequence'])
            valid_sequences = df_freezing[df_freezing['length'] >= min_length]['sequence'].unique()
            df_filtered = df_freezing[df_freezing['sequence'].isin(valid_sequences)]

            if freezing_type == "pix_freezing":
                sum_rawfreezing = df['raw_freezing'].sum()
                diff_raw_pix = sum_rawfreezing - df['pix_freezing'].sum()
                ratio_raw_pix = round(diff_raw_pix / sum_rawfreezing, 2)

                freezing_values_dict = splash_screen.pix_freezing_measurements(
                    self.resultsData.csvFilePath, df_filtered, "pix_freezing",
                    roi_pos, roi_size, noise_threshold, current_threshold,
                    framerate, ratio_raw_pix, freezing_min_duration)
            else:
                total_freezing_time = df_filtered['nodes_freezing'].sum() / framerate
                total_duration = df['frame_idx'].max() / framerate
                df_filtered, freezing_sequences_list, mean_freezing_length = splash_screen.find_freezing_sequences(df_filtered)
                mean_freezing_length = mean_freezing_length / framerate
                bin_freezing_list = splash_screen.calculate_freezing_per_bin(df_filtered, framerate, freezing_min_duration)
                bin_speed_list = splash_screen.calculate_speed_per_bin(df_filtered, splash_screen.nodes_dict['nose'], framerate)
                bodySize_wmean_freezing = splash_screen.tracks_analyzer.extract_bodysize_by_freezingsequences(df_filtered)
                bodySize_wmean_freezBin_list = splash_screen.tracks_analyzer.extract_bodysize_by_binned_freezingsequences(df_filtered, framerate)
                total_distance = splash_screen.tracks_analyzer.calculate_total_distance(df_freezing, "centroid", pixel_size)
                mean_centroid_speed = splash_screen.tracks_analyzer.calculate_mean_velocity(df_filtered, 'centroid')

                freezing_values_dict = splash_screen.create_nodeFreez_dict_perVideo(
                    file_name, current_threshold, framerate, pixel_size, splash_screen.nodes_dict,
                    freezing_min_duration, total_freezing_time, total_duration,
                    freezing_sequences_list, mean_freezing_length, bin_freezing_list,
                    total_distance, mean_centroid_speed, bin_speed_list,
                    bodySize_wmean_freezing, bodySize_wmean_freezBin_list)

            new_freezing_values_dict_list.append(freezing_values_dict)
            files_list.append(self.resultsData.csvFilePath)

        if freezing_type == "pix_freezing":
            parameters_dict = splash_screen.create_pix_parameters_dict(
                files_list, "pix_freezing", roi_pos, roi_size, noise_threshold,
                current_threshold, framerate, freezing_min_duration)
        else:
            parameters_dict = splash_screen.create_nodes_parameters_dict(
                files_list, "nodes_freezing", splash_screen.nodes_dict, pixel_size,
                current_threshold, framerate, freezing_min_duration)

        parent_folder = os.path.dirname(self.resultsData.csvFilePath)
        # TODO: from result_freezing file remove "_freezing" to have video_name
        json_parameters, json_freezing_values = splash_screen.save_results_asjson(
            parameters_dict, new_freezing_values_dict_list, parent_folder)

        splash_screen.template_file = json_parameters
        if freezing_type == "pix_freezing":
            splash_screen.init_pixel_analysis_param_from_template(splash_screen.template_file)
            splash_screen.pixel_template_isLoaded = True
        else:
            splash_screen.init_track_analysis_param_from_template(splash_screen.template_file)
            splash_screen.nodes_template_isLoaded = True
        splash_screen.save_JSONresults_as_csv(json_freezing_values, parent_folder)

    def init_viewLists(self):
        """
        self.result_file_type_comboBox.addItem("Result file type...")
        self.result_file_type_comboBox.addItem("DLC file (.csv)")
        self.result_file_type_comboBox.addItem("Sleap file (.csv)")
        self.result_file_type_comboBox.addItem("Video freezing file")
        self.result_file_type_comboBox.addItem("Track freezing file")
        """
        if splash_screen.videos_listWidget.count()>0 :
            files_paths = [splash_screen.videos_listWidget.item(x).text() for x in range(splash_screen.videos_listWidget.count())]
            files_paths.sort(key=lambda x: (os.path.dirname(x), os.path.basename(x)))
            # test the first file : video or track file ?
            filename, file_extension = os.path.splitext(files_paths[0])
            # get directory file and go to dir\nodesFreezResults
            if file_extension in self.videos_listWidget.valid_extensions:
                for file_path in files_paths:
                    item = QListWidgetItem(os.path.basename(file_path))  # Display only filename
                    item.setData(Qt.UserRole, file_path)  # Store full path
                    item.setToolTip(file_path)
                    self.videos_listWidget.addItem(item)
                # get the pix_freezing result file
                dirName=os.path.dirname(files_paths[0])
                dirResults=os.path.join(dirName,'pixFreezResults')
                # If it's a folder, list all files inside the folder
                file_extensions='.csv'

                self.list_files_in_folder(dirResults,file_extensions,self.resultFiles_listWidget)

                self.result_file_type_comboBox.setCurrentText("Video freezing file")
                self.refresh_load_result_combo()

        elif splash_screen.tracks_listWidget.count()>0 :
            files_paths = [splash_screen.tracks_listWidget.item(x).text() for x in range(splash_screen.tracks_listWidget.count())]
            # test the first file : video or track file ?
            filename, file_extension = os.path.splitext(files_paths[0])
            if file_extension in self.resultFiles_listWidget.valid_extensions:
                # get path of the first file in list
                dirName=os.path.dirname(files_paths[0])
                dirResults=os.path.join(dirName,'nodesFreezResults')
                # If it's a folder, list all files inside the folder
                file_extensions='.csv' #=ui.resultFiles_listWidget.valid_extensions

                self.list_files_in_folder(dirResults,file_extensions,self.resultFiles_listWidget)

                self.result_file_type_comboBox.setCurrentText("Track freezing file")
                self.refresh_load_result_combo()

        else : _dbg("no file to display !")

    def list_files_in_folder(self,rawDir_path,file_extensions,listWidget):
        for root, dirs, files in os.walk(rawDir_path):
            for file_name in files:
                # Check if the file has a video extension
                if file_name.lower().endswith(file_extensions)and file_name !="freezing_Results.csv":
                    file_path=os.path.join(root, file_name)
                    item = QListWidgetItem(os.path.basename(file_path))  # Display only filename
                    item.setData(Qt.UserRole, file_path)  # Store full path
                    item.setToolTip(file_path)
                    listWidget.addItem(item)

    def test_freezing_type(self):
        if (self.result_file_type_comboBox.currentText()=="DLC file (.csv)" or
            self.result_file_type_comboBox.currentText()=="Sleap file (.csv)") :
            freezing_type="not_freezing"
        elif self.result_file_type_comboBox.currentText()=="Video freezing file":
            freezing_type="pix_freezing"
        elif self.result_file_type_comboBox.currentText()=="Track freezing file":
            freezing_type="nodes_freezing"
        else :
            _dbg("no freezing type defined !")
            message="You must choose a type of result file"
            QMessageBox.warning(self,"warning",message,QMessageBox.Ok)
            data=[]
            self.resultsData.dataFrame = pd.DataFrame(data)
            freezing_type=None

        return freezing_type

    def init_freezing_parameters(self):
        self.new_freezing_threshold_label.setText(str(splash_screen.freezing_threshold))
        self.min_freezing_duration_slider.setValue(int(splash_screen.freezing_min_duration*10))
        self.framerate=splash_screen.video_fps
        self.manual_scoring_panel.set_framerate(self.framerate)
        self.userThresh_tableWidget.setItem(0, 0, QTableWidgetItem(str(splash_screen.freezing_threshold)))
        self.userThresh_tableWidget.insertRow(0)

    def load_json(self,path):

        try :
            with open(path, 'r') as file:
                json_data=json.load(file)
                _dbg("*********")
                _dbg("load json file ", path)
                _dbg(json_data)
                _dbg("**********")

            freezing_type=self.test_freezing_type()
            if freezing_type=="pix_freezing":
                splash_screen.init_pixel_analysis_param_from_template(json_data)
                self.init_freezing_parameters()
                splash_screen.pixel_template_isLoaded=True

            elif freezing_type=="nodes_freezing":
                splash_screen.init_track_analysis_param_from_template(json_data)
                self.init_freezing_parameters()
                splash_screen.nodes_template_isLoaded=True

            else :
                return

        except ValueError as error:
            _dbg("invalid json file", path, error)

    def calculate_user_freezing_threshold(self):
        """lowest threshold making the selected frame range completely freezing (nodes or pixels)"""
        first_frame = int(self.setFirstFrameForCorrection_label.text())
        last_frame = int(self.setLastFrameForCorrection_label.text())
        # reload dataframe from original result
        self.resultsData.csvFilePath = self.resultFiles_listWidget.selectedItems()[0].data(Qt.UserRole)
        self.resultsData.dataFrame = self.load_data(self.resultsData.csvFilePath)
        df = self.resultsData.dataFrame.copy()

        current_threshold = self.new_freezing_threshold_label.text()
        min_freezing_duration = self.min_freezing_duration_slider.value() / 10

        freezing_type = self.test_freezing_type()
        if freezing_type == "nodes_freezing":
            new_threshold, confidence = splash_screen.node_velocity_new_threshold(
                df, [first_frame, last_frame], current_threshold, min_freezing_duration)
        elif freezing_type == "pix_freezing":
            new_threshold, confidence = splash_screen.frame_diff_new_threshold(
                df, [first_frame, last_frame], current_threshold, min_freezing_duration)
        else:
            _dbg("no freezing type defined !")
            return

        self.new_freezing_threshold_label.setText(str(round(new_threshold, 2)))
        _dbg(f"new threshold: {new_threshold} with confidence: {confidence}")

    def preview_user_freezing_threshold(self):
        self.preview_freezing_threshold(
                            float(self.new_freezing_threshold_label.text()),
                            self.min_freezing_duration_slider.value()/10)

    def preview_table_freezing_threshold(self,value):
        self.preview_freezing_threshold(value,self.min_freezing_duration_slider.value()/10)
        self.new_freezing_threshold_label.setText(str(value))

    def preview_freezing_threshold(self, newThreshold, freezing_min_duration):
        """display the freezing sequences obtained with newThreshold / freezing_min_duration"""
        freezing_type = self.test_freezing_type()
        _dbg(f"{freezing_type} preview: threshold={newThreshold}, min. duration={freezing_min_duration}s ")
        if freezing_type not in ("nodes_freezing", "pix_freezing"):
            _dbg("no freezing type defined !")
            return

        framerate = splash_screen.video_fps
        df = self.resultsData.dataFrame.copy()

        df_rawfreezing = splash_screen.detect_freezing_from_activity(df, newThreshold)
        df_rawfreezing[freezing_type] = df_rawfreezing['raw_freezing'].copy()
        df_new = splash_screen.post_process_rawfreezing(df_rawfreezing, freezing_type, freezing_min_duration)
        df_new = splash_screen.identify_freezing_sequences(df_new, freezing_type)
        df_new = splash_screen.reprocess_low_confidence_sequences(
            df_new, freezing_type, 'raw_freezing', 'raw_dilate', self.confidence)
        df_new, freezing_sequences_list, mean_freezing_length = splash_screen.find_freezing_sequences(df_new)

        _dbg(f"total freezing time={total_freezing_seconds(df_new, freezing_type, freezing_min_duration, framerate)}s")

        color = [0, 200, 255]  # TODO: define fixed color for freezing or create function to get it from list
        create_freezing_linearRgn(df_new, color, self.seqRgn_new)

    def add_user_freezing_threshold(self):
        """add a row (threshold, std of the activity in the selected region, confidence) to the user table"""
        df = self.resultsData.dataFrame.copy()
        posStart, posEnd = self.regionlr.getRegion()
        subset_df = df[(df['frame_idx'] >= int(posStart)) & (df['frame_idx'] <= int(posEnd))]

        # TODO: find a best way to express warning
        std = round(subset_df['activity'].std(), 2)
        warning = self.confidence
        new_threshold = float(self.new_freezing_threshold_label.text())

        row_position = self.userThresh_tableWidget.rowCount()
        self.userThresh_tableWidget.insertRow(row_position)
        self.userThresh_tableWidget.setItem(row_position, 0, QTableWidgetItem(str(new_threshold)))
        self.userThresh_tableWidget.setItem(row_position, 1, QTableWidgetItem(str(std)))
        self.userThresh_tableWidget.setItem(row_position, 2, QTableWidgetItem(str(warning)))

    def delete_selected_row(self):
        selected_items = self.userThresh_tableWidget.selectedItems()
        if selected_items:
            # Get the row of the first selected item
            row = selected_items[0].row()
            self.userThresh_tableWidget.removeRow(row)

    def select_threshold_on_table(self,selected_item):
        new_threshold=selected_item.text()
        self.new_freezing_threshold_label.setText(str(new_threshold))

    def read_analysis_settings(self, folder):
        """
        analysis window set during the automatic analysis, read from the json files saved with the result files:
        ({result name: start frame}, analysis duration in seconds); empty / 0 when the files are not there
        """
        starts, duration = {}, 0
        try:
            with open(os.path.join(folder, "summary_freezing_Results.json")) as summary_file:
                for result in json.load(summary_file):
                    starts[str(result["animal"])] = result.get("start_frame", 0)
        except (OSError, ValueError, KeyError, TypeError):
            pass
        try:
            with open(os.path.join(folder, "freezing_template.json")) as template_file:
                duration = json.load(template_file).get("analysis_duration", 0)
        except (OSError, ValueError, AttributeError):
            pass
        return starts, duration

    @staticmethod
    def result_start_frame(csv_path, df, starts, freezing_type):
        """
        first video frame analysed for a result file: saved start_frame of the automatic analysis, otherwise
        deduced from the first frame_idx of the csv (csv files keep the frame index of the video;
        track analysis numbers the first frame of its window 1)
        """
        name = os.path.basename(csv_path)
        stem = name[:-len("_freezing.csv")] if name.endswith("_freezing.csv") else os.path.splitext(name)[0]
        for animal, start in starts.items():
            if animal == stem or os.path.splitext(animal)[0] == stem or animal == name:
                return int(start)
        first = df['frame_idx'].min()
        if pd.isna(first):
            return 0
        return max(int(first) - (1 if freezing_type == "nodes_freezing" else 0), 0)

    def apply_user_freezing_threshold(self):
        """
        apply the freezing threshold defined by the user on all the files of the result list;
        results (csv, json, summary) are saved in <chosen folder>/<pix|nodes>FreezResults_<threshold>
        """
        freezing_type = self.test_freezing_type()
        if freezing_type not in ("pix_freezing", "nodes_freezing"):
            return
        freezing_min_duration = self.min_freezing_duration_slider.value() / 10
        new_threshold = float(self.new_freezing_threshold_label.text())

        prefix = "pixFreezResults_" if freezing_type == 'pix_freezing' else "nodesFreezResults_"
        freezing_suffix = prefix + str(new_threshold)

        resultsData_path = self.resultFiles_listWidget.item(0).data(Qt.UserRole)
        parent_folder = os.path.dirname(os.path.dirname(resultsData_path))

        new_directory = select_directory(parent_folder)
        if not new_directory:
            return
        freezing_results_path = os.path.join(new_directory, freezing_suffix)
        os.makedirs(freezing_results_path, exist_ok=True)
        _dbg("results will be saved in ", freezing_results_path)

        track_files_list=[]
        # the analysis window (start frame, duration) of the automatic analysis is kept: the result files already
        # hold the analysed frames only, frame_idx is brought back to the start of the window for the calculations
        starts, analysis_duration = self.read_analysis_settings(os.path.dirname(resultsData_path))

        if freezing_type=="nodes_freezing":
            framerate=splash_screen.video_fps
            pixel_size=splash_screen.video_pixelSize
            #get dictionnary with nodes names references
            #splash_screen.nodes_dict
            splash_screen.nodes_freezing_values_dict_list=[]
            for index in range(self.resultFiles_listWidget.count()):

                self.resultsData.csvFilePath=self.resultFiles_listWidget.item(index).data(Qt.UserRole)
                _dbg("apply new threshold on : ", self.resultsData.csvFilePath)

                df=self.load_data(self.resultsData.csvFilePath)
                start_frame=self.result_start_frame(self.resultsData.csvFilePath, df, starts, freezing_type)
                if start_frame:
                    df['frame_idx']=df['frame_idx']-start_frame

                #----------------------------------------------------freezing analysis
                df_freezing=splash_screen.detect_freezing_from_activity(df,new_threshold)
                df_freezing['nodes_freezing'] = df_freezing['raw_freezing'].copy()
                df_freezing=splash_screen.post_process_rawfreezing(df_freezing, 'nodes_freezing',freezing_min_duration)

                df_freezing=splash_screen.identify_freezing_sequences(df_freezing,"nodes_freezing")

                df_freezing = splash_screen.reprocess_low_confidence_sequences(df_freezing, 'nodes_freezing', 'raw_freezing', 'raw_dilate')
                # -->identify_freezing_sequences inside

                df_freezing,freezing_sequences_list,mean_freezing_length = splash_screen.find_freezing_sequences(df_freezing)

                bin_freezing_list=splash_screen.calculate_freezing_per_bin(df_freezing,framerate,freezing_min_duration)
                bin_speed_list=splash_screen.calculate_speed_per_bin(df_freezing,'nose',framerate)

                #----------------------------------------------------------------------

                # analyze immobility = no body movement but head
                immobility_nodes=[splash_screen.nodes_dict['hip_left'],splash_screen.nodes_dict['hip_right'],splash_screen.nodes_dict['tail_root']]
                df_freezing=splash_screen.tracks_analyzer.immobility_analysis(df_freezing,self.resultsData.csvFilePath,immobility_nodes,framerate)

                #TODO : maybe move this in the main interface with a dedicated button
                bodySize_wmean_freezing=splash_screen.tracks_analyzer.extract_bodysize_by_freezingsequences(df_freezing)
                bodySize_wmean_freezBin_list=splash_screen.tracks_analyzer.extract_bodysize_by_binned_freezingsequences(df_freezing,framerate)

                mean_centroid_speed = splash_screen.tracks_analyzer.calculate_mean_velocity(df_freezing,'centroid')
                total_distance = splash_screen.tracks_analyzer.calculate_total_distance(df_freezing,"centroid",pixel_size)

                total_freezing_time = total_freezing_seconds(df_freezing, "nodes_freezing", freezing_min_duration, framerate)

                max_frame = df['frame_idx'].max()
                total_duration = max_frame/framerate

                #save the enhanced dataframe in csv file ---------------------------------------------------------SAVE df
                file_name=os.path.basename(self.resultsData.csvFilePath)
                result_name=file_name + "_freezing.csv"
                if start_frame:
                    df_freezing=df_freezing.assign(frame_idx=df_freezing['frame_idx']+start_frame)
                df_freezing.to_csv(os.path.join(freezing_results_path,result_name))

                freezing_values_dict=splash_screen.create_nodeFreez_dict_perVideo(
                                            file_name,
                                            new_threshold,
                                            framerate,pixel_size,splash_screen.nodes_dict,
                                            freezing_min_duration,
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
                                            start_frame)

                #Create a list of dict, one dict per animal with all results
                #add the dictionnary to the list
                splash_screen.nodes_freezing_values_dict_list.append(freezing_values_dict)
                track_files_list.append(file_name)
                #---------------------------------------------------------------------

            #create dict for parameters
            nodes_parameters_dict=splash_screen.create_nodes_parameters_dict(track_files_list,
                                                               "nodes_freezing",
                                                               splash_screen.nodes_dict,
                                                               pixel_size,
                                                               new_threshold,
                                                               framerate,
                                                               freezing_min_duration,
                                                               analysis_duration)

            # save dictionnaries list results as a JSON file
            json_parameters, json_freezing_values=splash_screen.save_results_asjson(
                                                        nodes_parameters_dict,
                                                        splash_screen.nodes_freezing_values_dict_list,
                                                        freezing_results_path)

            #create csv file with keys as columns
            splash_screen.save_JSONresults_as_csv(json_freezing_values,freezing_results_path)

        elif freezing_type=="pix_freezing":
            framerate = splash_screen.video_fps
            self.roi_pos = splash_screen.roi_pos
            self.roi_size = splash_screen.roi_size
            noise_threshold = splash_screen.dark_noise_threshold_spinbox.value()
            video_files_list=[]
            splash_screen.pix_freezing_values_dict_list=[]

            for index in range(self.resultFiles_listWidget.count()):

                #get path to results_files (videoName_freezing.csv)
                self.resultsData.csvFilePath=self.resultFiles_listWidget.item(index).data(Qt.UserRole)
                _dbg("apply new threshold on : ", self.resultsData.csvFilePath)

                #clean result_file name to find video_name
                file_name=os.path.basename(self.resultsData.csvFilePath) #without extension
                video_name=file_name[0:-13]

                #create dataframe from csv file
                df=self.load_data(self.resultsData.csvFilePath)
                start_frame=self.result_start_frame(self.resultsData.csvFilePath, df, starts, freezing_type)
                if start_frame:
                    df['frame_idx']=df['frame_idx']-start_frame

                df_freezing = splash_screen.calculate_pix_freezing(df,new_threshold,freezing_min_duration)

                #calculate difference between raw and post-processed freezing
                sum_rawfreezing= df_freezing['raw_freezing'].sum()
                sum_pixfreezing= df_freezing['pix_freezing'].sum()
                diff_raw_pix= sum_rawfreezing-sum_pixfreezing
                ratio_raw_pix=round(diff_raw_pix/sum_rawfreezing,2)

                #calculate results freezing data and create dictionnary with results and parameters
                freezing_values_dict=splash_screen.pix_freezing_measurements(video_name,
                                                                             df_freezing,
                                                                             "pix_freezing",
                                                                             self.roi_pos, self.roi_size,
                                                                             noise_threshold,
                                                                             new_threshold,
                                                                             framerate,
                                                                             ratio_raw_pix,
                                                                             freezing_min_duration,
                                                                             start_frame)

                # save dataframe to csv in an other folder pix_result_userThresh
                result_name=video_name + "_freezing.csv"
                if start_frame:
                    df_freezing=df_freezing.assign(frame_idx=df_freezing['frame_idx']+start_frame)
                df_freezing.to_csv(os.path.join(freezing_results_path,result_name))

                #Create a list of dict, one dict per animal with all results
                #add the dictionnary to the list
                splash_screen.pix_freezing_values_dict_list.append(freezing_values_dict)
                video_files_list.append(video_name)

            pix_parameters_dict=splash_screen.create_pix_parameters_dict(video_files_list,
                                                        "pix_freezing",
                                                        self.roi_pos, self.roi_size,
                                                        noise_threshold,
                                                        new_threshold,
                                                        framerate,
                                                        freezing_min_duration,
                                                        analysis_duration)

            # save dictionnaries list results as a JSON file
            json_parameters, json_freezing_values=splash_screen.save_results_asjson(
                                                            pix_parameters_dict,
                                                            splash_screen.pix_freezing_values_dict_list,
                                                            freezing_results_path)

            #create csv file with keys as columns
            splash_screen.save_JSONresults_as_csv(json_freezing_values,freezing_results_path)

    #-----------------------------------------------------------------------------------end dataframe

    def select_freezing_sequence_by_length(self,df,min_length):
        """
        Filters freezing sequences based on a minimum length
        """
        # Filter out rows where 'sequence' is not assigned (freezing == False)
        df_freezing = df.dropna(subset=['sequence'])

        # Keep only sequences longer than min_length
        valid_sequences = df_freezing[df_freezing['length'] >= min_length]['sequence'].unique()

        # Filter original dataframe to only include these sequences
        df_filtered = df_freezing[df_freezing['sequence'].isin(valid_sequences)]

        # Group by 'sequence' and get the first and last 'frame_idx' for each block
        block_ranges = df_filtered.groupby('sequence')['frame_idx'].agg([('start_frame', 'first'), ('end_frame', 'last')])

        # Convert to list of tuples
        filtered_freezing_sequences = list(block_ranges.itertuples(index=False, name=None))

        return filtered_freezing_sequences

    def back_to_freezing_processing(self):
        freezing_type=self.test_freezing_type()
        if freezing_type=="pix_freezing":
            splash_screen.freezing_threshold_value_label.setText(str(self.new_freezing_threshold_label.text()))
        elif freezing_type=="nodes_freezing":

            #TODO : convert node threshold in unity ???
            splash_screen.freezing_threshold_value_label.setText(str(self.new_freezing_threshold_label.text()))

        splash_screen.show()


def launch_main_software():
    ui.init_viewLists()
    ui.init_freezing_parameters()
    ui.show()
# ------------------------------------------------------------------------------------------------------------------


def resource_path(relative_path):
    """ Get absolute path to resource, works for dev and for PyInstaller """
    if getattr(sys, 'frozen', False):  # Check if the app is frozen
        base_path = sys._MEIPASS
    else:
        base_path = os.path.abspath(".")
    return os.path.join(base_path, relative_path)


def clean_app():
    _dbg("")
    _dbg("quit app ...")
    #TODO: close resultFile (resultFile.close())


def quit_App():
    #TODO: close resultFile (resultFile.close())
    sys.exit(app.exec_())


if __name__ == '__main__':
    # Windows doesn't fork(). New processes are spawned via CreateProcess.
    # With python.exe it can use a -c command-line script to call multiprocessing.forking.main.
    # With a frozen executable you're supposed to immediately call freeze_support

    os.environ['QT_AUTO_SCREEN_SCALE_FACTOR'] = '1'

    #initialisation de PyQt
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)
    app = QApplication([])

    # Close splash screen before showing main window
    if getattr(sys, 'frozen', False):
        try:
            import pyi_splash
            pyi_splash.close()
        except Exception:
            pass
    #-------------------------------------------------------------------------------------

    if getattr(sys, 'frozen', False):
        # Running in a PyInstaller bundle
        base_path = sys._MEIPASS
    else:
        # Running in a normal Python environment
        base_path = os.path.abspath(".")

    qss = QSSHelper.open_qss(os.path.join(base_path,'Imagys_blue', 'Imagys-blue.qss'))
    app.setStyleSheet(qss)

    #*problem with icon on spinbox/combo... arrow
    # use from Imagys_blue.qsshelper import QSSHelper
    #-------------------------------------------------------------------------------------

    # Show splash screen
    splash_screen = process_freezing.SplashScreen()
    splash_screen.setAcceptDrops(True)  # Enable drag and drop
    splash_screen.launchSignal.connect(launch_main_software)
    splash_screen.show()

    #--------------------------------------------------------------------------------------

    markScale = graphMark()
    markDLC=graphMark()

    video=vp.Video()

    videoDisplay_Widget=vp.UIVideoDisplay(video)
    videoPlayer_Widget=vp.UIVideoPlayer(videoDisplay_Widget,video,"")
    videoPlayer_Widget.analysisSignal.connect(frame_processing)
    videoPlayer_Widget.enable_arrow_keys()  # Left / Right = previous / next frame, from the whole window
    videoPlayer_Widget.timeLineMoveSignal.connect(update_frameLine_onPlot)

    ui=PyqtgWindow("freezed_mouse-4-112.jpg")
    ui.setAcceptDrops(True)
    ui.d1.addWidget(videoDisplay_Widget)

    videoDisplay_Widget.proxy1 = pg.SignalProxy(videoDisplay_Widget.plotView.scene().sigMouseClicked, rateLimit=60, slot=mouse_clicked)

    #marqueurs de position et d'echelle markStep et markScale
    videoDisplay_Widget.plotView.addItem(markScale)
    videoDisplay_Widget.plotView.addItem(markDLC)

    # add a plotCurveItem on the imageplayer viewbox
    pen=pg.mkPen((0,0,255),width=2)

    track_curve = pg.PlotCurveItem(pen=pen)
    track_curve.setParentItem(videoDisplay_Widget.img)  ## make sure isocurve is always correctly displayed over image
    track_curve.setZValue(10)

    freezMap_scatter = pg.ScatterPlotItem(size=40, pen=None)
    videoDisplay_Widget.plotView.addItem(freezMap_scatter)
    ui.d1.addWidget(videoPlayer_Widget)

    varM=Measure_Var()
    analysisSettings=Analysis_Settings()

    """
    controle des commandes avec le clavier
    """
    app.exec_()
    clean_app()
    _dbg("end of the session")
    app.quit()
