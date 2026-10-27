# Checkpoints

1. Research and proposed design: REA evidence, reference behavior, architecture, and acceptance criteria.
2. Interface: responsive landing page, studio, uploads, library, and editable settings; verify browser interactions.
3. Processing: transcription, candidate selection, crop controls, captions, and downloadable exports; verify a real media fixture.
4. Final verification: failure handling, install/run instructions, end-to-end checks, and clean Git status.

Each checkpoint is committed and pushed; remote HEAD must match local HEAD before reporting it pushed. Failed checks and unavailable features are recorded explicitly.

## Recorded deliveries

- Research/design: `fe93959`, source-location correction `3f12bc3`; pushed and remote SHA verified.
- Interface/foundation: `9ac9895`; build, 14 backend checks, and initial browser inspection passed; pushed and remote SHA verified.
- Processing/robustness: `41e25d2`; 18 backend checks, 3 frontend checks, actual transcription/export, browser editing/export, and mobile overflow correction; pushed and remote SHA verified.
- Final verification/docs: completion commit follows this entry, including runbook, screenshots, live YouTube result, and review disposition. The branch is fast-forwarded into main and its remote SHA checked at handoff.

## Intelligence upgrade

- Approved scope and execution plan: `89d6b55`.
- Local setup, optional dependencies, pinned vision-model verification, and synthetic evaluation fixture: `8d0c8ed`.
- Source-bound local/API text analysis and atomic job publication: `910dbc0`; task review approved; pushed and remote SHA verified.
- Local face/speaker framing and tracked FFmpeg export: `5f9a41b`, timing corrections `a567176`; task re-review approved; pushed and remote SHA verified.
- Setup/transfer/privacy instructions and real HTTP smoke helpers: `3d67e8a`; pushed and remote SHA verified.
- Analysis/settings/framing UI: `0ad77b7`; task review approved. Browser evidence and screenshots: `78df7b7`; pushed and remote SHA verified.

See [intelligence verification](INTELLIGENCE-VERIFICATION.md) for test evidence, real-media results, and limitations. The final whole-branch review and delivery disposition are recorded there when complete.
