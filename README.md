# cr-replay-recorder

> [!WARNING]
> **Disclaimer:** This repository has not been thoroughly tested, and may contain bugs or unexpected behavior. This repo also does not ship any APK's, or other support libraries like FFMPEG, which you have to obtain by yourself. Ask your favorite coding agent to debug if anything is broken.

Play a pre-computed Clash Royale battle **plan** inside the offline recorder Android client ("FL Rec", package `com.firstlight.offline.rec`) running in **MuMu Player**, drive both sides from your PC at exact replay ticks, and record the emulator's rendered frames to a 60 fps **MP4**.

## How it works

```text
plans/<slug>.json
   ├─ decks, card IDs, evo/hero forms, tower troops, RNG seed,
   │  opening hand/queue, and every play (owner, tick, card/x/y or ability)
   ▼
replay_server.py
   ├─ sets up `adb reverse tcp:47830`, launches FL Rec on MuMu, starts Replay
   ├─ sends the match config over a local socket and drives BOTH sides:
   │  reads per-tick frames (`nextFrame`) and queues actions (`queueAction`)
   ├─ writes `out/<slug>/{app_frames.jsonl.gz,log.jsonl,summary.json}`
   └─ spawns `capture.py` in parallel
          ├─ reads RGBA frames from MuMu's `external_renderer_ipc.dll`
          ├─ pipes raw frames to `ffmpeg` -> `out/<slug>/raw.mp4`
          └─ trims the loading screen -> `mp4/<slug>.mp4`
```

## Repository layout

| Path | Purpose |
| --- | --- |
| `replay_server.py` | Main server: launches the app, drives both sides, logs frames, and manages recording |
| `capture.py` | Captures frames from MuMu's renderer IPC DLL and pipes them to `ffmpeg` |
| `config.py` | Central settings; every path, emulator instance, and encoder can be overridden via env vars |
| `shuffle.py` | Deck shuffle helper used to order decks so the client deals the plan's opening hand |
| `drift.py` | Optional verification tool: compares `out/<slug>/app_frames.jsonl.gz` against `truth/<slug>.json.gz` |
| `where.py` | Optional debug helper: prints troop positions side by side for a tick range |
| `plans/` | 27 ready-to-play sample battle plans (`<slug>.json`) |
| `truth/` | Reference per-5-tick unit states (`<slug>.json.gz`) for `drift.py` and `where.py` |
| `vendor/mobile-semantics/` | Bundled `native_runner` helpers and game data required by `replay_server.py` |
| `run.sh`, `stopsrv.ps1` | Convenience wrapper (Git Bash) and stop script (PowerShell) |
| `RESULTS.md` | Sample drift/FPS benchmarks and known deck limitations for the v16.635 client build |

Runtime output directories (`out/`, `mp4/`) and logs are gitignored.

## Requirements

