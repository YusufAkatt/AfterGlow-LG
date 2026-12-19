# -*- coding: utf-8 -*-
"""AfterGlow Hub: eski LG NetCast TV icin PC tarafi.

- Telefon sayfasi (/phone): YouTube linki yapistir, ara, kumanda.
- TV sayfasi (/tv): LG uygulamasi bunu acar, komutlari dinler, HLS oynatir.
- Herhangi bir linki yt-dlp ile cozer, ffmpeg ile 720p H.264/AAC HLS'e cevirir.

Calistirma: python hub.py   (yt-dlp ve ffmpeg gerekli, bkz. kurulum.bat)
"""
import json
import os
import itertools
from concurrent.futures import Future
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PORT = int(os.environ.get("AG_PORT", "8787"))
HERE = os.path.dirname(os.path.abspath(__file__))
WEB = os.path.join(HERE, "web")
WORK = os.path.join(tempfile.gettempdir(), "afterglow-hub")
DATA = os.path.join(HERE, "data.json")
SEG = 4  # HLS parca suresi (sn)
MAXH = int(os.environ.get("AG_MAXH", "1080"))

try:
    import yt_dlp  # type: ignore
except ImportError:  # pragma: no cover
    yt_dlp = None

FFMPEG = shutil.which("ffmpeg") or os.environ.get("AG_FFMPEG", "ffmpeg")

LOCK = threading.RLock()
PLAY_LOCK = threading.RLock()  # oturum degisiklikleri tek sirada
WEB_FILES = {"phone.html", "tv.html"}
HLS_NAME = re.compile(r"^(index\.m3u8|s\d{5}\.ts)$")
MOBILE = os.environ.get("AG_MOBILE") == "1"
COMMAND = threading.Condition(LOCK)
MAX_BODY = 64 * 1024


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def lan_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


