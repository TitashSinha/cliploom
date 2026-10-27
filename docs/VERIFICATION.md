# Verification — 2026-10-26

This page records the initial editor delivery. The expanded local intelligence upgrade is documented separately in [Intelligence verification](INTELLIGENCE-VERIFICATION.md).

## Automated checks

- Backend: **18 passed**, covering real media probing, invalid inputs/SRT/ranges, caption trim boundaries, persistence/restart recovery, overlapping jobs, process-tree cancellation, byte-range serving, absent models, browser origin checks, and MOV/ProRes preview conversion.
- Frontend: **3 passed**, covering late responses from other projects and earlier server revisions.
- `npm run build`: TypeScript and production Vite build passed.
- `pip check`: Python requirements compatible. `npm ci` audit: 0 vulnerabilities.
- `scripts/setup.ps1`: completed with the existing environment, including pip initialization, locked package check, npm ci, build, and model setup. A clean second-machine install was not tested.

## Real processing

Fixture: synthesized English narration on a 640 × 360 background card, 61.5-second imported container. Repeat smoke results:

| Check | Result |
| --- | --- |
| Transcript | 14 timed segments; speech content assertions passed |
| Suggestions | 2 bounded, non-overlapping clips |
| Transcription | 2.16 seconds warm; earlier cold run 4.28 seconds |
| Caption edit | Saved/read back through HTTP |
| Captioned vertical MP4 | 12 seconds, 202 × 360, H.264 video/AAC audio |
| Render time | 0.73 seconds on this small fixture |
| Download | 159,118 bytes; ffprobe assertions passed |
| Media streaming | Byte-range request returned 206 and expected byte count |

These are fixture measurements, not promised production performance. An extracted output frame was inspected; burned-in captions were visible.

Live YouTube import through the API completed for public video `jNQXAC9IVRw`: 19.014-second source, compatible `preview.mp4`, successful 206 preview response. An older downloader test with historic video `BaW_jenozKc` reported that video unavailable. No access bypass was attempted. The app uses pinned local yt-dlp and JavaScript components.

## Browser checks

- Inspected landing, settings, library, studio, caption explanations, and FAQs.
- Confirmed source playback readyState 4, decoded dimensions 640 × 360, and candidate seeking.
- Edited title/transcript. Unsaved edits disabled export; saving persisted the edit and enabled export.
- Exported a square clip through the UI. Actual progress appeared; the finished 360 × 360 MP4 appeared under Exports.
- Used the real file picker, selected the fixture, clicked Find my clips, and observed automatic transcription finish with 14 segments and 2 suggestions.
- Checked the studio at 390 × 844 in vertical and square mode. Fixed an initial grid minimum-width overflow; final checks showed no horizontal overflow. Default viewport restored afterward.
- Transcript and exports survived backend restart and browser reload.

## Review and limits

Independent review identified stale frontend responses, child-process cancellation, incompatible browser media, partial-caption timing, and duplicate dependency issues. All were fixed. The reviewer independently reran 18 backend and 3 frontend tests and reported no remaining important blockers. Live YouTube import was verified afterward.

Not tested: multi-hour/2 GB media, prolonged queue load, every language/codec, every YouTube availability condition, or a clean second machine. Active-speaker tracking, learned highlight ranking, public hosting, and direct social posting are outside the approved initial scope.
