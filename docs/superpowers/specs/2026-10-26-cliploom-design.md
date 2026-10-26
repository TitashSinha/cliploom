# Cliploom proposed design

Status: approved by Titash ("go ahead") on 2026-10-26; initial implementation completed. See docs/VERIFICATION.md for checks and limits.

## Goal

A personal web app that converts long videos into editable short clips with captions and downloadable MP4s. Choppity's public upload page informs the visual structure; REA findings inform the distinction between that page and a real processing pipeline.

## Approaches

1. **Recommended: local processing.** React/TypeScript interface and a localhost service orchestrating FFmpeg, local speech recognition, and a persistent job queue. No per-minute service charge; model downloads, CPU time, and disk use are required.
2. **Cloud-assisted processing.** Same interface with hosted transcription and an LLM for clip selection. Easier semantic ranking, but requires credentials and incurs usage costs.
3. **Browser-only editor.** Lightweight upload, trim, and export interface. Harder to support large files and dependable transcription on this Windows machine; unsuitable for the complete goal.

## Proposed experience

Name: Cliploom. Off-white canvas, dark plum text, coral primary actions, lilac secondary surfaces, soft borders, and rounded panels. Preserve the reference's two-column hero and prominent input card, while using original headings, illustrations, branding, and navigation.

Landing view: New project, My library, and Settings; upload or supported video URL; clear description of local processing. Additional sections demonstrate the workflow and available caption styles without fabricated testimonials or metrics.

Studio: video preview, transcript with timestamps, candidate clips, editable start/end times, caption text/style controls, aspect ratio and crop position, render progress, and downloads. Library persists project metadata and generated clips across restarts. Responsive views keep the main action visible.

## Processing and architecture

- A local HTTP service binds to loopback only and serves the app/API. Metadata is stored on disk; source media, model files, and rendered output are ignored by Git.
- Uploaded files are streamed to a per-project directory and validated using ffprobe. Support MP4, MOV, WebM, and MKV when the installed codecs can decode them. Set and display an explicit configurable file limit; do not inherit the reference's unverified 10 GB promise.
- URL import uses a local downloader for explicitly supported public video sources, initially YouTube. Unsupported, inaccessible, or restricted links show actionable errors. No authenticated download or access bypass.
- Local speech recognition produces timed transcript segments. Initial installation downloads the model explicitly through the documented setup workflow. The UI reports missing prerequisites and actual processing stages.
- Clip candidates use transcript sentence boundaries, duration constraints, pauses, and transparent hook/keyword signals. Explain the ranking as suggestions; do not claim learned virality prediction. Users can choose or edit any range.
- FFmpeg renders actual clips with selectable original/vertical/square framing and burned-in timed captions. Crop position is user-controlled initially. Automatic active-speaker tracking requires a separate, verified implementation and is deferred.
- Jobs transition through queued, importing, transcribing, suggesting, rendering, completed, failed, or cancelled. Persist error details and enough state to detect interrupted work; serialize expensive processing on this machine.
- Include manual trimming and imported timed captions so the editor remains useful when transcription prerequisites are unavailable.

## Boundaries

No paid APIs, subscriptions, public hosting, social-account integrations, scheduler, screen recorder, billing, or multi-user accounts in the initial build. Localhost access is the intended deployment. The private GitHub repository stores source and documentation. Hosting this media-processing service would need a separate deployment design.

## Validation

- Verify invalid files, unsupported URLs, malformed timestamps, absent models, failed subprocesses, cancellation, and interrupted jobs.
- Verify transcript timing and candidate boundaries with deterministic fixtures.
- Run an end-to-end real video import, transcription, clip selection, rendering, and download; inspect output duration, audio, dimensions, and captions with ffprobe and playback.
- Browser-check responsive layout, keyboard access, upload, project persistence, clip editing, error states, and downloads.
- Run the production build and relevant automated checks. Record any unavailable verification explicitly.
- Push the four documented checkpoints and verify each remote SHA.

## Review decision

Approve the recommended local architecture, proposed visual direction, initial feature scope, and checkpoint sequence, or request changes before implementation.