# ---------------------------------------------------------------- kalici veri
def load_data():
    try:
        with open(DATA, "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {"history": []}


def save_data():
    tmp = DATA + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(STORE, f, ensure_ascii=False)
    os.replace(tmp, DATA)


STORE = load_data()


def remember(item, pos=None):
    with LOCK:
        h = [x for x in STORE["history"] if x.get("url") != item["url"]]
        old = next((x for x in STORE["history"] if x.get("url") == item["url"]), {})
        rec = {"url": item["url"], "title": item.get("title", ""), "thumb": item.get("thumb", ""),
               "duration": item.get("duration", 0), "pos": old.get("pos", 0), "t": time.time()}
        if pos is not None:
            rec["pos"] = pos
        h.insert(0, rec)
        STORE["history"] = h[:40]
        save_data()


def set_pos(url, pos):
    with LOCK:
        for x in STORE["history"]:
            if x.get("url") == url:
                x["pos"] = pos
        save_data()


# ---------------------------------------------------------------- cozumleme
INFO_CACHE = {}
SUBS_CACHE = {}


INFLIGHT = {}
LOOKUP = threading.Lock()
WARM = threading.Condition()
PENDING = []
SEARCH_CACHE = {}


def resolve(url):
    # Join an existing lookup, but never serialize unrelated video selections.
    with LOOKUP:
        result = INFLIGHT.get(url)
        owner = result is None
        if owner:
            result = INFLIGHT[url] = Future()
    if not owner:
        return result.result()
    try:
        info = _resolve(url)
        result.set_result(info)
        return info
    except Exception as exc:
        result.set_exception(exc)
        raise
    finally:
        with LOOKUP:
            INFLIGHT.pop(url, None)


COOKIES_FILE = os.environ.get("AG_COOKIES") or os.path.join(HERE, "cookies.txt")
COOKIES_BROWSER = os.environ.get("AG_COOKIES_BROWSER", "").strip()
_AUTO_BROWSER = [None]


def _parse_browser(spec):
    parts = [p.strip() for p in spec.split(":") if p.strip()]
    return tuple(parts) if parts else None


def _cookie_opts():
    if COOKIES_FILE and os.path.isfile(COOKIES_FILE) and os.path.getsize(COOKIES_FILE) > 0:
        return {"cookiefile": COOKIES_FILE}, "cookies.txt"
    if COOKIES_BROWSER:
        b = _parse_browser(COOKIES_BROWSER)
        if b:
            return {"cookiesfrombrowser": b}, COOKIES_BROWSER
    if _AUTO_BROWSER[0]:
        return {"cookiesfrombrowser": _AUTO_BROWSER[0]}, _AUTO_BROWSER[0][0]
    return {}, ""


def _needs_cookies(exc):
    msg = str(exc).lower()
    return "not a bot" in msg or "confirm you" in msg or "use --cookies" in msg


def _resolve(url):
    """yt-dlp ile bilgi al (1 saat onbellek)."""
    c = INFO_CACHE.get(url)
    if c and time.time() - c[0] < 3600:
        return c[1]
    if yt_dlp is None:
        raise RuntimeError("yt-dlp kurulu degil")
    # YouTube JS dogrulamasi icin deno ya da node gerekir; yoksa linkler 403 verebilir.
    base = {"quiet": True, "no_warnings": True, "noplaylist": True, "skip_download": True,
            "js_runtimes": {"deno": {}, "node": {}}}
    copts, src = _cookie_opts()
    try:
        with yt_dlp.YoutubeDL(dict(base, **copts)) as y:
            info = y.extract_info(url, download=False)
    except Exception as exc:
        if MOBILE or (COOKIES_FILE and os.path.isfile(COOKIES_FILE)) or COOKIES_BROWSER or not _needs_cookies(exc):
            raise
        info = None
        last_err = exc
        for name in ("edge", "chrome", "firefox"):
            try:
                with yt_dlp.YoutubeDL(dict(base, cookiesfrombrowser=(name,))) as y:
                    info = y.extract_info(url, download=False)
                _AUTO_BROWSER[0] = (name,)
                log("cerez kaynagi:", name)
                break
            except Exception as b_exc:
                last_err = b_exc
        if info is None:
            raise RuntimeError(
                "YouTube oturum/cerez istiyor. Tarayici cerezi okunamadi (%s). "
                "hub/cookies.txt ekleyin veya tarayiciyi kapatip tekrar deneyin." % str(last_err)[:180]
            ) from exc
    if info.get("_type") == "playlist" and info.get("entries"):
        info = info["entries"][0]
    with LOOKUP:
        if len(INFO_CACHE) >= (5 if MOBILE else 30):
            INFO_CACHE.pop(next(iter(INFO_CACHE), None), None)
        INFO_CACHE[url] = (time.time(), info)
    return info


def pick(info, direct_only=False, limit=MAXH):
    """(girdiler, video_kopyalanabilir_mi) dondurur. girdi = (url, headers)."""
    fmts = info.get("formats") or []
    hdr = info.get("http_headers") or {}

    def h(f):
        return f.get("height") or 0

    def ok_h(f):
        return (0 < h(f) <= limit and (f.get("width") or 0) <= 1920
                and (h(f) <= 720 or (f.get("fps") or 30) <= 30))

    def avc(f):
        return str(f.get("vcodec", "")).startswith("avc1")

    def direct(f):
        return f.get("protocol", "https") in ("http", "https") and not f.get("has_drm")

    fmts = [f for f in fmts if not f.get("has_drm") and f.get("protocol") not in ("http_dash_segments", "mhtml")]
    if direct_only:
        fmts = list(filter(direct, fmts))
    vonly = [f for f in fmts if f.get("vcodec") not in (None, "none") and f.get("acodec") in (None, "none") and ok_h(f)]
    aonly = [f for f in fmts if f.get("acodec") not in (None, "none") and f.get("vcodec") in (None, "none")]
    both = [f for f in fmts if f.get("vcodec") not in (None, "none") and f.get("acodec") not in (None, "none") and ok_h(f)]

    def best(lst, key):
        return sorted(lst, key=key)[-1] if lst else None

    def inp(f):
        return (f["url"], dict(hdr, **(f.get("http_headers") or {})))

    # 0) YouTube HLS (m3u8) H.264 video + HLS ses: available_at beklemesi yok, en hizli baslangic.
    hv = best([f for f in vonly if avc(f) and "m3u8" in str(f.get("protocol", ""))], lambda f: (h(f), f.get("tbr") or 0))
    ha = best([f for f in fmts if "m3u8" in str(f.get("protocol", "")) and f.get("vcodec") == "none"],
              lambda f: f.get("abr") or f.get("tbr") or 0)
    # 1) H.264 ayri video + m4a ses (YouTube 720p). Dogrudan kopya, CPU harcamaz.
    v = best([f for f in vonly if avc(f) and direct(f)], lambda f: (h(f), f.get("tbr") or 0))
    a = best([f for f in aonly if str(f.get("acodec", "")).startswith("mp4a") and direct(f)],
             lambda f: f.get("abr") or 0)
    if hv and ha and os.environ.get("AG_NO_HLS") != "1" and (not v or not a or h(hv) >= h(v)):
        return [inp(hv), inp(ha)], True
    if v and a:
        return [inp(v), inp(a)], True
    # 2) Ses+video birlikte (HLS ya da MP4), H.264 ise kopya.
    b = best(both, lambda f: (avc(f), h(f), f.get("tbr") or 0))
    if b:
        return [inp(b)], avc(b)
    # 3) Ne varsa: en iyi video + ses, yeniden kodla.
    v = best(vonly, lambda f: (h(f), f.get("tbr") or 0))
    a = best(aonly, lambda f: f.get("abr") or 0)
    if v and a:
        return [inp(v), inp(a)], False
    if info.get("url") and not direct_only and (not h(info) or ok_h(info)):
        return [(info["url"], hdr)], False
    raise RuntimeError("oynatilabilir bicim bulunamadi")


def sub_url(info):
    """Turkce altyazi: elle yazilmis > otomatik (ceviri dahil)."""
    for key in ("subtitles", "automatic_captions"):
        tracks = (info.get(key) or {})
        for lang in ("tr", "tr-TR", "tr-orig"):
            for t in tracks.get(lang) or []:
                if t.get("ext") == "vtt" and t.get("url"):
                    return t["url"], key == "automatic_captions"
    return None, False


def fetch_text(url, headers):
    """Altyaziyi yt-dlp'nin kendi HTTP oturumuyla al (YouTube 429'a daha dayanikli)."""
    if yt_dlp is not None:
        with yt_dlp.YoutubeDL({"quiet": True, "no_warnings": True}) as y:
            from yt_dlp.networking import Request as YReq
            r = y.urlopen(YReq(url, headers=headers))
            return r.read().decode("utf-8", "replace")
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=15) as r:
        return r.read().decode("utf-8", "replace")


