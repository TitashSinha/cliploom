# Cliploom Implementation Plan

> Execute inline with the executing-plans skill. Review at checkpoints.

**Goal:** Turn personal source videos into editable, captioned MP4 clips on localhost.

**Architecture:** React/TypeScript client, FastAPI service, atomic JSON project storage, one processing worker, FFmpeg exports, faster-whisper CPU transcription, and yt-dlp URL import.

**Tech stack:** Python 3.12, React, Vite, TypeScript, Tailwind, Lucide, pytest, FFmpeg, faster-whisper.

## Global constraints

- Loopback service only; reject untrusted browser origins and hosts.
- Media, models, credentials, and runtime state stay outside Git.
- Local processing; no paid APIs or public deployment.
- Original Cliploom branding; no borrowed logos, testimonials, or claims.
- No automatic speaker tracking in this version.

## Tasks

### 1. Persistent project and media core

Files: backend/store.py, backend/media.py, backend/captions.py, backend/suggestions.py, backend/tests/test_core.py.

- [x] Write tests for bounded caption timing, candidate boundaries, invalid media/ranges, and atomic project persistence. Run `.venv/Scripts/python -m pytest backend/tests/test_core.py -q` and confirm missing behavior.
- [x] Implement `Store.create/get/update/list`, `probe(path)`, `validate_range(start,end,duration)`, `parse_srt(text,duration)`, `suggest(segments,duration)`, and `build_ass(segments,start,end,style)`.
- [x] Re-run tests, with a real FFmpeg-generated video fixture to test decoding and export metadata.

### 2. Import, processing queue, and HTTP API

Files: backend/app.py, backend/jobs.py, backend/speech.py, backend/tests/test_api.py, requirements.txt, scripts/setup.ps1, scripts/start.ps1.

- [x] Test rejected hosts/origins, invalid uploads/URLs, unknown IDs, stored transcript validation, overlapping jobs, cancellation, and restart recovery.
- [x] Implement `/api/health`, `/api/projects`, project upload/media/transcript routes, `/transcribe`, `/render`, and `/cancel`.
- [x] Use a single worker with persisted stages, bounded subprocess output, process termination on cancellation, and explicit missing-model errors. Test deterministic failure and cancellation paths.
- [x] Install and lock dependencies; document and run explicit tiny-model setup. Test real transcription with synthesized speech.

### 3. Interface checkpoint

Files: src/App.tsx, src/components/*.tsx, src/api.ts, src/types.ts, src/style.css, package.json, vite.config.ts, tsconfig.json, index.html.

- [x] Build the approved split hero with upload/link tabs, original timeline illustration, caption styles, workflow, and FAQ.
- [x] Connect library, progress, studio preview, editable clip ranges/transcript, SRT import/export, aspect/crop controls, and MP4 download to real endpoints.
- [x] Make keyboard focus, pending actions, validation errors, cancellation, and empty states visible. Poll only active projects.
- [x] Run `npm run build`, core/API tests, and browser checks. Commit and push the interface checkpoint; compare remote and local SHA.

### 4. Processing and final checkpoints

Files: scripts/smoke.py, docs/VERIFICATION.md, README.md, docs/CHECKPOINTS.md.

- [x] Generate a speech/video fixture and run actual HTTP upload, transcription, candidate selection, caption update, export, byte-range playback, and download. Check ffprobe duration, dimensions, and audio.
- [x] Browser-check project persistence, source preview, edits, export, settings, library, and responsive layout. Capture the final page.
- [x] Request independent code review; fix important findings with regression tests.
- [x] Record commands/results/limits, finish install/start instructions, commit and push processing and final checkpoints, verify remote SHAs and clean Git status.
