@echo off
chcp 65001 >nul
echo AfterGlow Hub kurulumu
where python >nul 2>nul || (
  echo Python kuruluyor...
  winget install -e --id Python.Python.3.12 --accept-source-agreements --accept-package-agreements
)
where ffmpeg >nul 2>nul || (
  echo ffmpeg kuruluyor...
  winget install -e --id Gyan.FFmpeg --accept-source-agreements --accept-package-agreements
)
where node >nul 2>nul || where deno >nul 2>nul || (
  echo Node.js kuruluyor ^(YouTube icin gerekli^)...
  winget install -e --id OpenJS.NodeJS.LTS --accept-source-agreements --accept-package-agreements
)
python -m pip install -U "yt-dlp[default]"
echo.
echo Kurulum bitti. Yeni bir pencerede baslat.bat'i calistir.
pause