TS = re.compile(r"(?:(\d+):)?(\d+):(\d+)[.,](\d+)")


def _sec(s):
    m = TS.match(s.strip())
    if not m:
        return 0.0
    hh, mm, ss, ms = m.groups()
    return int(hh or 0) * 3600 + int(mm) * 60 + int(ss) + int(ms.ljust(3, "0")[:3]) / 1000.0


def parse_vtt(text):
    cues = []
    blocks = re.split(r"\r?\n\r?\n", text)
    for b in blocks:
        lines = [l for l in b.splitlines() if l.strip()]
        for i, l in enumerate(lines):
            if "-->" in l:
                st, en = l.split("-->", 1)
                en = en.strip().split(" ")[0]
                body = " ".join(lines[i + 1:])
                body = re.sub(r"<[^>]+>", "", body).strip()
                if body:
                    s, e = _sec(st), _sec(en)
                    if cues and cues[-1][2] == body and s - cues[-1][1] < 0.5:  # otomatik altyazi tekrari
                        cues[-1][1] = e
                    elif cues and body.startswith(cues[-1][2]) and s - cues[-1][1] < 0.5:
                        cues[-1][1] = s
                        cues.append([s, e, body[len(cues[-1][2]):].strip() or body])
                    else:
                        cues.append([s, e, body])
                break
    return [[round(a, 2), round(b, 2), t] for a, b, t in cues if t]


