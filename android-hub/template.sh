# AfterGlow LG • Android / Termux
set -eu
if [ -z "${TERMUX_VERSION:-}" ] && [ ! -d /data/data/com.termux/files/usr ]; then
  echo "Bu kurulum Android Termux içindir."
  exit 1
fi
pkg install -y python python-pip ffmpeg nodejs-lts
node -e 'if (+process.versions.node.split(".")[0] < 22) process.exit(1)'
python -m pip install -U yt-dlp yt-dlp-ejs
mkdir -p "$HOME/afterglow-lg/web" "$HOME/bin"
cd "$HOME/afterglow-lg"
python - <<'PY'
from pathlib import Path
import base64, gzip
# FILES
PY
cat > "$HOME/bin/afterglow" <<'AG'
#!/data/data/com.termux/files/usr/bin/bash
set -eu
cd "$HOME/afterglow-lg"
export AG_MOBILE=1 AG_MAXH="${1:-1080}" AG_PORT=8787
case "$AG_MAXH" in 720|1080) ;; *) echo "afterglow 720 veya afterglow 1080"; exit 1;; esac
python -c 'import yt_dlp, yt_dlp_ejs, hub; print("TV için hub adresi",hub.lan_ip())'
ffmpeg -hide_banner -h full 2>&1 | grep -q readrate_initial_burst || { echo "FFmpeg paketini güncelle"; exit 1; }
termux-wake-lock || true
trap 'termux-wake-unlock || true' EXIT
python -u hub.py
AG
chmod 700 "$HOME/bin/afterglow"
echo 'Kurulum tamam. Yeniden çalıştırmak için ~/bin/afterglow'
"$HOME/bin/afterglow"
