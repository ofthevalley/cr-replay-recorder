"""Central configuration for the FL Rec replay recorder.

Every setting can be overridden with an environment variable, so the same
checkout works on another Windows machine without editing source files.
Only the recording host needs MuMu Player + adb + ffmpeg; the copied Python
modules (match_factory / competitive_data) are bundled under vendor/.
"""
from __future__ import annotations

import os
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def _env(name: str, default: str) -> str:
    return os.environ.get(name) or default


# --- MuMu Player (Windows) -------------------------------------------------
MUMU_ROOT = Path(_env("MUMU_ROOT", r"C:/Program Files/Netease/MuMuPlayerGlobal-12.0"))
# Relative to the MuMu install. Change if your MuMu build uses another
# nx_device version (e.g. 15.0 instead of 12.0).
MUMU_RENDERER_DLL = Path(
    _env(
        "MUMU_RENDERER_DLL",
        str(MUMU_ROOT / "nx_device" / _env("MUMU_NX_DEVICE", "12.0")
            / "shell" / "sdk" / "external_renderer_ipc.dll"),
    )
)
MUMU_INSTANCE = int(_env("MUMU_INSTANCE", "0"))
MUMU_SERIAL = _env("MUMU_SERIAL", "127.0.0.1:16384")
MUMU_MANAGER = Path(_env("MUMU_MANAGER", str(MUMU_ROOT / "nx_main" / "MuMuManager.exe")))

# --- Recorder app on the emulator ------------------------------------------
PACKAGE = _env("FL_REC_PACKAGE", "com.firstlight.offline.rec")
PORT = int(_env("FL_REC_PORT", "47830"))

# --- Android platform-tools adb --------------------------------------------
def _default_adb() -> str:
    env = _env("ADB", "")
    if env:
        return env
    from_path = shutil.which("adb")
    if from_path:
        return from_path
    local = Path(os.environ.get("LOCALAPPDATA", "")) / "Android" / "Sdk" / "platform-tools" / "adb.exe"
    if local.is_file():
        return str(local)
    mumu_adb = MUMU_ROOT / "nx_main" / "adb.exe"
    if mumu_adb.is_file():
        return str(mumu_adb)
    return "adb"


ADB = _default_adb()

# --- ffmpeg / video encoding ------------------------------------------------
FFMPEG = _env("FFMPEG", "ffmpeg")
FFMPEG_VIDEO_CODEC = _env("FFMPEG_VIDEO_CODEC", "h264_nvenc")


def capture_encode_args() -> list[str]:
    """Encoder args for the raw 60 fps capture in capture.py."""
    codec = FFMPEG_VIDEO_CODEC
    if codec == "h264_nvenc":
        return ["-c:v", "h264_nvenc", "-preset", "p5", "-rc", "vbr", "-cq", "21",
                "-b:v", "0", "-g", "120"]
    q = _env("FFMPEG_CQ", "21")
    return ["-c:v", codec, "-preset", "fast", "-crf", q, "-g", "120"]


def finish_encode_args() -> list[str]:
    """Encoder args for the trimmed final mp4 in replay_server.finish()."""
    codec = FFMPEG_VIDEO_CODEC
    maxrate = ["-maxrate", "14M", "-bufsize", "28M"]
    if codec == "h264_nvenc":
        return ["-c:v", "h264_nvenc", "-preset", "p7", "-rc", "vbr", "-cq", "25",
                "-b:v", "0", *maxrate]
    q = _env("FFMPEG_FINAL_CQ", "25")
    return ["-c:v", codec, "-preset", "slow", "-crf", q, *maxrate]


# --- Vendored game data and match builder -----------------------------------
VENDOR_MOBILE_SEMANTICS = ROOT / "vendor" / "mobile-semantics"