# ---------------------------------------------------------------- oturum
class Session:
    def __init__(self):
        self.sid = 0
        self.proc = None
        self.item = None
        self.offset = 0.0
        self.error = ""
        self.subs = []
        self.dir = None
        self.resolving = False
        self.wait_until = 0
        self.active = False
        self.retry = False
        self.limit = MAXH
        self.height = 0
        self.snapshot = (None, 0, 0.0)
        self.pending = False

    def stop(self):
        self.pending = False
        self.active = False
        p = self.proc
        self.proc = None
        if p and p.poll() is None:
            try:
                p.terminate()
                p.wait(5)
            except Exception:
                try:
                    p.kill()
                except Exception:
                    pass

    def start(self, url, offset=0.0):
        with PLAY_LOCK:
            return self._start(url, offset)

    def _start(self, url, offset=0.0, retry=False):
        self.resolving = True
        try:
            info = resolve(url)
            if retry:
                self.limit = min(self.limit, 720)
            inputs, copy = pick(info, direct_only=retry and self.hls, limit=self.limit)
            selected = next((f for f in info.get("formats") or [] if f.get("url") == inputs[0][0]), {})
            self.height = selected.get("height") or 0
        finally:
            self.resolving = False
        self.stop()
        self.sid = next(IDS)
        self.error = ""
        live = bool(info.get("is_live"))
        self.offset = 0.0 if live else max(0.0, float(offset or 0))
        # eski oturum klasorlerini sil (disk dolmasin)
        for name in os.listdir(WORK) if os.path.isdir(WORK) else []:
            if name.isdigit() and int(name) < self.sid and name != str(S.sid):
                shutil.rmtree(os.path.join(WORK, name), ignore_errors=True)
        self.dir = os.path.join(WORK, str(self.sid))
        shutil.rmtree(self.dir, ignore_errors=True)
        os.makedirs(self.dir, exist_ok=True)
        thumb = info.get("thumbnail") or ""
        self.item = {"url": url, "title": info.get("title") or url, "thumb": thumb,
                     "duration": int(info.get("duration") or 0), "live": live}
        cmd = [FFMPEG, "-nostdin", "-hide_banner", "-loglevel", "error"]
        for u, hd in inputs:
            hs = "".join("%s: %s\r\n" % (k, v) for k, v in hd.items())
            if self.offset and not self.item["live"]:
                cmd += ["-ss", "%.2f" % self.offset]
            if hs:
                cmd += ["-headers", hs]
            cmd += ["-reconnect", "1", "-reconnect_streamed", "1", "-reconnect_delay_max", "5"]
            if MOBILE and not live:
                cmd += ["-readrate", "1.05", "-readrate_initial_burst", "75"]
            cmd += ["-i", u]
        if len(inputs) == 2:
            cmd += ["-map", "0:v:0", "-map", "1:a:0"]
        else:
            cmd += ["-map", "0:v:0?", "-map", "0:a:0?"]
        if copy:
            cmd += ["-c:v", "copy"]
        else:
            cmd += ["-c:v", "libx264", "-preset", "veryfast", "-profile:v", "main", "-level", "4.0",
                    "-vf", "scale=-2:'min(%d,ih)'" % self.limit, "-g", str(SEG * 25), "-sc_threshold", "0"]
        audio = next((f for f in info.get("formats") or [] if f.get("url") == inputs[-1][0]), {})
        # Copy known stereo AAC-LC only. Unknown HLS metadata uses the compatibility path.
        self.audio_copy = (not retry and audio.get("acodec") == "mp4a.40.2"
                           and audio.get("audio_channels") in (1, 2))
        if self.audio_copy:
            cmd += ["-c:a", "copy"]
        else:
            cmd += ["-c:a", "aac", "-b:a", "160k", "-ac", "2"]
        cmd += ["-f", "hls", "-hls_time", str(SEG)]
        if self.item["live"]:  # canli: kayan liste, eski parcalar silinir
            cmd += ["-hls_list_size", "30", "-hls_flags", "delete_segments"]
        else:
            cmd += ["-hls_list_size", "0", "-hls_playlist_type", "event"]
        cmd += [
                "-hls_segment_filename", os.path.join(self.dir, "s%05d.ts"),
                os.path.join(self.dir, "index.m3u8")]
        log("oynat:", self.item["title"], "@", int(self.offset), "kopya" if copy else "kodlama")
        # YouTube yeni linkleri birkac saniye sonra acar (available_at); erken istek 403 verir.
        urls = set(u for u, _ in inputs)
        avail = max([f.get("available_at") or 0 for f in (info.get("formats") or []) if f.get("url") in urls] +
                    [info.get("available_at") or 0])
        wait = max(0.0, avail - time.time() + 0.5)
        self.hls = any(f.get("url") in urls and "m3u8" in str(f.get("protocol"))
                       for f in info.get("formats") or [])
        if self.hls:
            # The top-level availability can belong to an unselected HTTPS format.
            wait = max(0.0, max((f.get("available_at") or 0 for f in info.get("formats") or []
                                 if f.get("url") in urls), default=0) - time.time() + 0.5)
        self.retry = retry
        self.active = True
        self.wait_until = time.monotonic() + wait
        self.pending = True
        timer = threading.Timer(45, self._timeout, args=(self.sid,))
        timer.daemon = True
        timer.start()
        if wait > 0:
            log("YouTube %.0f sn bekletiyor" % wait)
        threading.Thread(target=self._launch, args=(cmd, self.sid, wait), daemon=True).start()
        # altyazi arka planda (YouTube 429 verirse oynatmayi geciktirmesin)
        self.subs = SUBS_CACHE.get(url) or []
        if not self.subs:
            threading.Thread(target=self._load_subs, args=(info, url, self.sid), daemon=True).start()
        if self is S and not retry:
            remember(self.item)
        return self.sid

    def _launch(self, cmd, sid, wait):
        if wait:
            time.sleep(min(wait, 60))
        with PLAY_LOCK:
            if sid != self.sid or not self.pending:  # bu arada durduruldu ya da yeni video
                return
            try:
                self.proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
                                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            except OSError:
                self._fallback(sid)
                return
            self.pending = False
            threading.Thread(target=self._watch, args=(self.proc, sid), daemon=True).start()

    def _load_subs(self, info, url, sid):
        su, auto = sub_url(info)
        if not su:
            return
        for attempt in range(4):
            try:
                cues = parse_vtt(fetch_text(su, info.get("http_headers") or {}))
                SUBS_CACHE[url] = cues
                if sid == self.sid:
                    self.subs = cues
                log("altyazi:", len(cues), "satir", "(otomatik)" if auto else "")
                return
            except Exception as e:  # noqa
                log("altyazi alinamadi:", e)
                if "429" not in str(e) or sid != self.sid:
                    return
                time.sleep(3 + attempt * 5)

    def _watch(self, p, sid):
        err = p.stderr.read().decode("utf-8", "replace") if p.stderr else ""
        p.wait()
        with PLAY_LOCK:
            if sid != self.sid or self.proc is not p:
                return
            if not self.ready():
                self._fallback(sid, "403" in err)
            elif p.returncode:
                self.error = "Video akışı kesildi."

    def _timeout(self, sid):
        with PLAY_LOCK:
            self._fallback(sid)

    def _fallback(self, sid, refresh=False):
        if sid != self.sid or not self.active or self.ready() or self not in (S, NEXT):
            return
        self.stop()
        if not self.retry:
            url = self.item["url"]
            if refresh or not self.hls:
                INFO_CACHE.pop(url, None)
            try:
                self._start(url, self.offset, retry=True)
                if self is S:
                    push({"c": "load", "sid": self.sid})
                return
            except Exception as exc:
                log("Tekrar başarısız", type(exc).__name__)
        self.error = "Video başlatılamadı. Bağlantıyı kontrol edip tekrar deneyin."

    def phase(self, ready):
        if self.resolving:
            return "Bağlantı çözülüyor…"
        if ready or not self.active:
            return ""
        remaining = int(self.wait_until - time.monotonic() + 0.999)
        return ("Bekleniyor %d sn" % remaining if remaining > 0 else "Hazırlanıyor…")

    def metrics(self):
        # EVENT segment durations vary with the source keyframe spacing.
        if not self.dir:
            return 0, 0.0
        path = os.path.join(self.dir, "index.m3u8")
        try:
            stat = os.stat(path)
            key = (path, stat.st_mtime_ns, stat.st_size)
            if self.snapshot[0] != key:
                with open(path, encoding="utf8") as f:
                    times = re.findall(r"#EXTINF:([0-9.]+)", f.read())
                self.snapshot = (key, len(times), sum(map(float, times)))
            return self.snapshot[1:]
        except (OSError, ValueError):
            return 0, 0.0

    def have(self):
        return self.metrics()[1]

    def ready(self):
        return self.metrics()[0]

    def finished(self):
        if self.pending:
            return False
        return self.proc is None or self.proc.poll() is not None


