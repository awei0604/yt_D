import json
import mimetypes
import os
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
import uuid
import webbrowser
import zipfile
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

IS_FROZEN = getattr(sys, "frozen", False)
APP_DIR = Path(sys.executable).resolve().parent if IS_FROZEN else Path(__file__).resolve().parent
RESOURCE_DIR = Path(getattr(sys, "_MEIPASS", APP_DIR)) if IS_FROZEN else APP_DIR
STATIC_DIR = RESOURCE_DIR / "static"
BIN_DIR = APP_DIR / "bin"
HISTORY_FILE = APP_DIR / "history.json"

DEFAULT_PORT = 8765
CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)

APP_VERSION = "1.1.0"
GITHUB_REPO = "awei0604/yt_D"

UPDATABLE_TOP_FILES = {"main.py", "start.bat", "README.md"}
UPDATABLE_TOP_DIRS = {"static", "LICENSES"}

YTDLP_OFFICIAL_URL = "https://github.com/yt-dlp/yt-dlp/releases/latest/download/yt-dlp.exe"
FFMPEG_LGPL_OFFICIAL_URL = (
    "https://github.com/BtbN/FFmpeg-Builds/releases/download/latest/"
    "ffmpeg-master-latest-win64-lgpl.zip"
)

ANSI_RE = re.compile(r"\x1b\[[0-9;]*[a-zA-Z]")
INVALID_FILENAME_RE = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
WINDOWS_RESERVED_NAMES = {
    "CON", "PRN", "AUX", "NUL",
    "COM1", "COM2", "COM3", "COM4", "COM5", "COM6", "COM7", "COM8", "COM9",
    "LPT1", "LPT2", "LPT3", "LPT4", "LPT5", "LPT6", "LPT7", "LPT8", "LPT9",
}
VIDEO_ID_RE = re.compile(r"^[\w-]{11}$")
PLAYLIST_ID_RE = re.compile(r"^[\w-]{10,}$")
SUB_LANG_RE = re.compile(r"^[a-zA-Z0-9_-]{2,20}$")
TIME_MMSS_RE = re.compile(r"^(\d{1,3}):([0-5]\d)$")
TIME_HHMMSS_RE = re.compile(r"^(\d{1,2}):([0-5]\d):([0-5]\d)$")

SUB_LANG_LABELS = {
    "zh-Hant": "繁體中文",
    "zh-TW": "繁體中文 (台灣)",
    "zh-HK": "繁體中文 (香港)",
    "zh-Hans": "簡體中文",
    "zh-CN": "簡體中文",
    "zh": "中文",
    "en": "英文",
    "en-US": "英文 (美式)",
    "en-GB": "英文 (英式)",
    "en-orig": "英文 (原音)",
    "ja": "日文",
    "ja-orig": "日文 (原音)",
    "ko": "韓文",
    "ko-orig": "韓文 (原音)",
    "fr": "法文",
    "de": "德文",
    "es": "西班牙文",
    "pt": "葡萄牙文",
    "ru": "俄文",
    "vi": "越南文",
    "th": "泰文",
    "id": "印尼文",
}

COMMON_AUTO_SUB_LANGS = [
    "zh-Hant", "zh-TW", "zh-HK", "zh-Hans", "zh-CN", "zh",
    "en", "en-orig", "ja", "ja-orig", "ko", "ko-orig",
    "fr", "de", "es", "vi", "th", "id",
]

VALID_YT_HOSTS = {
    "youtube.com",
    "www.youtube.com",
    "m.youtube.com",
    "music.youtube.com",
    "youtu.be",
    "www.youtu.be",
}

MAX_HISTORY_ITEMS = 30
MAX_TASKS_KEEP = 50


def strip_ansi(text: str) -> str:
    return ANSI_RE.sub("", text or "").strip()


def decode_subprocess_bytes(raw: bytes) -> str:
    if not raw:
        return ""
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        for enc in ("cp950", "mbcs", "gbk"):
            try:
                return raw.decode(enc)
            except (UnicodeDecodeError, LookupError):
                continue
        return raw.decode("utf-8", errors="replace")


def utf8_env() -> dict[str, str]:
    env = dict(os.environ)
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    return env


def extract_available_subtitles(info: dict) -> list[dict]:
    results: list[dict] = []
    seen: set[str] = set()

    def _label_for(code: str, entries: list) -> str:
        if code in SUB_LANG_LABELS:
            return SUB_LANG_LABELS[code]
        if isinstance(entries, list):
            for item in entries:
                if isinstance(item, dict) and item.get("name"):
                    return str(item["name"])
        return code

    def _is_translated_track(entries: list) -> bool:
        if not isinstance(entries, list) or not entries:
            return True
        for item in entries:
            if isinstance(item, dict):
                u = str(item.get("url") or "")
                if u and "tlang=" not in u:
                    return False
        return True

    manual = info.get("subtitles") or {}
    if isinstance(manual, dict):
        for code, entries in manual.items():
            if code == "live_chat" or not SUB_LANG_RE.match(code) or code in seen:
                continue
            seen.add(code)
            results.append({
                "code": code,
                "label": _label_for(code, entries),
                "auto": False,
            })

    auto = info.get("automatic_captions") or {}
    if isinstance(auto, dict):
        orig_lang = str(info.get("language") or "").strip()
        priority_codes: list[str] = []
        if orig_lang:
            priority_codes.extend([f"{orig_lang}-orig", orig_lang])
        priority_codes.extend(COMMON_AUTO_SUB_LANGS)

        ordered_codes = [c for c in priority_codes if c in auto] + [
            c for c in sorted(auto.keys()) if c not in priority_codes
        ]

        for code in ordered_codes:
            if code == "live_chat" or not SUB_LANG_RE.match(code) or code in seen:
                continue
            entries = auto.get(code) or []
            if _is_translated_track(entries):
                continue
            seen.add(code)
            results.append({
                "code": code,
                "label": _label_for(code, entries),
                "auto": True,
            })

    return results


def sanitize_filename(name: str) -> str:
    cleaned = INVALID_FILENAME_RE.sub("_", (name or "").strip())
    cleaned = re.sub(r"\s+", " ", cleaned).strip(" .")
    if len(cleaned) > 180:
        cleaned = cleaned[:180].rstrip(" .")
    if cleaned.upper() in WINDOWS_RESERVED_NAMES:
        cleaned = f"_{cleaned}"
    return cleaned


def escape_ytdlp_template(text: str) -> str:
    return text.replace("%", "%%")


def suggest_unique_filename(out_dir: str, base_name: str, ext: str, check_folder: bool = False) -> str:
    candidate = base_name
    idx = 1
    while os.path.exists(os.path.join(out_dir, f"{candidate}.{ext}")) or (
        check_folder and os.path.exists(os.path.join(out_dir, candidate))
    ):
        candidate = f"{base_name} ({idx})"
        idx += 1
    return candidate