- **Windows** (MuMu Player's renderer IPC capture DLL is Windows-only).
- **MuMu Player 12 or 15** with a GPU-backed Android instance (4 CPU cores recommended for smooth 60 fps capture).
- **FL Rec APK** (`com.firstlight.offline.rec`) installed on the MuMu instance. The APK is not distributed in this repository; obtain and install it separately via `adb`.
- **Android `adb`** (Android platform-tools, MuMu's bundled `nx_main/adb.exe`, or set `ADB`).
- **`ffmpeg`** in `PATH` (or set `FFMPEG`). Defaults to NVIDIA `h264_nvenc`; set `FFMPEG_VIDEO_CODEC=libx264` for CPU encoding.
- **Python 3.10+** (standard library only for `replay_server.py` and `capture.py`; `numpy` and `scipy` are only needed for `drift.py`).

## Configuration

All settings live in `config.py` and can be overridden with environment variables:

| Variable | Default | Meaning |
| --- | --- | --- |
| `MUMU_ROOT` | `C:/Program Files/Netease/MuMuPlayerGlobal-12.0` | MuMu Player install directory |
| `MUMU_NX_DEVICE` | `12.0` | MuMu `nx_device` subdirectory version (e.g. `12.0` or `15.0`) |
| `MUMU_RENDERER_DLL` | `<MUMU_ROOT>/nx_device/<MUMU_NX_DEVICE>/shell/sdk/external_renderer_ipc.dll` | Full path to MuMu's capture DLL |
| `MUMU_INSTANCE` | `0` | MuMu instance index |
| `MUMU_SERIAL` | `127.0.0.1:16384` | `adb` serial for that MuMu instance |
| `MUMU_MANAGER` | `<MUMU_ROOT>/nx_main/MuMuManager.exe` | Path to `MuMuManager.exe` |
| `ADB` | auto-detected | `adb` executable (`PATH`, Android SDK, or `<MUMU_ROOT>/nx_main/adb.exe`) |
| `FL_REC_PACKAGE` | `com.firstlight.offline.rec` | Recorder Android package name |
| `FL_REC_PORT` | `47830` | Local TCP port forwarded via `adb reverse` |
| `FFMPEG` | `ffmpeg` | `ffmpeg` executable |
| `FFMPEG_VIDEO_CODEC` | `h264_nvenc` | Video encoder (`h264_nvenc`, `libx264`, or any `ffmpeg` H.264 encoder) |

## Quick start

1. **Start MuMu Player** and wait for Android to finish booting, then connect `adb`:
   ```powershell
   & "$env:MUMU_ROOT\nx_main\MuMuManager.exe" control -v 0 launch
   adb connect 127.0.0.1:16384
   ```
   (Adjust `-v` and the port if you use a different MuMu instance, and set `MUMU_INSTANCE` / `MUMU_SERIAL` accordingly.)

2. **Install and launch FL Rec** once so it reaches its Home screen:
   ```powershell
   adb -s 127.0.0.1:16384 install -r path\to\fl-rec-1.apk
   ```

3. **Record one or more plans** from the repository root:
   ```powershell
   # Optional: override MuMu path or use CPU encoding
   # $env:MUMU_ROOT = "C:/Path/To/MuMuPlayerGlobal"
   # $env:FFMPEG_VIDEO_CODEC = "libx264"

   python replay_server.py v3-hog_v2-bridgespam
   ```
   Pass multiple slugs to record games back-to-back. Add `--no-record` to run playback and frame logging without capturing video.

### Outputs

For each `<slug>`:
- `out/<slug>/raw.mp4` — raw 60 fps emulator capture
- `out/<slug>/app_frames.jsonl.gz` — per-tick recorded unit/tower/elixir state
- `out/<slug>/log.jsonl`, `out/<slug>/summary.json` — action log and run summary
- `mp4/<slug>.mp4` — final trimmed 60 fps MP4

## Creating your own battle plans

Each file in `plans/<slug>.json` is a self-contained JSON document:

```json
{
  "slug": "example-match",
  "seed": 1664445940,
  "end": 6196,
  "crowns": [1, 2],
  "sides": [
    {
      "name": "Player 0",
      "cards": [27000000, 26000010, 26000014, 28000000, 26000021, 26000038, 26000030, 28000011],
      "forms": [1, 1, 2, 0, 0, 0, 0, 0],
      "tower": 159000000,
      "hand": [26000021, 28000000, 27000000, 28000011],
      "queue": [26000010, 26000030, 26000014, 26000038]
    },
    {
      "name": "Player 1",
      "cards": ["... 8 card IDs ..."],
      "forms": [0, 0, 0, 0, 0, 0, 0, 0],
      "tower": 159000000,
      "hand": ["... 4 opening hand card IDs ..."],
      "queue": ["... 4 opening queue card IDs ..."]
    }
  ],
  "plays": [
    { "owner": 0, "given": 120, "tick": 141, "kind": "card", "card": 26000021, "name": "HogRider", "x": 1499, "y": 14500, "form": "BasicForm" },
    { "owner": 1, "given": 1090, "tick": 1111, "kind": "ability", "champion": "BowlerHero" }
  ]
}
```

- `cards`, `hand`, `queue`: Clash Royale numeric card IDs (see `vendor/mobile-semantics/native_runner/data/competitive/card_support.json`).
- `forms`: per-card form bitmask (`0` = normal, `1` = evo, `2` = hero).
- `tower`: tower troop ID (`159000000` Princess, `159000001` Cannoneer, `159000002` Dagger Duchess, `159000004` Royal Chef).
- `plays`: chronological actions with `owner` (`0` = bottom, `1` = top), `tick` (execution tick at 20 ticks/s), and either `kind: "card"` (`card`, `x`, `y`) or `kind: "ability"` (`champion`).

## Optional drift verification

For any plan that has a matching reference trajectory in `truth/<slug>.json.gz`:

```powershell
python drift.py v3-hog_v2-bridgespam
python where.py v3-hog_v2-bridgespam 1000 1200
```

`drift.py` requires `numpy` and `scipy` and reports unit position matching, tower HP agreement, and the first tick where the client diverged from the reference trajectory.

## Notes and caveats

- **Video only:** `capture.py` currently captures emulator video frames only (no game audio).
- **GPU rendering required:** capture reads directly from MuMu's renderer IPC, so the emulator must actively render the game (there is no headless/offscreen mode).
- **Opening hand restriction:** decks containing cards held out of the opening hand (Elixir Collector, Mirror) must be placed on side `1` (top).
- **Client version:** bundled plans target the v16.635 recorder build at level 11. See `RESULTS.md` for verified sample games and known deck limitations.