IDS = itertools.count(1)
S = Session()
NEXT = None
PREVIOUS = (None, None, 0)
PARKED = None


def discard_parked(expected=None):
    global PARKED
    with PLAY_LOCK:
        if PARKED is not None and (expected is None or expected == PARKED):
            old, _ = PARKED
            PARKED = None
            old.stop()


def event_parts(folder):
    # ffmpeg EVENT: fixed header followed by EXTINF/TS pairs, optionally ENDLIST.
    with open(os.path.join(folder, "index.m3u8"), encoding="utf8") as f:
        return re.split(r"(?=^#EXTINF:)", f.read(), flags=re.M)


def slice_start(session, target):
    if not session.dir or session.item.get("live"):
        return None
    try:
        elapsed = 0.0
        best = None
        for index, part in enumerate(event_parts(session.dir)[1:]):
            if best is None or abs(elapsed - target) < abs(best[0] - target):
                best = (elapsed, index)
            elapsed += float(part.split(",", 1)[0].split(":", 1)[1])
        if 0 <= target < elapsed:
            return best
    except (OSError, ValueError, IndexError):
        pass
    return None


PLAYLIST_OPEN = {}


def sliced_playlist(folder, index, key=None):
    parts = event_parts(folder)
    if index >= len(parts) - 1:
        raise ValueError("missing segment")
    # NetCast WebKit jumps to the live edge when an EVENT playlist has MEDIA-SEQUENCE > 0
    # or already contains many segments on the first fetch. Reveal progressively from segment 0.
    header = re.sub(r"(?m)^#EXT-X-MEDIA-SEQUENCE:\d+", "#EXT-X-MEDIA-SEQUENCE:0", parts[0])
    segs = parts[index + 1:]
    if key is not None:
        with LOCK:
            t0 = PLAYLIST_OPEN.get(key)
            if t0 is None:
                if len(PLAYLIST_OPEN) >= 32:
                    PLAYLIST_OPEN.pop(next(iter(PLAYLIST_OPEN)))
                t0 = PLAYLIST_OPEN[key] = time.monotonic()
        dt = time.monotonic() - t0
        if dt < 2.0:
            limit = 2
        else:
            budget = dt * 1.5 + 30.0
            acc = 0.0
            limit = 0
            for part in segs:
                limit += 1
                try:
                    acc += float(part.split(",", 1)[0].split(":", 1)[1])
                except (ValueError, IndexError):
                    acc += SEG
                if limit >= 2 and acc >= budget:
                    break
        if limit < len(segs):
            segs = segs[:limit]
            segs[-1] = re.sub(r"(?m)^#EXT-X-ENDLIST\r?\n?", "", segs[-1])
    return header + "".join(segs)


def activate(candidate, skip=0, segment=None):
    global S, PREVIOUS, PARKED
    old = S
    PREVIOUS = (old.sid, old.dir, time.monotonic() + 8)
    S = candidate
    push({"c": "load", "sid": S.sid, "skip": skip, "segment": segment})
    if old.ready() and not old.error and not old.item.get("live") and old.height == S.height:
        PARKED = (old, time.monotonic() + (30 if MOBILE else 90))
        timer = threading.Timer(30 if MOBILE else 90, discard_parked, args=(PARKED,))
        timer.daemon = True
        timer.start()
    else:
        old.stop()


def restore_seek(target):
    global PARKED
    if PARKED is None:
        return False
    old, expiry = PARKED
    skip = target - old.offset
    if time.monotonic() >= expiry or old.error or skip < 0:
        return False
    start = slice_start(old, skip)
    if start is None:
        return False
    PARKED = None
    activate(old, *start)
    return True


def cancel_seek():
    global NEXT
    if NEXT:
        NEXT.stop()
        NEXT = None


def switch_when_ready(candidate):
    global S, NEXT, PREVIOUS
    while True:
        time.sleep(0.1)
        with PLAY_LOCK:
            if NEXT is not candidate:
                return
            if candidate.ready():
                NEXT = None
                activate(candidate)
                return
            if candidate.error:
                cancel_seek()
                push({"c": "seekFailed"})
                return


