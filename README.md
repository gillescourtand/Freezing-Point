# Freezing-Point
"A User-Friendly Software for Automated Scoring of Freezing Behavior in Rodent Models"

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.17022402.svg)](https://doi.org/10.5281/zenodo.17022402)
[![Latest version](https://img.shields.io/github/v/release/gillescourtand/Freezing-Point?include_prereleases&label=latest)](https://github.com/gillescourtand/Freezing-Point/releases)

---

## Table of Contents

1. [Introduction](#introduction)
2. [Quick tutorial](#quick-tutorial)
3. [How to install](#how-to-install)
 
---

## Introduction

<p align="center">
<img src="/stock/freezed_mouse-4crop.png">
</p>

 <div align="justify">Behavioral analysis based on video recording has become the norm in neuroscience research. However, the automatic and accurate extraction of freezing sequences remains a bottleneck for many researchers using the fear conditioning protocol. Most of the available software either have numerous parameters that are unclear and difficult for users to evaluate, or an analysis method that depends on the equipment used for data acquisition and is not sufficiently adaptable to the various experimental conditions that exist.</br>
Freezing-Point facilitates the transparency and accessibility of video analysis and offers a highly automated solution with interactive visualization tools that allow users to intuitively adjust settings to match what they observe. The software is simple and user-friendly enough that it does not require extensive training or reading complex documentation.</br> 
 </br>  
What's more, FreezingPoint has been validated to reliably and robustly extract freezing events in fear conditionning experiments that can handle several datas as input, videos or tracks files produced by markerless pose estimation software as DeepLabCut or SLEAP, across different protocole, and from video with different quality. In practice, FreezingPoint provides an open-source freezing analysis software with user-friendly interactive visualizations to explore parameters and validate results to keep the user close to his data.</div>

## Quick tutorial
[https://github.com/gillescourtand/Freezing-Point/issues/1#issue-3370896659
](https://private-user-images.githubusercontent.com/45424082/484016882-664ab984-69e1-4bd6-be5c-2398de85ae66.mp4?jwt=eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9.eyJpc3MiOiJnaXRodWIuY29tIiwiYXVkIjoicmF3LmdpdGh1YnVzZXJjb250ZW50LmNvbSIsImtleSI6ImtleTUiLCJleHAiOjE3NTkxNDcyNTgsIm5iZiI6MTc1OTE0Njk1OCwicGF0aCI6Ii80NTQyNDA4Mi80ODQwMTY4ODItNjY0YWI5ODQtNjllMS00YmQ2LWJlNWMtMjM5OGRlODVhZTY2Lm1wND9YLUFtei1BbGdvcml0aG09QVdTNC1ITUFDLVNIQTI1NiZYLUFtei1DcmVkZW50aWFsPUFLSUFWQ09EWUxTQTUzUFFLNFpBJTJGMjAyNTA5MjklMkZ1cy1lYXN0LTElMkZzMyUyRmF3czRfcmVxdWVzdCZYLUFtei1EYXRlPTIwMjUwOTI5VDExNTU1OFomWC1BbXotRXhwaXJlcz0zMDAmWC1BbXotU2lnbmF0dXJlPWE4NTE2NDg4YThiMDQ1YTNkNDE4ODZiMGZiYjNmN2JlMjk1YTkzNWUzY2NkMTlkZWQ3MjdiMzUxZGMxZjI4ZTgmWC1BbXotU2lnbmVkSGVhZGVycz1ob3N0In0.6JMBRFNyQAh3PeTH6VDYljSTpqK1BL0rsZ33gsPau2w)

See [USER GUIDE](Doc/User_guide.md) for more details </br> 
videos for test and sleap model for pose estimation can be download on HuggingFace: https://huggingface.co/gillescourtand

To cite the software, please use DOI [![https://doi.org/10.5281/zenodo.17022402](https://zenodo.org/badge/DOI/10.5281/zenodo.17022402.svg)](https://doi.org/10.5281/zenodo.17022402) </br>

## How to INSTALL
### Installation from GitHub

Requires **Python 3.10 to 3.13** and **git**. The application is run from the cloned folder
(it reads its images / qss / gif from `Imagys_blue/` relative to the working directory).

- Expected repository layout

```
FreezingPoint/
├─ FreezingPoint_1_0_3.py              <- entry point
├─ process_freezing_1_0_3.py
├─ frame_diff_preload_or_multi_1_0_2a.py
├─ nodes_tracks_analysis_1_0_3a.py
├─ modules/
│  ├─ __init__.py                      <- empty file, needed
│  ├─ video_player_7.py
│  └─ process_manual_scoring_1_0_0.py
├─ Imagys_blue/                        <- assets: qsshelper.py, Imagys-blue.qss, images, iced_mouse_progress.gif
│  └─ __init__.py                      <- empty file, needed
├─ requirements.txt
└─ requirements-build.txt              <- optional (standalone executable)
```

1. Get the code

```bash
git clone https://github.com/<your-account>/<your-repo>.git FreezingPoint
cd FreezingPoint
```

2. Create an isolated environment and install

Windows (PowerShell):
```powershell
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

Linux / macOS:
```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
```

3. Run (from the repository folder)

```bash
python FreezingPoint_1_0_3.py
```

The Process panel can also be started alone: `python process_freezing_1_0_3.py`.
The video player alone: `python modules/video_player_7.py` (run it from the repository root).

### Update later

```bash
git pull
pip install -r requirements.txt --upgrade
```