def download_best_thumbnail(video_id: str, dest_path: str) -> bool:
    if not VIDEO_ID_RE.match(video_id or ""):
        return False
    candidate_urls = [
        f"https://i.ytimg.com/vi/{video_id}/maxresdefault.jpg",
        f"https://i.ytimg.com/vi/{video_id}/sddefault.jpg",
        f"https://i.ytimg.com/vi/{video_id}/hqdefault.jpg",
    ]
    for t_url in candidate_urls:
        try:
            req = urllib.request.Request(t_url, headers={"User-Agent": f"YT-Downloader/{APP_VERSION}"})
            with urllib.request.urlopen(req, timeout=10) as resp:
                if resp.status == 200:
                    data = resp.read()
                    if len(data) > 1000:
                        with open(dest_path, "wb") as f:
                            f.write(data)
                        return True
        except Exception:
            continue
    return False


def compare_versions(latest: str, current: str) -> bool:
    def _to_tuple(v: str) -> tuple[int, ...]:
        nums = re.findall(r"\d+", v or "")
        return tuple(int(n) for n in nums) if nums else (0,)

    return _to_tuple(latest) > _to_tuple(current)


def parse_youtube_url(raw_url: str) -> dict:
    url = (raw_url or "").strip()
    if not url:
        return {"valid": False, "normalized": "", "video_id": "", "playlist_id": "", "is_playlist_only": False}

    candidate = url if re.match(r"^https?://", url, re.IGNORECASE) else "https://" + url
    try:
        parsed = urllib.parse.urlparse(candidate)
    except ValueError:
        return {"valid": False, "normalized": "", "video_id": "", "playlist_id": "", "is_playlist_only": False}

    host = (parsed.hostname or "").lower()
    if host not in VALID_YT_HOSTS:
        return {"valid": False, "normalized": "", "video_id": "", "playlist_id": "", "is_playlist_only": False}

    path_parts = [p for p in parsed.path.split("/") if p]
    qs = urllib.parse.parse_qs(parsed.query)
    video_id = ""
    playlist_id = ""

    list_vals = qs.get("list", [])
    if list_vals and PLAYLIST_ID_RE.match(list_vals[0]):
        playlist_id = list_vals[0]

    if host in {"youtu.be", "www.youtu.be"}:
        if path_parts and VIDEO_ID_RE.match(path_parts[0]):
            video_id = path_parts[0]
    else:
        if path_parts and path_parts[0] == "watch":
            v_list = qs.get("v", [])
            if v_list and VIDEO_ID_RE.match(v_list[0]):
                video_id = v_list[0]
        elif path_parts and path_parts[0] == "playlist" and playlist_id:
            return {
                "valid": True,
                "normalized": f"https://www.youtube.com/playlist?list={playlist_id}",
                "video_id": "",
                "playlist_id": playlist_id,
                "is_playlist_only": True,
            }
        elif len(path_parts) >= 2 and path_parts[0] in {"shorts", "embed", "live"}:
            if VIDEO_ID_RE.match(path_parts[1]):
                video_id = path_parts[1]

    if not video_id:
        return {"valid": False, "normalized": "", "video_id": "", "playlist_id": "", "is_playlist_only": False}

    return {
        "valid": True,
        "normalized": f"https://www.youtube.com/watch?v={video_id}",
        "video_id": video_id,
        "playlist_id": playlist_id,
        "is_playlist_only": False,
    }


def normalize_and_validate_youtube_url(raw_url: str) -> tuple[bool, str, str]:
    info = parse_youtube_url(raw_url)
    if not info["valid"] or info["is_playlist_only"]:
        return False, "", ""
    return True, info["normalized"], info["video_id"]


def parse_time_to_seconds(t: str) -> int | None:
    t = (t or "").strip()
    m = TIME_HHMMSS_RE.match(t)
    if m:
        return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + int(m.group(3))
    m = TIME_MMSS_RE.match(t)
    if m:
        return int(m.group(1)) * 60 + int(m.group(2))
    return None


def format_seconds_tag(seconds: int) -> str:
    h, rem = divmod(int(seconds), 3600)
    m, s = divmod(rem, 60)
    if h > 0:
        return f"{h:02d}-{m:02d}-{s:02d}"
    return f"{m:02d}-{s:02d}"


def format_seconds_hms(seconds: int) -> str:
    h, rem = divmod(int(seconds), 3600)
    m, s = divmod(rem, 60)
    return f"{h:02d}:{m:02d}:{s:02d}"


def find_ytdlp_exe() -> str | None:
    local_exe = BIN_DIR / ("yt-dlp.exe" if sys.platform == "win32" else "yt-dlp")
    if local_exe.is_file():
        return str(local_exe)
    return shutil.which("yt-dlp")


def find_ffmpeg_exe() -> str | None:
    local_exe = BIN_DIR / ("ffmpeg.exe" if sys.platform == "win32" else "ffmpeg")
    if local_exe.is_file():
        return str(local_exe)
    return shutil.which("ffmpeg")


def get_ytdlp_version() -> str | None:
    exe = find_ytdlp_exe()
    if not exe:
        return None
    try:
        res = subprocess.run(
            [exe, "--version"],
            capture_output=True,
            text=True,
            timeout=10,
            creationflags=CREATE_NO_WINDOW,
        )
        if res.returncode == 0:
            return res.stdout.strip().splitlines()[0].strip()
    except Exception:
        pass
    return None