def stage_seek(target, limit):
    global NEXT
    candidate = Session()
    candidate.limit = limit
    discard_parked()
    candidate.start(S.item["url"], target)
    NEXT = candidate
    threading.Thread(target=switch_when_ready, args=(candidate,), daemon=True).start()


# ---------------------------------------------------------------- komut kuyrugu
CMDS = []  # (seq, dict)
SEQ = [0]
TV = {"pos": 0, "paused": False, "screen": "home", "seen": 0, "subs": True}


def push(c):
    with LOCK:
        SEQ[0] += 1
        CMDS.append((SEQ[0], c))
        del CMDS[:-50]
        COMMAND.notify_all()


def state():
    current = S
    it = current.item or {}
    ready, buffered = current.metrics()
    return {"longPoll": True, "mobile": MOBILE, "sid": current.sid, "item": it, "offset": current.offset, "ready": ready, "buffered": buffered, "height": current.height, "seeking": NEXT is not None, "phase": current.phase(ready), "done": current.finished(),
            "error": current.error, "seg": SEG, "hasSubs": bool(current.subs), "tv": TV,
            "tvOnline": time.time() - TV["seen"] < 5}


def play(url, offset=None):
    with WARM:
        PENDING.clear()
    if offset is None:
        old = next((x for x in STORE["history"] if x.get("url") == url), None)
        offset = old["pos"] if old and old.get("pos", 0) > 30 and old["pos"] < (old.get("duration") or 1e9) - 30 else 0
    with PLAY_LOCK:
        cancel_seek()
        discard_parked()
        S.limit = MAXH
        sid = S.start(url, offset)
        push({"c": "load", "sid": sid})
    return sid


def warm_worker():
    while True:
        with WARM:
            WARM.wait_for(lambda: bool(PENDING))
            url = PENDING.pop(0)
        if NEXT or S.resolving or (S.active and not S.finished() and S.have() - TV["pos"] < 20):
            continue
        try:
            resolve(url)
        except Exception:
            pass  # Normal play remains available if a speculative request failed.


def search(q):
    q = q.strip()[:180]
    if not q:
        return []
    key = q.casefold()
    with LOOKUP:
        cached = SEARCH_CACHE.get(key)
    if cached and time.monotonic() - cached[0] < 300:
        items = cached[1]
    else:
        items = _search(q)
        with LOOKUP:
            if len(SEARCH_CACHE) >= 16:
                SEARCH_CACHE.pop(next(iter(SEARCH_CACHE)))
            SEARCH_CACHE[key] = (time.monotonic(), items)
    with WARM:
        PENDING[:] = [x["url"] for x in items[:1 if MOBILE else 2]]
        WARM.notify()
    return items


def _search(q):
    if yt_dlp is None:
        raise RuntimeError("yt-dlp kurulu degil")
    opts = {"quiet": True, "no_warnings": True, "extract_flat": True, "skip_download": True}
    with yt_dlp.YoutubeDL(opts) as y:
        r = y.extract_info("ytsearch15:" + q, download=False)
    out = []
    for e in r.get("entries") or []:
        vid = e.get("id")
        if not vid:
            continue
        thumbs = e.get("thumbnails") or []
        out.append({"url": "https://www.youtube.com/watch?v=" + vid, "title": e.get("title") or "",
                    "duration": int(e.get("duration") or 0), "channel": e.get("channel") or e.get("uploader") or "",
                    "thumb": "https://i.ytimg.com/vi/%s/mqdefault.jpg" % vid if not thumbs else thumbs[0].get("url", "")})
    return out


URLRX = re.compile(r"https?://\S+")
APK_PATH = os.path.normpath(os.path.join(HERE, "..", "phoneapp", "AfterGlow-Kumanda.apk"))
GRADLE_PATH = os.path.normpath(os.path.join(HERE, "..", "phoneapp", "build.gradle"))


def apk_info():
    if not os.path.isfile(APK_PATH):
        return None
    vc, vn = 0, ""
    try:
        g = open(GRADLE_PATH, encoding="utf-8").read()
        m1 = re.search(r"versionCode\s+(\d+)", g)
        m2 = re.search(r"versionName\s+['\"]([^'\"]+)['\"]", g)
        if m1:
            vc = int(m1.group(1))
        if m2:
            vn = m2.group(1)
    except OSError:
        pass
    return {"versionCode": vc, "versionName": vn, "size": os.path.getsize(APK_PATH),
            "url": "/apk/AfterGlow-Kumanda.apk"}


def clean_url(s):
    m = URLRX.search(s or "")
    return m.group(0).rstrip(").,") if m else ""


# ---------------------------------------------------------------- HTTP
MIME = {".html": "text/html; charset=utf-8", ".js": "application/javascript; charset=utf-8",
        ".css": "text/css; charset=utf-8", ".png": "image/png", ".m3u8": "application/vnd.apple.mpegurl",
        ".ts": "video/mp2t", ".json": "application/json; charset=utf-8", ".svg": "image/svg+xml"}


