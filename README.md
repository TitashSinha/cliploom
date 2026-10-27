# Cliploom

**Good stories. Great little clips.** Cliploom turns long recordings into short, captioned videos from your own computer.

Upload a video or import a public YouTube link, transcribe it locally, and choose the moments you want to share. Edit the transcript, adjust the framing, style your captions, and export a clean MP4. Your projects stay on your computer, with no subscription or export credits.

Optional local intelligence adds contextual clip recommendations, explained editorial scores, face-following, and estimated speaker framing. A configured paid text API can be selected explicitly for clip analysis; it is never an automatic fallback.

![Cliploom landing page](docs/screenshots/landing.png)

## Use it on this computer

Open **http://127.0.0.1:8765** while the local server is running. To start it again, double-click **Start Cliploom.cmd**, or run:

```powershell
cd B:\Claude\Projects\cliploom
.\scripts\start.ps1
```

1. Upload an MP4, MOV, WebM, or MKV, or paste a public YouTube URL.
2. With the selected speech model installed, transcription starts automatically. Use **Analyze moments** for contextual LLM recommendations, choose **Basic suggestions**, or set start/end times yourself.
3. Edit and save captions, select vertical/square/original framing, choose manual/face/speaker crop controls, and style your captions. Inspect automatic framing before exporting.
4. Export a clip, then open **Exports** to download the finished MP4.

The local library includes a **Studio soundcheck** sample with synthesized narration and verified exports. It is a test recording, not footage from a real creator.

## First-time Windows setup

Prerequisites: **Python 3.12** available through `py -3.12`, **Node.js 22.12+** (Node 24 tested), and **FFmpeg/ffprobe** on PATH with libx264 and libass support. Setup installs a pinned local yt-dlp and its JavaScript components. Node supports YouTube extraction.

```powershell
git clone https://github.com/TitashSinha/cliploom.git
cd cliploom
.\scripts\setup.ps1
.\scripts\start.ps1
```

If PowerShell blocks a script, run that specific file with `powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\setup.ps1`. No machine-wide execution-policy change is needed.

Setup installs locked dependencies, builds the frontend, and downloads the tiny speech model once (roughly 75 MB for weights, plus tokenizer files). Internet is needed during setup. PyAV is pinned to a version compatible with faster-whisper.

For a larger local speech model:

```powershell
.venv\Scripts\python.exe -m backend.setup_model --model base
# Or use --model small
```

Select the installed model in Settings and refresh status. Inference uses CPU/int8. Without a model, trim manually, import SRT captions, or add a caption for a selected range.

## Optional intelligence setup

For local face/speaker framing and contextual transcript analysis:

```powershell
.\scripts\setup-intelligence.ps1
# Install Ollama from https://ollama.com/download/windows, then:
.\scripts\setup-intelligence.ps1 -PullModel
```

The default language model is `qwen3.5:4b`, about 3.3 GB, separate from the smaller speech and face models. The supplied start helper can start a local-only Ollama service. Select the installed language model in Settings, save your transcript, and analyze a content goal and duration range. No paid API is required.

Optional API analysis uses environment-only credentials and explicit per-analysis consent. A masked-key launcher is provided; see [Intelligence setup, privacy, and limits](docs/INTELLIGENCE.md). Paid-provider support is tested through protocol fixtures; no live paid calls were made during development.

## Storage and limits

- Projects/media/exports: `data/`. Models: `models/`. Both are ignored by Git; back them up to preserve local work.
- Upload limit: **2,048 MB** by default. Sources: **2 hours** maximum. Exported clips: **0.1–180 seconds**.
- Browser-incompatible sources get a local H.264/AAC preview. Exports use the original source, with width capped at 720 pixels without forced upscaling.
- One job runs at a time. Queued/active work is marked interrupted after a server restart and can be retried; jobs do not automatically resume.
- Basic suggestions use transcript heuristics; Local/API analysis evaluates context and returns source-bound ranges and explanations. Editorial scores are not probabilities of virality or predicted views.
- Face-follow and speaker modes use local vision. Speaker selection is an estimate from mouth motion and speech activity, with stable fallback crops when evidence is uncertain. Rotated and non-square-pixel sources require an upright/square-pixel copy for automatic tracking; manual framing still works.
- Caption highlights use approximate timing within transcript segments.
- Transcription and rendering are local. YouTube import contacts YouTube; model setup contacts the model host. No account or subscription is required. Optional API analysis sends only transcript/goal after explicit consent; social publishing is not integrated.
- Public YouTube availability depends on the source, region, and extraction support. Private/restricted/unavailable sources may fail with an actionable error.
- The service binds to loopback and checks Host/Origin headers. It is for one local user, not public hosting or multiple server processes.

Optional environment settings before startup:

```powershell
$env:CLIPLOOM_MAX_MB = '1024'
$env:CLIPLOOM_DATA = 'D:\Cliploom\projects'
$env:CLIPLOOM_MODELS = 'D:\Cliploom\models'
```

## Development and checks

Run the backend on port 8765 and `npm run dev` in another terminal; Vite proxies `/api`. Normal use serves the production build from FastAPI on the same origin.

```powershell
npm test
npm run build
.venv\Scripts\python.exe -m pytest backend/tests -q
.venv\Scripts\python.exe -m pip check
```

For a real transcription/export check, start the backend, then:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts/make-fixture.ps1
.venv\Scripts\python.exe scripts/smoke.py
```

The fixture uses Windows System.Speech narration and FFmpeg video. The smoke test imports through HTTP, transcribes, saves an edit, renders/downloads a captioned vertical clip, and verifies duration, dimensions, and audio with ffprobe.

[Verification record](docs/VERIFICATION.md) · [Checkpoints](docs/CHECKPOINTS.md) · [Approved design](docs/superpowers/specs/2026-10-26-cliploom-design.md)