class HistoryStore:
    def __init__(self, path: Path):
        self._path = path
        self._lock = threading.Lock()

    def _load_unlocked(self) -> list[dict]:
        if not self._path.is_file():
            return []
        try:
            data = json.loads(self._path.read_text(encoding="utf-8"))
            return data if isinstance(data, list) else []
        except Exception:
            return []

    def _save_unlocked(self, items: list[dict]):
        try:
            self._path.write_text(
                json.dumps(items[:MAX_HISTORY_ITEMS], ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
        except Exception:
            pass

    def list_items(self) -> list[dict]:
        with self._lock:
            items = self._load_unlocked()
            for item in items:
                fp = item.get("filepath", "")
                item["file_exists"] = bool(fp and os.path.isfile(fp))
            return items

    def add_item(self, entry: dict):
        with self._lock:
            items = self._load_unlocked()
            items.insert(0, entry)
            self._save_unlocked(items)

    def clear(self):
        with self._lock:
            self._save_unlocked([])


history_store = HistoryStore(HISTORY_FILE)


class ToolInstaller:
    def __init__(self):
        self._lock = threading.Lock()
        self._state = {
            "status": "idle",
            "phase": "",
            "percent": 0.0,
            "error": "",
        }

    def get_state(self) -> dict:
        with self._lock:
            return dict(self._state)

    def _update(self, **kwargs):
        with self._lock:
            self._state.update(kwargs)

    def start_install(self, install_ytdlp: bool, install_ffmpeg: bool) -> bool:
        with self._lock:
            if self._state["status"] == "running":
                return False
            self._state = {
                "status": "running",
                "phase": "準備從官方來源下載元件...",
                "percent": 0.0,
                "error": "",
            }
        threading.Thread(
            target=self._worker,
            args=(install_ytdlp, install_ffmpeg),
            daemon=True,
        ).start()
        return True

    def _download_file(self, url: str, dest: Path, label: str, base_pct: float, span_pct: float):
        req = urllib.request.Request(url, headers={"User-Agent": f"YT-Downloader/{APP_VERSION}"})
        with urllib.request.urlopen(req, timeout=30) as resp:
            total = int(resp.headers.get("Content-Length") or 0)
            downloaded = 0
            chunk_size = 128 * 1024
            with open(dest, "wb") as f:
                while True:
                    chunk = resp.read(chunk_size)
                    if not chunk:
                        break
                    f.write(chunk)
                    downloaded += len(chunk)
                    if total > 0:
                        pct = base_pct + (downloaded / total) * span_pct
                        mb_done = downloaded / (1024 * 1024)
                        mb_tot = total / (1024 * 1024)
                        self._update(
                            phase=f"{label} ({mb_done:.1f} / {mb_tot:.1f} MB)",
                            percent=round(min(99.0, pct), 1),
                        )

    def _worker(self, install_ytdlp: bool, install_ffmpeg: bool):
        try:
            BIN_DIR.mkdir(parents=True, exist_ok=True)
            steps_total = (1 if install_ytdlp else 0) + (1 if install_ffmpeg else 0)
            if steps_total == 0:
                self._update(status="done", phase="所需元件皆已就緒", percent=100.0)
                return

            if install_ytdlp:
                span = 30.0 if install_ffmpeg else 95.0
                self._update(phase="正在從官方 GitHub 下載 yt-dlp.exe...", percent=2.0)
                tmp_exe = BIN_DIR / "yt-dlp.exe.tmp"
                self._download_file(YTDLP_OFFICIAL_URL, tmp_exe, "下載 yt-dlp.exe", 2.0, span)
                target_exe = BIN_DIR / "yt-dlp.exe"
                tmp_exe.replace(target_exe)

            if install_ffmpeg:
                base = 35.0 if install_ytdlp else 2.0
                span = 55.0 if install_ytdlp else 85.0
                self._update(phase="正在從官方來源下載 FFmpeg (LGPL 版)...", percent=base)
                with tempfile.TemporaryDirectory() as tmpdir:
                    zip_path = Path(tmpdir) / "ffmpeg.zip"
                    self._download_file(FFMPEG_LGPL_OFFICIAL_URL, zip_path, "下載 FFmpeg (LGPL)", base, span)
                    self._update(phase="正在解壓縮 ffmpeg.exe 與 ffprobe.exe...", percent=92.0)
                    with zipfile.ZipFile(zip_path, "r") as zf:
                        for member in zf.namelist():
                            name = os.path.basename(member).lower()
                            if name in {"ffmpeg.exe", "ffprobe.exe"}:
                                with zf.open(member) as src, open(BIN_DIR / name, "wb") as dst:
                                    shutil.copyfileobj(src, dst)

            self._update(status="done", phase="元件下載完成，已可開始使用！", percent=100.0)
        except Exception as e:
            err_msg = str(e)
            self._update(status="error", phase="元件下載失敗", error=err_msg)


tool_installer = ToolInstaller()


def cleanup_temp_files(out_dir: str, existing_files: set[str]):
    try:
        for name in os.listdir(out_dir):
            if name in existing_files:
                continue
            lower = name.lower()
            if lower.endswith(".part") or lower.endswith(".ytdl") or ".part-frag" in lower or ".temp." in lower:
                try:
                    os.remove(os.path.join(out_dir, name))
                except OSError:
                    pass
    except OSError:
        pass


class DownloadManager:
    def __init__(self):
        self._lock = threading.Lock()
        self._tasks: dict[str, dict] = {}
        self._procs: dict[str, subprocess.Popen] = {}
        self._cancelled: set[str] = set()

    def get_task(self, task_id: str) -> dict | None:
        with self._lock:
            task = self._tasks.get(task_id)
            return dict(task) if task else None

    def _prune_old_tasks_unlocked(self):
        if len(self._tasks) <= MAX_TASKS_KEEP:
            return
        finished_ids = [
            tid for tid, t in self._tasks.items()
            if t["status"] in {"done", "cancelled", "error"}
        ]
        for tid in finished_ids[: max(0, len(self._tasks) - MAX_TASKS_KEEP)]:
            self._tasks.pop(tid, None)
            self._cancelled.discard(tid)

    def cancel_task(self, task_id: str) -> bool:
        with self._lock:
            if task_id not in self._tasks:
                return False
            self._cancelled.add(task_id)
            proc = self._procs.get(task_id)
            if self._tasks[task_id]["status"] in {"queued", "downloading", "processing"}:
                self._tasks[task_id]["phase"] = "正在取消下載..."

        if proc and proc.poll() is None:
            try:
                if sys.platform == "win32":
                    subprocess.run(
                        ["taskkill", "/F", "/T", "/PID", str(proc.pid)],
                        capture_output=True,
                        creationflags=CREATE_NO_WINDOW,
                    )
                else:
                    proc.terminate()
            except Exception:
                pass
        return True

    def _update(self, task_id: str, **kwargs):
        with self._lock:
            if task_id in self._tasks:
                self._tasks[task_id].update(kwargs)

    def start_download(
        self,
        url: str,
        mode: str,
        start_s: int | None,
        end_s: int | None,
        fmt: str,
        quality: str,
        out_dir: str,
        custom_filename: str = "",
        overwrite: bool = False,
        subtitles: dict | None = None,
        download_thumbnail: bool = False,
    ) -> str:
        task_id = uuid.uuid4().hex[:12]
        with self._lock:
            self._prune_old_tasks_unlocked()
            self._tasks[task_id] = {
                "task_id": task_id,
                "status": "queued",
                "phase": "準備下載...",
                "percent": 0.0,
                "indeterminate": mode == "segment",
                "speed": "",
                "eta": "",
                "output_dir": out_dir,
                "filename": "",
                "filepath": "",
                "error": "",
            }

        threading.Thread(
            target=self._worker,
            args=(
                task_id,
                url,
                mode,
                start_s,
                end_s,
                fmt,
                quality,
                out_dir,
                custom_filename,
                overwrite,
                subtitles or {},
                download_thumbnail,
            ),
            daemon=True,
        ).start()
        return task_id

    def _worker(
        self,
        task_id: str,
        url: str,
        mode: str,
        start_s: int | None,
        end_s: int | None,
        fmt: str,
        quality: str,
        out_dir: str,
        custom_filename: str,
        overwrite: bool,
        subtitles: dict,
        download_thumbnail: bool,
    ):
        existing_before: set[str] = set()
        work_dir = out_dir
        created_subfolder = False
        try:
            ytdlp_exe = find_ytdlp_exe()
            if not ytdlp_exe:
                raise RuntimeError("找不到 yt-dlp 元件，請先在「環境與更新」一鍵下載。")

            ffmpeg_exe = find_ffmpeg_exe()
            if not ffmpeg_exe:
                raise RuntimeError("找不到 ffmpeg 元件，無法合併影像與音訊或轉檔，請先在右上角「環境與更新」一鍵下載。")

            os.makedirs(out_dir, exist_ok=True)
            info_u = parse_youtube_url(url)
            video_id = info_u.get("video_id", "")

            safe_custom = sanitize_filename(custom_filename)
            if safe_custom and safe_custom.lower().endswith(f".{fmt}"):
                safe_custom = safe_custom[: -(len(fmt) + 1)].strip(" .")

            if not safe_custom:
                try:
                    t_res = subprocess.run(
                        [ytdlp_exe, "--get-title", "--no-playlist", "--no-warnings", url],
                        capture_output=True,
                        env=utf8_env(),
                        timeout=15,
                        creationflags=CREATE_NO_WINDOW,
                    )
                    if t_res.returncode == 0:
                        fetched_title = sanitize_filename(decode_subprocess_bytes(t_res.stdout).splitlines()[0])
                        if fetched_title:
                            if mode == "segment" and start_s is not None and end_s is not None:
                                tag = f"[{format_seconds_tag(start_s)}_{format_seconds_tag(end_s)}]"
                                safe_custom = sanitize_filename(f"{fetched_title} {tag}")
                            else:
                                safe_custom = fetched_title
                except Exception:
                    pass

            want_multi = bool(subtitles.get("enabled") or download_thumbnail)
            if want_multi and safe_custom:
                work_dir = os.path.join(out_dir, safe_custom)
                created_subfolder = not os.path.exists(work_dir)
                os.makedirs(work_dir, exist_ok=True)

            try:
                existing_before = set(os.listdir(work_dir))
            except OSError:
                existing_before = set()

            if safe_custom:
                escaped_custom = escape_ytdlp_template(safe_custom)
                outtmpl = os.path.join(work_dir, f"{escaped_custom}.%(ext)s")
                expected_filename = f"{safe_custom}.{fmt}"
            elif mode == "segment" and start_s is not None and end_s is not None:
                tag = f"[{format_seconds_tag(start_s)}_{format_seconds_tag(end_s)}]"
                outtmpl = os.path.join(work_dir, f"%(title)s {tag}.%(ext)s")
                expected_filename = ""
            else:
                outtmpl = os.path.join(work_dir, "%(title)s.%(ext)s")
                expected_filename = ""

            cmd = [
                ytdlp_exe,
                "--newline",
                "--no-colors",
                "--no-playlist",
                "--no-warnings",
                "--progress-template",
                "download:PROG|%(progress.status)s|%(progress.downloaded_bytes)s|%(progress.total_bytes)s|%(progress.total_bytes_estimate)s|%(progress._speed_str)s|%(progress._eta_str)s",
                "--print",
                "after_move:FINAL_FILE:%(filepath)s",
                "-o",
                outtmpl,
            ]

            if overwrite:
                cmd.append("--force-overwrites")

            cmd.extend(["--ffmpeg-location", str(Path(ffmpeg_exe).parent)])

            if fmt == "mp4":
                if quality in {"1080", "720", "480", "360"}:
                    fmt_str = (
                        f"bestvideo[vcodec^=avc1][height<={quality}]+bestaudio[ext=m4a]/"
                        f"bestvideo[vcodec!*=av01][height<={quality}]+bestaudio[ext=m4a]/"
                        f"bestvideo[height<={quality}]+bestaudio[ext=m4a]/"
                        f"best[height<={quality}]/best"
                    )
                    sort_str = "vcodec:h264,res,fps,acodec:m4a"
                elif quality in {"1440", "2160"}:
                    fmt_str = (
                        f"bestvideo[vcodec!*=av01][height<={quality}]+bestaudio[ext=m4a]/"
                        f"bestvideo[height<={quality}]+bestaudio[ext=m4a]/"
                        f"bestvideo[height<={quality}]+bestaudio/best"
                    )
                    sort_str = "res,fps,vcodec:h264:vp9,acodec:m4a"
                else:
                    fmt_str = (
                        "bestvideo[vcodec^=avc1]+bestaudio[ext=m4a]/"
                        "bestvideo[vcodec^=avc1]+bestaudio/"
                        "bestvideo[vcodec!*=av01]+bestaudio[ext=m4a]/"
                        "bestvideo+bestaudio[ext=m4a]/best"
                    )
                    sort_str = "vcodec:h264,res,fps,acodec:m4a"
                cmd.extend(["-f", fmt_str, "-S", sort_str, "--merge-output-format", "mp4"])
            else:
                cmd.extend(["-f", "bestaudio/best", "-x", "--audio-format", "mp3", "--audio-quality", "192K"])

            if subtitles.get("enabled"):
                raw_langs = subtitles.get("langs")
                valid_langs: list[str] = []
                if isinstance(raw_langs, list):
                    for code in raw_langs:
                        c = str(code or "").strip()
                        if SUB_LANG_RE.match(c) and c not in valid_langs:
                            valid_langs.append(c)
                if not valid_langs:
                    fallback = str(subtitles.get("lang") or "zh-Hant").strip()
                    for part in fallback.split(","):
                        c = part.strip()
                        if SUB_LANG_RE.match(c) and c not in valid_langs:
                            valid_langs.append(c)
                if valid_langs:
                    has_manual = subtitles.get("has_manual", True)
                    has_auto = subtitles.get("has_auto", False)
                    cmd.append("--ignore-errors")
                    if has_manual:
                        cmd.append("--write-subs")
                    if has_auto:
                        cmd.append("--write-auto-subs")
                    if not has_manual and not has_auto:
                        cmd.append("--write-subs")
                    cmd.extend([
                        "--sub-langs",
                        ",".join(valid_langs),
                        "--convert-subs",
                        "srt",
                    ])

            if mode == "segment" and start_s is not None and end_s is not None:
                section = f"*{format_seconds_hms(start_s)}-{format_seconds_hms(end_s)}"
                cmd.extend(["--download-sections", section, "--force-keyframes-at-cuts"])
                self._update(
                    task_id,
                    status="downloading",
                    phase="正在擷取指定片段（ffmpeg 處理中）...",
                    indeterminate=True,
                )
            else:
                self._update(task_id, status="downloading", phase="正在解析影片串流...")

            cmd.append(url)

            proc = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                env=utf8_env(),
                creationflags=CREATE_NO_WINDOW,
            )
            with self._lock:
                self._procs[task_id] = proc

            expected_streams = 2 if (fmt == "mp4" and mode == "full") else 1
            finished_streams = 0
            final_filepath = os.path.join(work_dir, expected_filename) if expected_filename else ""
            final_filename = expected_filename
            error_lines: list[str] = []
            sub_warning = ""

            assert proc.stdout is not None
            for raw_bytes in proc.stdout:
                line = strip_ansi(decode_subprocess_bytes(raw_bytes))
                if not line:
                    continue

                if line.startswith("FINAL_FILE:"):
                    fp = line[len("FINAL_FILE:"):].strip()
                    if fp:
                        final_filepath = fp
                        if not expected_filename:
                            final_filename = os.path.basename(fp)
                    continue

                if line.startswith("PROG|"):
                    parts = line.split("|")
                    if len(parts) >= 7:
                        st = parts[1]
                        dl_s, tot_s, est_s, spd, eta = parts[2], parts[3], parts[4], parts[5], parts[6]
                        spd = "" if spd in {"NA", "Unknown", "None"} else spd.strip()
                        eta = "" if eta in {"NA", "Unknown", "None"} else eta.strip()

                        if st == "downloading":
                            dl = int(dl_s) if dl_s.isdigit() else 0
                            tot = int(tot_s) if tot_s.isdigit() else (int(est_s) if est_s.isdigit() else 0)
                            if mode == "segment" and tot <= 0:
                                self._update(
                                    task_id,
                                    status="downloading",
                                    phase="正在擷取指定片段...",
                                    indeterminate=True,
                                    speed=spd,
                                    eta=eta,
                                )
                            elif tot > 0:
                                raw_pct = min(100.0, max(0.0, dl / tot * 100.0))
                                if expected_streams == 2:
                                    if finished_streams == 0:
                                        overall = raw_pct * 0.75
                                        phase = "下載影像串流中 (1/2)..."
                                    else:
                                        overall = 75.0 + raw_pct * 0.20
                                        phase = "下載音訊串流中 (2/2)..."
                                else:
                                    overall = raw_pct * 0.95
                                    phase = "下載音訊中..." if fmt == "mp3" else "下載影片中..."
                                self._update(
                                    task_id,
                                    status="downloading",
                                    phase=phase,
                                    percent=round(overall, 1),
                                    indeterminate=False,
                                    speed=spd,
                                    eta=eta,
                                )
                            else:
                                self._update(
                                    task_id,
                                    status="downloading",
                                    phase="下載中...",
                                    indeterminate=True,
                                    speed=spd,
                                    eta=eta,
                                )
                        elif st == "finished":
                            finished_streams += 1
                            if finished_streams < expected_streams:
                                self._update(
                                    task_id,
                                    status="downloading",
                                    phase="影像完成，準備下載音訊 (2/2)...",
                                    percent=75.0,
                                    indeterminate=False,
                                    speed="",
                                    eta="",
                                )
                            else:
                                self._update(
                                    task_id,
                                    status="processing",
                                    phase="正在合併與轉檔處理...",
                                    percent=96.0,
                                    indeterminate=True,
                                    speed="",
                                    eta="",
                                )
                    continue

                if line.startswith("ERROR:"):
                    err_txt = line[len("ERROR:"):].strip()
                    if "subtitles" in err_txt.lower():
                        sub_warning = "部分字幕因 YouTube 請求限制 (HTTP 429) 未能下載"
                    else:
                        error_lines.append(err_txt)

            ret = proc.wait()
            with self._lock:
                self._procs.pop(task_id, None)
                was_cancelled = task_id in self._cancelled

            if was_cancelled:
                time.sleep(0.25)
                cleanup_temp_files(work_dir, existing_before)
                if created_subfolder and work_dir != out_dir:
                    try:
                        if not os.listdir(work_dir):
                            os.rmdir(work_dir)
                    except OSError:
                        pass
                self._update(
                    task_id,
                    status="cancelled",
                    phase="已取消下載",
                    indeterminate=False,
                    speed="",
                    eta="",
                )
                return

            main_file_exists = bool(final_filepath and os.path.isfile(final_filepath))
            if ret != 0 and not main_file_exists:
                msg = error_lines[-1] if error_lines else (sub_warning or f"yt-dlp 執行失敗（錯誤碼 {ret}）")
                raise RuntimeError(msg)

            if download_thumbnail and video_id:
                thumb_base = safe_custom or (os.path.splitext(final_filename)[0] if final_filename else video_id)
                thumb_dest = os.path.join(work_dir, f"{thumb_base}.jpg")
                download_best_thumbnail(video_id, thumb_dest)

            final_out_dir = work_dir
            if work_dir != out_dir:
                try:
                    produced = [name for name in os.listdir(work_dir) if name not in existing_before]
                    if len(produced) == 1 and created_subfolder:
                        only_file = produced[0]
                        src_p = os.path.join(work_dir, only_file)
                        dst_p = os.path.join(out_dir, only_file)
                        if not os.path.exists(dst_p) or overwrite:
                            shutil.move(src_p, dst_p)
                            if not os.listdir(work_dir):
                                os.rmdir(work_dir)
                            final_out_dir = out_dir
                            final_filepath = dst_p
                            final_filename = only_file
                except OSError:
                    pass

            if final_filename and (not final_filepath or not os.path.isfile(final_filepath)):
                candidate_fp = os.path.join(final_out_dir, final_filename)
                if os.path.isfile(candidate_fp):
                    final_filepath = candidate_fp

            history_store.add_item({
                "id": task_id,
                "title": final_filename or url,
                "filename": final_filename,
                "filepath": final_filepath,
                "output_dir": final_out_dir,
                "format": fmt.upper(),
                "quality": quality if fmt == "mp4" else "192k",
                "subtitles": bool(subtitles.get("enabled")),
                "thumbnail": bool(download_thumbnail),
                "url": url,
                "time": datetime.now().strftime("%Y/%m/%d %H:%M"),
            })

            self._update(
                task_id,
                status="done",
                phase="下載完成",
                percent=100.0,
                indeterminate=False,
                speed="",
                eta="",
                output_dir=final_out_dir,
                filename=final_filename,
                filepath=final_filepath,
                warning=sub_warning,
            )

        except Exception as e:
            err_msg = strip_ansi(str(e))
            self._update(
                task_id,
                status="error",
                phase="下載失敗",
                indeterminate=False,
                speed="",
                eta="",
                error=err_msg,
            )


download_manager = DownloadManager()


def open_native_folder_dialog(initial_dir: str) -> str | None:
    if sys.platform == "win32":
        safe_init = initial_dir.replace("'", "''")
        ps_script = (
            "[Console]::OutputEncoding = [System.Text.Encoding]::UTF8; "
            "Add-Type -AssemblyName System.Windows.Forms; "
            "$d = New-Object System.Windows.Forms.FolderBrowserDialog; "
            "$d.Description = '選擇輸出資料夾'; "
            f"$d.SelectedPath = '{safe_init}'; "
            "$d.ShowNewFolderButton = $true; "
            "$f = New-Object System.Windows.Forms.Form; $f.TopMost = $true; "
            "if ($d.ShowDialog($f) -eq [System.Windows.Forms.DialogResult]::OK) { Write-Output $d.SelectedPath }"
        )
        try:
            res = subprocess.run(
                ["powershell", "-NoProfile", "-STA", "-Command", ps_script],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=120,
                creationflags=CREATE_NO_WINDOW,
            )
            chosen = res.stdout.strip()
            return chosen if chosen else None
        except Exception:
            return None
    return None


def fetch_github_latest_release(repo: str) -> dict:
    api_url = f"https://api.github.com/repos/{repo}/releases/latest"
    req = urllib.request.Request(
        api_url,
        headers={
            "User-Agent": f"YT-Downloader/{APP_VERSION}",
            "Accept": "application/vnd.github+json",
        },
    )
    with urllib.request.urlopen(req, timeout=6) as resp:
        return json.loads(resp.read().decode("utf-8"))


def apply_app_update_from_zip(zip_path: Path, target_dir: Path) -> list[str]:
    updated_files: list[str] = []
    target_root = target_dir.resolve()

    with zipfile.ZipFile(zip_path, "r") as zf:
        for info in zf.infolist():
            if info.is_dir():
                continue
            parts = Path(info.filename).parts
            if len(parts) < 2:
                continue
            rel_parts = parts[1:]
            top = rel_parts[0]
            if len(rel_parts) == 1:
                if top not in UPDATABLE_TOP_FILES:
                    continue
            else:
                if top not in UPDATABLE_TOP_DIRS:
                    continue

            dest = (target_root / Path(*rel_parts)).resolve()
            if not str(dest).startswith(str(target_root)):
                continue
            dest.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(info) as src, open(dest, "wb") as dst:
                shutil.copyfileobj(src, dst)
            updated_files.append("/".join(rel_parts))

    return updated_files


def open_path_in_os(path: str, expect_dir: bool = False) -> bool:
    if not path:
        return False
    if expect_dir and not os.path.isdir(path):
        return False
    if not expect_dir and not os.path.isfile(path):
        return False
    try:
        if sys.platform == "win32":
            os.startfile(path)
        elif sys.platform == "darwin":
            subprocess.Popen(["open", path])
        else:
            subprocess.Popen(["xdg-open", path])
        return True
    except Exception:
        return False


class AppHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

    def _send_json(self, status_code: int, payload: dict):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status_code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _read_json_body(self) -> dict:
        length = int(self.headers.get("Content-Length", "0") or 0)
        if length <= 0:
            return {}
        return json.loads(self.rfile.read(length).decode("utf-8"))

    def _serve_static(self, rel_path: str):
        safe_path = (STATIC_DIR / rel_path).resolve()
        if not str(safe_path).startswith(str(STATIC_DIR.resolve())) or not safe_path.is_file():
            self.send_error(404, "Not Found")
            return
        mime, _ = mimetypes.guess_type(str(safe_path))
        content = safe_path.read_bytes()
        ctype = mime or "application/octet-stream"
        if ctype.startswith("text/") or ctype in {"application/javascript", "application/json"}:
            ctype += "; charset=utf-8"
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(content)

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        if path in {"/", "/index.html"}:
            self._serve_static("index.html")
            return
        if path == "/favicon.ico":
            self._serve_static("favicon.png")
            return
        if path.startswith("/static/"):
            self._serve_static(path[len("/static/"):])
            return

        if path == "/api/config":
            ytdlp_path = find_ytdlp_exe()
            ffmpeg_path = find_ffmpeg_exe()
            self._send_json(
                200,
                {
                    "app_version": APP_VERSION,
                    "default_output_dir": str(Path.home() / "Downloads"),
                    "bin_dir": str(BIN_DIR),
                    "yt_dlp_installed": ytdlp_path is not None,
                    "yt_dlp_path": ytdlp_path or "",
                    "yt_dlp_version": get_ytdlp_version(),
                    "ffmpeg_installed": ffmpeg_path is not None,
                    "ffmpeg_path": ffmpeg_path or "",
                },
            )
            return

        if path == "/api/history":
            self._send_json(200, {"items": history_store.list_items()})
            return

        if path == "/api/install-progress":
            self._send_json(200, tool_installer.get_state())
            return

        if path == "/api/progress":
            qs = urllib.parse.parse_qs(parsed.query)
            task_id = (qs.get("task_id") or [""])[0]
            task = download_manager.get_task(task_id)
            if not task:
                self._send_json(404, {"error": "找不到下載任務"})
                return
            self._send_json(200, task)
            return

        if path == "/api/app-update-check":
            repo = GITHUB_REPO.strip().strip("/")
            if not repo:
                self._send_json(
                    200,
                    {
                        "configured": False,
                        "has_update": False,
                        "current_version": APP_VERSION,
                    },
                )
                return
            try:
                rel = fetch_github_latest_release(repo)
                latest = (rel.get("tag_name") or "").lstrip("vV").strip()
                has_update = bool(latest and compare_versions(latest, APP_VERSION))
                self._send_json(
                    200,
                    {
                        "configured": True,
                        "has_update": has_update,
                        "current_version": APP_VERSION,
                        "latest_version": latest,
                        "notes": (rel.get("body") or "").strip(),
                        "release_url": rel.get("html_url") or "",
                    },
                )
            except Exception as e:
                err_msg = str(e)
                self._send_json(
                    200,
                    {
                        "configured": True,
                        "has_update": False,
                        "current_version": APP_VERSION,
                        "error": err_msg,
                    },
                )
            return

        if path == "/api/check-update":
            try:
                installed = get_ytdlp_version()
                req = urllib.request.Request(
                    "https://api.github.com/repos/yt-dlp/yt-dlp/releases/latest",
                    headers={"User-Agent": f"YT-Downloader/{APP_VERSION}"},
                )
                with urllib.request.urlopen(req, timeout=8) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
                latest = (data.get("tag_name") or "").lstrip("v")

                if installed is None:
                    need_update = True
                    msg = f"尚未安裝 yt-dlp，最新版本為 {latest}"
                elif latest and compare_versions(latest, installed):
                    need_update = True
                    msg = f"發現新版本：{installed} → {latest}"
                else:
                    need_update = False
                    msg = f"已是最新版本（{installed}）"

                self._send_json(
                    200,
                    {
                        "installed": installed,
                        "latest": latest,
                        "need_update": need_update,
                        "message": msg,
                    },
                )
            except Exception as e:
                err_msg = str(e)
                self._send_json(500, {"error": f"檢查更新失敗：{err_msg}"})
            return

        self.send_error(404, "Not Found")

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        try:
            body = self._read_json_body()
        except Exception:
            self._send_json(400, {"error": "無效的 JSON 請求"})
            return

        if path == "/api/install-tools":
            want_ytdlp = bool(body.get("yt_dlp", True))
            want_ffmpeg = bool(body.get("ffmpeg", True))
            started = tool_installer.start_install(want_ytdlp, want_ffmpeg)
            if not started:
                self._send_json(409, {"error": "已有元件下載任務進行中"})
                return
            self._send_json(200, {"started": True})
            return

        if path == "/api/history/clear":
            history_store.clear()
            self._send_json(200, {"cleared": True})
            return

        if path == "/api/playlist-info":
            raw_url = body.get("url", "")
            info_u = parse_youtube_url(raw_url)
            if not info_u["valid"] or not info_u["playlist_id"]:
                self._send_json(400, {"error": "不是有效的 YouTube 播放清單連結"})
                return

            ytdlp_exe = find_ytdlp_exe()
            if not ytdlp_exe:
                self._send_json(400, {"error": "尚未安裝 yt-dlp 元件，請先於「環境與更新」下載。"})
                return

            pl_url = f"https://www.youtube.com/playlist?list={info_u['playlist_id']}"
            try:
                res = subprocess.run(
                    [ytdlp_exe, "--flat-playlist", "--dump-single-json", "--no-warnings", pl_url],
                    capture_output=True,
                    env=utf8_env(),
                    timeout=30,
                    creationflags=CREATE_NO_WINDOW,
                )
                stdout_txt = decode_subprocess_bytes(res.stdout)
                stderr_txt = decode_subprocess_bytes(res.stderr)
                if res.returncode != 0:
                    raise RuntimeError(strip_ansi(stderr_txt or stdout_txt or "解析播放清單失敗"))
                data = json.loads(stdout_txt)
                entries = []
                for entry in data.get("entries") or []:
                    if not entry:
                        continue
                    vid = entry.get("id") or ""
                    title = entry.get("title") or ""
                    if not vid or title in {"[Deleted video]", "[Private video]"}:
                        continue
                    entries.append({
                        "video_id": vid,
                        "url": f"https://www.youtube.com/watch?v={vid}",
                        "title": title,
                        "safe_filename": sanitize_filename(title),
                        "duration": int(entry.get("duration") or 0),
                    })
                self._send_json(
                    200,
                    {
                        "playlist_title": data.get("title") or "YouTube 播放清單",
                        "count": len(entries),
                        "entries": entries,
                    },
                )
            except Exception as e:
                err_msg = strip_ansi(str(e))
                self._send_json(500, {"error": f"無法讀取播放清單：{err_msg}"})
            return

        if path == "/api/video-info":
            raw_url = body.get("url", "")
            info_u = parse_youtube_url(raw_url)
            if not info_u["valid"] or info_u["is_playlist_only"]:
                self._send_json(400, {"valid": False, "error": "不是有效的 YouTube 影片連結"})
                return

            normalized = info_u["normalized"]
            video_id = info_u["video_id"]
            ytdlp_exe = find_ytdlp_exe()
            if not ytdlp_exe:
                self._send_json(
                    200,
                    {
                        "valid": True,
                        "normalized_url": normalized,
                        "video_id": video_id,
                        "playlist_id": info_u["playlist_id"],
                        "info_available": False,
                        "message": "尚未安裝 yt-dlp 元件，請先於右上角「環境與更新」一鍵下載",
                    },
                )
                return

            try:
                res = subprocess.run(
                    [ytdlp_exe, "--dump-single-json", "--no-playlist", "--no-warnings", normalized],
                    capture_output=True,
                    env=utf8_env(),
                    timeout=20,
                    creationflags=CREATE_NO_WINDOW,
                )
                stdout_txt = decode_subprocess_bytes(res.stdout)
                stderr_txt = decode_subprocess_bytes(res.stderr)
                if res.returncode != 0:
                    raise RuntimeError(strip_ansi(stderr_txt or stdout_txt or "解析失敗"))
                info = json.loads(stdout_txt)
                raw_title = info.get("title", "")
                self._send_json(
                    200,
                    {
                        "valid": True,
                        "normalized_url": normalized,
                        "video_id": video_id,
                        "playlist_id": info_u["playlist_id"],
                        "info_available": True,
                        "title": raw_title,
                        "safe_filename": sanitize_filename(raw_title),
                        "uploader": info.get("uploader") or info.get("channel") or "",
                        "duration": int(info.get("duration") or 0),
                        "thumbnail": info.get("thumbnail", ""),
                        "available_subtitles": extract_available_subtitles(info),
                    },
                )
            except Exception as e:
                err_msg = strip_ansi(str(e))
                self._send_json(
                    200,
                    {
                        "valid": True,
                        "normalized_url": normalized,
                        "video_id": video_id,
                        "playlist_id": info_u["playlist_id"],
                        "info_available": False,
                        "message": f"無法讀取預覽資訊：{err_msg}",
                    },
                )
            return

        if path == "/api/check-filename":
            out_dir = (body.get("output_dir") or "").strip() or str(Path.home() / "Downloads")
            fmt = body.get("format", "mp4")
            if fmt not in {"mp4", "mp3"}:
                fmt = "mp4"
            multi_file = bool(body.get("multi_file", False))
            raw_name = body.get("filename", "")
            safe_name = sanitize_filename(raw_name)
            if safe_name.lower().endswith(f".{fmt}"):
                safe_name = safe_name[: -(len(fmt) + 1)].strip(" .")

            if not safe_name:
                self._send_json(200, {"exists": False, "final_filename": "", "suggested_name": ""})
                return

            final_filename = safe_name if multi_file else f"{safe_name}.{fmt}"
            file_exists = os.path.exists(os.path.join(out_dir, f"{safe_name}.{fmt}"))
            folder_exists = multi_file and os.path.exists(os.path.join(out_dir, safe_name))
            exists = file_exists or folder_exists
            suggested = suggest_unique_filename(out_dir, safe_name, fmt, check_folder=multi_file) if exists else safe_name
            self._send_json(
                200,
                {
                    "exists": exists,
                    "safe_name": safe_name,
                    "final_filename": final_filename,
                    "suggested_name": suggested,
                    "suggested_filename": suggested if multi_file else f"{suggested}.{fmt}",
                },
            )
            return

        if path == "/api/download":
            if not find_ytdlp_exe():
                self._send_json(400, {"error": "尚未安裝 yt-dlp 元件，請先在右上角「環境與更新」一鍵下載。"})
                return
            if not find_ffmpeg_exe():
                self._send_json(400, {"error": "尚未安裝 ffmpeg 元件，請先在右上角「環境與更新」一鍵下載。"})
                return

            ok, normalized, _ = normalize_and_validate_youtube_url(body.get("url", ""))
            if not ok:
                self._send_json(400, {"error": "請輸入有效的 YouTube 影片連結。"})
                return

            mode = body.get("mode", "full")
            if mode not in {"full", "segment"}:
                self._send_json(400, {"error": "無效的下載模式。"})
                return

            fmt = body.get("format", "mp4")
            if fmt not in {"mp4", "mp3"}:
                self._send_json(400, {"error": "無效的輸出格式。"})
                return

            quality = body.get("quality", "best_compat")
            out_dir = (body.get("output_dir") or "").strip() or str(Path.home() / "Downloads")
            custom_filename = (body.get("filename") or "").strip()
            overwrite = bool(body.get("overwrite", False))
            subtitles = body.get("subtitles") if isinstance(body.get("subtitles"), dict) else {}
            download_thumbnail = bool(body.get("thumbnail", False))

            start_s = end_s = None
            if mode == "segment":
                start_s = parse_time_to_seconds(body.get("start", ""))
                end_s = parse_time_to_seconds(body.get("end", ""))
                if start_s is None or end_s is None:
                    self._send_json(400, {"error": "時間格式錯誤，請輸入完整的 hh:mm:ss（分與秒須在 00–59 之間）。"})
                    return
                if end_s <= start_s:
                    self._send_json(400, {"error": "結束時間必須晚於開始時間。"})
                    return

            try:
                os.makedirs(out_dir, exist_ok=True)
            except OSError as e:
                self._send_json(400, {"error": f"無法建立輸出資料夾：{e}"})
                return

            task_id = download_manager.start_download(
                url=normalized,
                mode=mode,
                start_s=start_s,
                end_s=end_s,
                fmt=fmt,
                quality=quality,
                out_dir=out_dir,
                custom_filename=custom_filename,
                overwrite=overwrite,
                subtitles=subtitles,
                download_thumbnail=download_thumbnail,
            )
            self._send_json(200, {"task_id": task_id})
            return

        if path == "/api/cancel":
            ok = download_manager.cancel_task(body.get("task_id", ""))
            self._send_json(200, {"cancelled": ok})
            return

        if path == "/api/choose-folder":
            initial = (body.get("current_dir") or "").strip() or str(Path.home() / "Downloads")
            if not os.path.isdir(initial):
                initial = str(Path.home())
            chosen = open_native_folder_dialog(initial)
            self._send_json(200, {"path": chosen or ""})
            return

        if path == "/api/open-folder":
            ok = open_path_in_os((body.get("path") or "").strip(), expect_dir=True)
            if not ok:
                self._send_json(400, {"error": "資料夾不存在或無法開啟"})
                return
            self._send_json(200, {"opened": True})
            return

        if path == "/api/open-file":
            ok = open_path_in_os((body.get("path") or "").strip(), expect_dir=False)
            if not ok:
                self._send_json(400, {"error": "檔案不存在或已被移動"})
                return
            self._send_json(200, {"opened": True})
            return

        if path == "/api/app-update-apply":
            repo = GITHUB_REPO.strip().strip("/")
            if not repo:
                self._send_json(400, {"error": "尚未設定 GITHUB_REPO。"})
                return
            try:
                rel = fetch_github_latest_release(repo)
                latest = (rel.get("tag_name") or "").lstrip("vV").strip()
                zip_url = rel.get("zipball_url")
                if not zip_url:
                    raise RuntimeError("找不到該版本的下載連結（zipball_url）。")

                req = urllib.request.Request(
                    zip_url,
                    headers={"User-Agent": f"YT-Downloader/{APP_VERSION}"},
                )
                with tempfile.TemporaryDirectory() as tmpdir:
                    zip_path = Path(tmpdir) / "release.zip"
                    with urllib.request.urlopen(req, timeout=30) as resp, open(zip_path, "wb") as f:
                        shutil.copyfileobj(resp, f)
                    updated_files = apply_app_update_from_zip(zip_path, APP_DIR)

                if not updated_files:
                    raise RuntimeError("下載的壓縮檔中沒有可更新的程式檔案。")

                self._send_json(
                    200,
                    {
                        "updated": True,
                        "new_version": latest,
                        "updated_files": updated_files,
                        "message": f"已成功更新至 v{latest}！請關閉黑色視窗並重新雙擊 start.bat 套用新版本。",
                    },
                )
            except Exception as e:
                err_msg = str(e)
                self._send_json(500, {"error": f"更新失敗：{err_msg}"})
            return

        if path == "/api/update-ytdlp":
            started = tool_installer.start_install(install_ytdlp=True, install_ffmpeg=False)
            if not started:
                self._send_json(409, {"error": "已有元件下載任務進行中"})
                return
            self._send_json(200, {"started": True})
            return

        self.send_error(404, "Not Found")


def find_available_port(preferred: int = DEFAULT_PORT) -> int:
    for port in range(preferred, preferred + 20):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind(("127.0.0.1", port))
                return port
            except OSError:
                continue
    return 0


def open_browser_url(url: str):
    try:
        if sys.platform == "win32":
            os.startfile(url)
        else:
            webbrowser.open(url)
    except Exception:
        webbrowser.open(url)


def main():
    no_browser = "--no-browser" in sys.argv
    port = find_available_port(DEFAULT_PORT)
    server = ThreadingHTTPServer(("127.0.0.1", port), AppHandler)
    actual_port = server.server_address[1]
    url = f"http://127.0.0.1:{actual_port}"

    print(f"YouTube 影片下載器已啟動：{url}", flush=True)
    print("瀏覽器若未自動開啟，請手動複製上方網址貼到瀏覽器。", flush=True)
    print("關閉此視窗即可結束程式。", flush=True)

    if not no_browser:
        threading.Timer(0.5, lambda: open_browser_url(url)).start()

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n正在關閉伺服器...")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
