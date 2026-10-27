# Cliploom Intelligence Implementation Plan

> Execute task-by-task with subagent-driven-development, task review, and final verification. The expanded design was approved by Titash on 2026-10-27.

**Goal:** Add real local transcript analysis, explicit optional API analysis, editorial scores, and confidence-aware local video framing, preserving existing editing/export workflows.

**Architecture:** A bounded analysis adapter talks to loopback Ollama or an explicitly configured text API. A separate local vision module derives versioned crop tracks from the selected video range. Both use the serialized job runner, project metadata, and ordinary FFmpeg export.

**Tech stack:** Existing Python 3.12/FastAPI/React app; httpx for text adapters, Ollama/Qwen for local inference, MediaPipe landmarks plus PyAV for local vision.

## Constraints

- Local engine is default. No paid calls without explicit API selection and consent; never silently fall back to API.
- Transcript/goal only go to an API, never video/audio/frames. Secrets remain environment-only and excluded from responses/logs/ZIP.
- Editorial estimates are labelled as such; no predicted views or probability of virality.
- Validate source segment IDs and ranges. Do not modify transcript from generated output. Preserve previous results on failure/cancellation.
- Speaker mode is an estimate with stable-crop fallback. Manual framing always works.
- Keep the README free of the earlier reference product/tool names.
- No LLM weights in transfer ZIP by default; include setup instructions and small vision model if installed.

## Task 1 — Text analysis core and API

Files: backend/intelligence.py, backend/intelligence_routes.py, backend/tests/test_intelligence.py; wiring in backend/app.py, backend/jobs.py, backend/store.py.

Interfaces:

- `GET /api/intelligence/status`: `{local:{available,models,defaultModel,error?},api:{configured,model,providerHost},rubric:[...]}`; no secrets.
- `POST /api/projects/{id}/analyze`: `{engine:'local'|'api'|'basic',model?:string,goal:string,minDuration:number,maxDuration:number,apiConsent:boolean}` returns current project and starts `analyzing` job for LLM work.
- Candidates extend the current shape with `engine`, `model`, `scores:{hook,clarity,payoff,completeness}` (each 0–5), and `sourceSegments` (original transcript IDs). Project `analysis` records provenance and an editorial-estimate label.
- Environment: `CLIPLOOM_OLLAMA_URL` loopback-only, `CLIPLOOM_ANALYSIS_MODEL` default `qwen3.5:4b`; `CLIPLOOM_API_BASE_URL`, `CLIPLOOM_API_MODEL`, `CLIPLOOM_API_KEY` for optional chat-completions API.

- [ ] Write failing tests for bounded chunking, invalid IDs/JSON/scores/ranges, overlaps, consent/secret isolation, errors, cancellation, and preserved prior candidates.
- [ ] Implement structured source-ID prompting, response validation, source-bound range construction, deduplication, top-12 editorial ordering, and safe status/error responses.
- [ ] Add analyzing to ACTIVE/job messages; ensure successful result publication is atomic against cancellation and transcript edits.
- [ ] Run tests and obtain task review. Wire and exercise actual Ollama inference; commit/push verified A checkpoint.

## Task 2 — Vision tracking and crop rendering

Files: backend/framing.py, backend/framing_routes.py, backend/tests/test_framing.py; integration in backend/app.py, backend/media.py, backend/jobs.py, backend/store.py.

Interfaces:

- `GET /api/framing/status`: `{available,modelReady,error?}`.
- `POST /api/projects/{id}/framing`: `{start,end,mode:'face'|'speaker',aspect:'vertical'|'square',crop:number}` starts `tracking` job and returns project.
- Project `framing`: `{version:1,id,start,end,mode,aspect,points:[{time,crop,confidence}],summary,...}`. Point `time` is absolute source seconds; `crop` is normalized horizontal position (0–1). Keep a stable fallback when ambiguous. Record source dimensions and analysis version for cache validation.
- Render accepts optional `framingId`. Validate cached range/aspect/source metadata. The same normalized track supplies browser preview and FFmpeg crop motion. Without ID, render is manual as before.

- [ ] Write failing tests for track choice, low confidence, no faces, shot changes, smoothing, bounds, cancelled publication, and stale cached track rejection.
- [ ] Decode only selected range at bounded resolution/sample rate; derive local mouth-motion and audio activity, choose stable face tracks, and produce smoothed crop points.
- [ ] Implement a deterministic FFmpeg expression using trim-relative time; clamp crop coordinates and verify actual frame positions with a real generated test video.
- [ ] Exercise the real vision model on an authorized multi-person speaking fixture when available; report any unavailable verification plainly. Obtain task review, commit/push B checkpoint.

## Task 3 — Studio and settings UI

Files: src/types.ts, src/components/AnalysisPanel.tsx, src/components/FramingPanel.tsx, src/components/Studio.tsx, src/components/IntelligenceSettings.tsx, src/App.tsx, src/style.css; tests for crop interpolation/state guards.

- [ ] Add typed status/config/action contracts and analyzing/tracking busy states.
- [ ] Add local model selection, content goal, duration controls, explicit API consent, and an explicit basic-mode action. Settings explain model install and environment-only API credentials.
- [ ] Display score breakdowns, provenance, reasons, and editorial labels. Preserve manual editing and previous results on failure.
- [ ] Add manual/face/speaker controls, analysis progress, confidence/limitations, and inspectable crop path. Preview uses the same track interpolation as export; changes to range/aspect/manual crop invalidate use of the old path.
- [ ] Build, browser-check default/mobile views and full analysis-to-export flow. Obtain review and push UI checkpoint.

## Task 4 — Delivery

Files: scripts/setup-intelligence.ps1, backend/setup_vision.py, scripts/intelligence-smoke.py, scripts/package-transfer.py, requirements-intelligence.txt, README.md, TRANSFER - READ FIRST.md, docs/INTELLIGENCE-VERIFICATION.md.

- [ ] Install a local Ollama runtime and a suitable model using official sources; do not add startup services or expose it publicly. Record installation/model sizes and paths.
- [ ] Install/verify local vision dependencies and model. Keep optional dependency failures actionable without breaking basic editing.
- [ ] Run real contextual analysis, media tracking/render checks, existing automated suites/build, browser flow, and final independent review.
- [ ] Update instructions and verified limits; create a new checksum-verified transfer ZIP without secrets/media/LLM weights. Commit, push, fast-forward main when checks pass, verify remote SHA, and leave the updated app usable locally.
