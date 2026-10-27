# Intelligence verification

Upgrade scope approved on 2026-10-27: local contextual clip analysis, optional explicitly consented text APIs, and local face/speaker framing. Editorial scores estimate clip quality; they are not calibrated probabilities of virality.

## Local setup

- Windows, Python 3.12, Node 24, FFmpeg 8.1.2; 32 GB RAM and RTX 4060 8 GB.
- Official portable Ollama 0.40.11 in the sibling `cliploom-runtime/ollama` directory, checked against its official release SHA-256. Loopback listener; cloud features disabled. No startup service installed.
- Local `qwen3.5:4b` weights: 3,324,173,934 bytes, outside Git and the transfer bundle.
- Optional MediaPipe dependencies installed against the existing core requirements. `pip check` reports no broken requirements.
- Official pinned face-landmark model verified against SHA-256 `64184e229b263107bc2b804c6625db1341ff2bb731874b0bcc2fe6544e0bc9ff`.
- Optional setup script rerun successfully on the existing installation. PowerShell scripts parse successfully. The masked API launcher was syntax-checked; no actual credential was entered.

## Evaluation fixtures

`scripts/fixtures/analysis-context.json` is synthetic material designed to check source boundaries, duration constraints, and corrective context around an attractive but misleading revenue quote. It is not an accuracy benchmark or a claim about a real business.

Local vision was exercised against the public [TalkNet-ASD research demo](https://github.com/TaoRuijie/TalkNet-ASD/blob/main/demo/001.avi), converted to a 20.04-second 640 × 360 MP4. Source footage remains in ignored QA data and is excluded from Git and the transfer ZIP. It is a functional multi-face speaking example, not a measured speaker-attribution benchmark.

## Backend and real-media checks

On 2026-10-27, after the framing timeline fixes:

- `python -m pytest backend/tests -q`: **85 passed in 12.16 seconds**. This includes 26 framing tests and 7 new regressions for positive/negative presentation timestamps, earlier audio, exact frame identity against FFmpeg, fractional boundaries, and tiny interpolation intervals.
- `scripts/intelligence-smoke.py --video data/intelligence-fixtures/talknet-demo.mp4`: passed through real local inference, source-bound validation, local speech/vision processing, tracked render, download, and ffprobe assertions.
- Context fixture: 3 valid local recommendations in 77.27 seconds on this run; earlier warm runs took about 8–10 seconds. Startup/loading and hardware state affect performance. The misleading opening quote was not detached from its corrective context.
- Speaker framing: 3.52 seconds for the selected 12 seconds; 43 samples, 32 with stronger evidence, 11 stable fallbacks, no detected shot changes. Export: 202 × 360, 12 seconds, audio present, 804,760 bytes. An extracted output frame was inspected for framing.
- Original `scripts/smoke.py`: passed upload, local tiny transcription, saved caption edit, captioned vertical export, download, byte-range preview, and ffprobe checks. 14 segments; transcription 9.20 seconds; rendering 0.75 seconds; output 202 × 360, 12 seconds, 159,118 bytes.

These fixture timings and qualitative observations are functional evidence, not promised speed or a speaker/clip-quality accuracy benchmark.

## Interface checks

- Frontend tests: **9 passed**. Production TypeScript/Vite build passes.
- Settings separately show installed Whisper speech models, the local Ollama text model, optional API setup, and local framing readiness.
- An actual studio action completed local analysis and displayed source segments, model provenance, reasons, and the four editorial rubric scores.
- Unsaved caption edits disabled analysis/export. Saving updated the transcript and replaced stale LLM suggestions with explicitly labelled basic suggestions.
- Selecting an unconfigured API showed disclosure, unchecked/disabled consent, and a disabled action. Reloading returned to Local. No browser credential entry/storage was introduced.
- Actual speaker analysis produced an active 44-point crop path. Selecting the 1.96-second point sought the source video to 1.96 seconds and applied `96.9375% center`, matching its recorded normalized crop.
- The tracked clip exported through the studio and appeared under Exports at 202 × 360, 12 seconds. Changing the range disabled automatic export, including after restoring the previous range; switching to Manual enabled manual export.
- Studio layout checked at 390 × 844 and 1280 × 900 with no horizontal overflow. Screenshots show the synthetic fixture, avoiding inclusion of third-party demo footage.

![Analysis controls and framing modes](screenshots/intelligence-controls.png)

## Verification boundary

## Review and delivery

Text-analysis, framing, and interface task reviews passed. Framing review initially found presentation-timestamp and fractional-boundary defects; both were fixed and covered by seven focused regressions. The final independent whole-branch review found no Critical, Important, or Minor issues and approved merging.

The Windows intelligence transfer archive was built and verified using CRC and every manifest SHA-256. A separate archive checksum accompanies the ZIP. Required setup scripts, compiled interface, tiny speech weights, and face model are included; personal projects/media, environments, API credentials, Ollama runtime, and language-model weights are excluded. The final archive is regenerated after this delivery record so its source and built interface match the delivered revision.

Paid-provider behavior is tested with deterministic protocol fixtures, including explicit consent, source validation, bounded requests, and secret isolation. No live paid-provider request was made. Compatibility with every provider/model is not established.

Speaker selection remains an estimate from local mouth motion and speech activity. Overlapping/offscreen speech, occlusion, cuts, or subtle motion can reduce reliability. Inspect the path and exported clip. Rotated/non-square-pixel sources require a normalized copy for automatic tracking; manual framing remains available.

The transfer bundle is an installable Windows package, not a standalone executable or a fully offline installer. A clean second PC has not been tested. Multi-hour/2 GB sources, sustained queue load, and broad multilingual accuracy have not been benchmarked.
