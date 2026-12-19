@echo off
chcp 65001 >nul
title AfterGlow Hub
cd /d "%~dp0"
python -m pip install -q -U "yt-dlp[default]"
python hub.py
pause
