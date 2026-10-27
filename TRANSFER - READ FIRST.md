# Move Cliploom to another Windows PC

## What this ZIP includes

The app source, ready-built interface, setup/start shortcuts, locked dependencies, and tiny speech model. No Git account or clone is needed. Your personal videos, projects, exports, credentials, installed Python environment, and node_modules are excluded.

The intelligence bundle also includes the small face-landmark model when installed. Ollama, its multi-gigabyte language model weights, and API keys are excluded. See `docs/INTELLIGENCE.md` for optional local intelligence and API setup.

This is an installable transfer bundle, not a standalone executable or fully offline installer. Internet is required for the first dependency installation.

## On the new PC

1. Install **Python 3.12**, **Node.js 22.12 or newer**, and **FFmpeg**. Ensure `py -3.12`, `node`, `npm`, `ffmpeg`, and `ffprobe` are available from a new terminal. FFmpeg must include libx264 and libass.
2. Right-click the ZIP, choose **Extract All**, and use a normal writable folder such as `C:\Cliploom`. Do not run the shortcuts inside the ZIP.
3. Open the extracted `Cliploom` folder and double-click **Setup Cliploom.cmd**. Keep the window open until setup finishes. It installs local Python/Node dependencies and builds the interface.
4. Double-click **Start Cliploom.cmd**. Keep that server window open while using the app.
5. Open **http://127.0.0.1:8765** in your browser. Check **Settings**: video tools and the tiny model should say Ready/Installed.

The included model avoids downloading the speech weights again. Setup may contact the model host to check its files. If Windows marks downloaded scripts as blocked, right-click the ZIP, open **Properties**, choose **Unblock** if shown, then extract it again.

For automatic framing and contextual local recommendations, run `scripts\setup-intelligence.ps1` after the normal setup. Install Ollama, then run `scripts\setup-intelligence.ps1 -PullModel` to download the default language model. This is an additional one-time download of about 3.3 GB plus the Ollama runtime. Smaller installed local models can be selected in Settings; performance and quality vary by PC. Basic editing, transcription, and manual export do not require Ollama.

Official prerequisite downloads:

- Python 3.12: https://www.python.org/downloads/windows/
- Node.js: https://nodejs.org/en/download
- FFmpeg Windows builds: https://www.gyan.dev/ffmpeg/builds/

## Bring your existing projects too (optional)

Stop Cliploom on both PCs first. Copy the old computer's entire `data` folder into the extracted `Cliploom` folder on the new PC. Use an empty destination or back up its existing `data` folder before copying. The folder can be large because it includes source videos and exports. There is no need to copy `.venv` or `node_modules`; setup recreates them for the new machine.

If you installed base/small speech models, also copy those subfolders from `models`. Otherwise the included tiny model is enough to start.

## Verify your transfer

The ZIP includes `TRANSFER-MANIFEST.json` with SHA-256 checksums for every bundled file. The original archive's checksum is supplied alongside the ZIP. Open a small test video, transcribe, and export a short clip before relying on the new installation.
