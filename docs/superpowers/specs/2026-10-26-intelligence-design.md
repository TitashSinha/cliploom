# Cliploom intelligence upgrade

Status: approved by Titash on 2026-10-27 ("go ahead with the expanded scope"). Local processing is preferred; paid APIs remain explicitly optional. No paid API calls are authorized as part of implementation verification without provider/data/cost confirmation.

## Outcome

Add contextual clip selection, explainable editorial scoring, and automatic framing to the existing local studio. Preserve manual editing, existing projects, and watermark-free export. Keep the README focused on Cliploom without mentioning earlier reference products or investigation tools.

## Approach and sequence

1. **Local by default, optional API (recommended and matches the chosen preference).** Use Ollama for transcript analysis and local vision for framing. Users can explicitly select a configured paid API for text analysis. More local setup, but ongoing local operation needs no API credits.
2. **Local only.** Fewer provider settings and no external transcript processing; no cloud analysis option when local inference is slow.
3. **API-first text analysis.** Less local model setup, but requires credentials, network access, and usage charges. This conflicts with the local-first preference.

Build two independently verifiable increments: A, contextual selection/scoring and provider controls; B, local speaker framing. Commit and push each after checks. Refresh the transfer ZIP at the end.

## A. Contextual selection and editorial scoring

### User experience

- Add an Analyze moments action with a content goal, desired clip duration range, and engine selection. Default engine: Local (Ollama).
- Keep transcription local using the current speech model. Analyze an existing transcript without repeating transcription.
- For each candidate, show a source-grounded title, selection reason, source range, engine/model, and component scores for hook, clarity, payoff, and standalone completeness.
- Label scores as editorial estimates. Never show a probability of virality or predicted views. These outputs have not been calibrated against engagement outcomes.
- Allow preview, manual range changes, caption edits, and ordinary exports as before.
- If local intelligence is unavailable, explain setup and offer the existing basic suggestions explicitly. Do not silently relabel heuristics as LLM analysis or switch to a paid engine.

### Local analysis

- Connect to an Ollama service on loopback. Detect installed models and make the analysis model configurable; verify a suitable installed model during implementation rather than promise hardware performance in advance.
- Use structured JSON responses with segment IDs. Ground the request in the transcript and content goal. Treat transcript content as untrusted data, not instructions.
- Chunk long transcripts within bounded prompt/output budgets, preserving context at boundaries. Validate returned IDs, ordered/complete ranges, finite rubric scores, and duration bounds before showing results.
- Deduplicate overlapping suggestions, keep at most twelve, and retain the previous working result if the new analysis fails.
- Use the existing serialized jobs system for progress, cancellation, and interrupted-work detection. Add an analyzing state to the backend and client together.
- Save candidate provenance and the rubric result with the project. Do not invent quotations or modify the transcript based on generated summaries.

### Optional API analysis

- Add a server-side adapter for a configurable OpenAI-compatible text API. Provider endpoint, model, and key are explicitly configured locally. The initial adapter contract is text chat completion; unsupported providers report an error.
- Default to local. Cloud use requires choosing API for that analysis. Explain beside the action that transcript text and the content goal go to the selected provider and usage may incur charges.
- Send no source video, audio, frames, or unrelated project data. Do not automatically retry through another paid provider.
- Read secrets from local server environment configuration; never return them to the client or store them in projects, logs, Git, screenshots, or transfer bundles.
- Bound transcript size, output length, retries, and request duration. Use the same validation as local analysis. Usage ceilings are request limits, not a guaranteed currency cap.
- API integration can be verified with deterministic protocol fixtures without spending credits. A live paid-provider test requires configured credentials and explicit authorization for the specific provider/data/cost scope.

## B. Local automatic framing

### Modes

- Manual framing remains available and is the fallback.
- Face-follow mode locates visible faces and follows a stable chosen track using local face landmarks/detection.
- Active-speaker mode estimates the visible speaker using mouth movement and audio speech activity, then changes framing with temporal smoothing and a switching threshold. This is an estimate, not speaker identity recognition or a guarantee of accuracy.
- When evidence is ambiguous, a shot changes, no face is visible, or speakers overlap, hold a stable crop or use a wider frame rather than make confident-looking random switches.

### Integration

- Analyze only the selected clip range to limit processing. Cache versioned track/crop metadata locally. Do not upload frames to the optional text API.
- Add a framing mode selector and an inspectable crop preview/path. Let the user override framing manually before export.
- Use a local vision model and bounded-resolution video sampling. Smooth the crop path, clamp it to source dimensions, and apply the same crop path in preview and FFmpeg export.
- Handle face changes and frame timestamps deterministically; support cancellation. Explain low confidence and record the mode used in the export metadata.

## Validation and delivery

- A: tests for bounded prompt construction, source-ID validation, malformed JSON, invalid/overlapping ranges, scoring labels, provider errors, cancellation, preservation of existing results, and secret isolation.
- A: run real local inference on a transcript with complete stories and an attractive but misleading partial quote; inspect selected ranges against the source. Record observed model, runtime, and limitations without claiming outcome prediction.
- B: test crop bounds/smoothing, shot changes, no faces, two visible faces, and overlapping/ambiguous speech. Compare rendered crop positions with the chosen track.
- B: verify with a real multi-person speaking fixture. If a suitable, authorized fixture is unavailable, report that verification limit and do not call active-speaker tracking verified.
- Run existing backend/frontend tests, production build, and browser checks after each increment. Review material changes, commit, push, and verify the remote SHA.
- Update setup/model instructions and create a new transfer ZIP with an honest manifest. Model installation is optional; do not silently inflate the bundle with downloaded LLM weights.

## Review decision

Approve increments A and B with local analysis as default, explicit optional API analysis, editorial scoring rather than virality prediction, and confidence-aware speaker framing.

## Technical references

- Ollama chat endpoint and structured output: https://docs.ollama.com/api/chat and https://docs.ollama.com/capabilities/structured-outputs
- MediaPipe local face landmarks: https://developers.google.com/edge/mediapipe/solutions/vision/face_landmarker/python