class H(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def send(self, code, body, ctype="application/json; charset=utf-8", extra=None):
        if isinstance(body, (dict, list)):
            body = json.dumps(body, ensure_ascii=False)
        if isinstance(body, str):
            body = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Cache-Control", "no-store")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def file(self, path):
        ext = os.path.splitext(path)[1].lower()
        try:
            with open(path, "rb") as f:
                data = f.read()
        except OSError:
            return self.send(404, {"err": "yok"})
        self.send(200, data, MIME.get(ext, "application/octet-stream"))

    def body(self):
        try:
            n = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            n = 0
        if n < 0 or n > MAX_BODY:
            raise ValueError("istek cok buyuk")
        raw = self.rfile.read(n) if n else b""
        ct = self.headers.get("Content-Type", "")
        txt = raw.decode("utf-8", "replace")
        if "json" in ct:
            try:
                return json.loads(txt or "{}")
            except ValueError:
                return {}
        if "form" in ct:
            return {k: v[0] for k, v in urllib.parse.parse_qs(txt).items()}
        return {"url": txt}

    def do_OPTIONS(self):
        self.send(204, b"", extra={"Access-Control-Allow-Methods": "GET, POST, OPTIONS",
                                   "Access-Control-Allow-Headers": "Content-Type"})

    def do_HEAD(self):
        pth = urllib.parse.urlparse(self.path).path
        if pth.startswith("/api/") or pth == "/open":
            return self.send(405, b"")
        self.do_GET()

    def do_GET(self):
        u = urllib.parse.urlparse(self.path)
        p = u.path
        q = {k: v[0] for k, v in urllib.parse.parse_qs(u.query).items()}
        if p in ("/", "/phone"):
            return self.file(os.path.join(WEB, "phone.html"))
        if p == "/tv":
            return self.file(os.path.join(WEB, "tv.html"))
        if p.startswith("/web/"):
            name = p[len("/web/"):]
            if name not in WEB_FILES:
                return self.send(404, {"err": "yok"})
            return self.file(os.path.join(WEB, name))
        if p == "/open":
            # "url=" unutulsa da (open?urlhttps...) sorgunun tamamindan linki bul
            return self._open(q.get("url") or q.get("text") or urllib.parse.unquote(u.query))
        if p == "/api/apk":
            info = apk_info()
            return self.send(200, info) if info else self.send(404, {"err": "apk yok"})
        if p == "/apk/AfterGlow-Kumanda.apk":
            info = apk_info()
            if not info:
                return self.send(404, {"err": "apk yok"})
            try:
                with open(APK_PATH, "rb") as f:
                    data = f.read()
            except OSError:
                return self.send(404, {"err": "apk yok"})
            return self.send(200, data, "application/vnd.android.package-archive",
                             {"Content-Disposition": 'attachment; filename="AfterGlow-Kumanda.apk"'})
        if p == "/api/ping":
            return self.send(200, {"ok": 1, "name": "afterglow-hub", "ip": lan_ip()})
        if p == "/api/state":
            return self.send(200, state())
        if p == "/api/poll":
            # TV her saniye cagirir: durumunu bildirir, yeni komutlari alir.
            since = int(q.get("since", "0") or 0)
            TV["seen"] = time.time()
            TV["screen"] = q.get("screen", TV["screen"])
            TV["paused"] = q.get("paused") == "1"
            TV["subs"] = q.get("subs", "1") == "1"
            try:
                TV["pos"] = float(q.get("pos") or 0)
            except ValueError:
                TV["pos"] = 0
            if S.item and TV["screen"] == "player" and q.get("sid") == str(S.sid):
                now = time.time()
                if now - TV.get("saved", 0) > 10:
                    TV["saved"] = now
                    set_pos(S.item["url"], int(S.offset + TV["pos"]))
            with COMMAND:
                if q.get("wait") == "1" and since == SEQ[0]:
                    COMMAND.wait_for(lambda: since != SEQ[0], timeout=0.9)
                cmds = [dict(c, seq=s) for s, c in CMDS if s > since]
                seq = SEQ[0]
            return self.send(200, {"seq": seq, "cmds": cmds, "state": state()})
        if p == "/api/subs":
            return self.send(200, {"sid": S.sid, "offset": S.offset, "cues": S.subs})
        if p == "/api/history":
            return self.send(200, STORE["history"])
        if p == "/api/search":
            try:
                return self.send(200, search(q.get("q", "")))
            except Exception as e:
                return self.send(500, {"err": str(e)})
        m = re.match(r"^/hls/(\d+)/([\w.]+)$", p)
        if m:
            current = S
            previous, folder, expiry = PREVIOUS
            if int(m.group(1)) == current.sid:
                folder = current.dir
            elif int(m.group(1)) != previous or time.monotonic() > expiry:
                folder = None
            cut = re.fullmatch(r"from(\d{1,9})_\d+\.m3u8", m.group(2))
            if folder and cut:
                try:
                    playlist = sliced_playlist(folder, int(cut[1]), key=(int(m.group(1)), m.group(2)))
                except (OSError, ValueError):
                    return self.send(404, {"err": "yok"})
                return self.send(200, playlist, MIME[".m3u8"])
            if folder and m.group(2) == "index.m3u8" and not (current.item or {}).get("live"):
                try:
                    playlist = sliced_playlist(folder, 0, key=(int(m.group(1)), "index.m3u8"))
                except (OSError, ValueError):
                    return self.send(404, {"err": "yok"})
                return self.send(200, playlist, MIME[".m3u8"])
            if not folder or not HLS_NAME.match(m.group(2)):
                return self.send(404, {"err": "eski"})
            return self.file(os.path.join(folder, m.group(2)))
        self.send(404, {"err": "yok"})

    def do_POST(self):
        p = urllib.parse.urlparse(self.path).path
        try:
            b = self.body()
        except ValueError as e:
            self.close_connection = True
            return self.send(413, {"err": str(e)})
        try:
            if p == "/api/play":
                url = clean_url(b.get("url", ""))
                if not url:
                    return self.send(400, {"err": "link bulunamadi"})
                sid = play(url, b.get("offset"))
                return self.send(200, {"ok": 1, "sid": sid, "title": S.item["title"]})
            if p == "/api/cmd":
                c = b.get("c")
                if c == "lower":
                    with PLAY_LOCK:
                        if S.item and S.height > 720 and int(b.get("sid", -1)) == S.sid:
                            cancel_seek()
                            stage_seek(max(0, float(b.get("t", 0))), 720)
                    return self.send(200, {"ok": 1})
                if c == "seekto":
                    return self._seekto(float(b.get("t", 0)))
                if c == "seek":
                    with PLAY_LOCK:
                        cur = NEXT.offset if NEXT else S.offset + float(TV.get("pos") or 0)
                        return self._seekto(cur + float(b.get("d", 0)))
                if c in ("pause", "resume", "toggle", "stop", "subs", "home"):
                    with PLAY_LOCK:
                        if c in ("stop", "home"):
                            cancel_seek()
                            discard_parked()
                        if c == "stop":
                            S.stop()
                        push({"c": c})
                    return self.send(200, {"ok": 1})
                return self.send(400, {"err": "bilinmeyen komut"})
        except Exception as e:
            log("hata:", e)
            return self.send(500, {"err": str(e)[:300]})
        self.send(404, {"err": "yok"})

    def _open(self, text):
        """Android paylasim uygulamalari icin tek GET ile oynat."""
        url = clean_url(text)
        if not url:
            ok, msg = False, "Link bulunamadi"
        else:
            try:
                play(url)
                ok, msg = True, S.item["title"]
            except Exception as e:  # noqa
                log("hata:", e)
                ok, msg = False, str(e)[:300]
        e = lambda x: x.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        page = ('<!DOCTYPE html><html lang="tr"><head><meta charset="utf-8">'
                '<meta name="viewport" content="width=device-width,initial-scale=1">'
                '<title>AfterGlow</title><style>body{margin:0;padding:32px 20px;background:#14101f;color:#fff;'
                'font:17px system-ui,-apple-system,Roboto,Arial,sans-serif}h1{font-size:22px;color:%s}'
                'a{color:#ffb35c}</style></head><body><h1>%s</h1><p>%s</p><p><a href="/">Kumandaya git</a></p>'
                '</body></html>') % ("#ffb35c" if ok else "#ff7a7a",
                                     "TV'de açılıyor" if ok else "Açılamadı", e(msg))
        return self.send(200 if ok else 400, page, "text/html; charset=utf-8")

    def _seekto(self, t):
        t = max(0.0, t)
        if S.item and S.item.get("duration"):
            t = min(t, max(0, S.item["duration"] - 1))
        if not S.item:
            return self.send(400, {"err": "oynayan yok"})
        with PLAY_LOCK:
            cancel_seek()
            start = slice_start(S, t - S.offset)
            if start is not None:
                push({"c": "seek", "sid": S.sid, "skip": start[0], "segment": start[1]})
            elif not restore_seek(t):
                stage_seek(t, S.limit)
        return self.send(200, {"ok": 1})


def main():
    os.makedirs(WORK, exist_ok=True)
    threading.Thread(target=warm_worker, daemon=True).start()
    if yt_dlp is None:
        log("UYARI: yt-dlp yok. kurulum.bat calistir.")
    if not shutil.which(FFMPEG) and not os.path.exists(FFMPEG):
        log("UYARI: ffmpeg bulunamadi. kurulum.bat calistir.")
    class Srv(ThreadingHTTPServer):
        daemon_threads = True

        def handle_error(self, request, client_address):
            e = sys.exc_info()[1]
            if isinstance(e, (ConnectionError, TimeoutError)):
                return  # telefon/TV baglantiyi kesti, sorun degil
            super().handle_error(request, client_address)

    srv = Srv(("0.0.0.0", PORT), H)
    ip = lan_ip()
    log("AfterGlow Hub hazir.")
    log("Telefon: http://%s:%d" % (ip, PORT))
    log("TV adresi (LG uygulamasina girilecek): %s" % ip)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        with PLAY_LOCK:
            cancel_seek()
            discard_parked()
            S.stop()


if __name__ == "__main__":
    main()
