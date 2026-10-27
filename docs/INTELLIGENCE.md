# Local intelligence and optional API analysis

## Local clip analysis

Cliploom can analyze a saved transcript with an installed local Ollama model. It proposes source-bound clips, explains the selections, and scores hook, clarity, payoff, and standalone completeness. These are editorial estimates, not probabilities of virality or predicted views. Review the source and edit the cut before publishing.

Install the optional dependencies and face-landmark model:

```powershell
.\scripts\setup-intelligence.ps1
```

Install Ollama from https://ollama.com/download/windows if it is not already available. Then download the default local model:

```powershell
.\scripts\setup-intelligence.ps1 -PullModel
```

This installs `qwen3.5:4b` (about 3.3 GB). It is separate from Whisper, which transcribes audio, and the smaller face-landmark model. The Ollama runtime itself requires additional disk space. Model download is a one-time network operation; inference runs locally. An NVIDIA GPU can accelerate it, but speed and memory requirements depend on your model and hardware.

The supplied start helper launches an available Ollama executable on loopback with cloud features disabled. It can reuse a service you have already started. On this development PC, the verified portable runtime and LLM weights are in the sibling `cliploom-runtime` directory. They are deliberately excluded from Git and the transfer ZIP.

For another installed local model, choose it in Cliploom Settings or configure `CLIPLOOM_ANALYSIS_MODEL` before starting the server. `CLIPLOOM_OLLAMA_URL` can select another loopback Ollama endpoint. Remote/cloud Ollama models are excluded from the local model picker.

In the studio, save any transcript edits, choose a content goal and duration range, then use **Analyze moments**. The model chooses from prevalidated consecutive source ranges; Cliploom validates the returned choices and scores. Invalid proposals are discarded without extending or inventing cuts. If analysis fails, your previous suggestions stay available. **Basic suggestions** is a separate, explicitly labelled heuristic option when you do not want to use an LLM.

## Optional paid text API

API analysis is optional and never an automatic fallback. It requires a trusted provider supporting the standard chat-completions JSON response contract, a model, and a key. Provider-specific restrictions may require another adapter; the initial integration is not claimed compatible with every API/model.

Stop the running Cliploom server, then start a session using:

```powershell
.\scripts\start-with-api.ps1 -BaseUrl 'https://your-provider.example/v1' -Model 'your-model'
```

Replace the example URL/model with your provider's documented settings. The script prompts for the key with masked input, passes it only in the local server environment, and restores the calling environment when the server exits. It does not save the key to a file or to command history. Keep credentials out of Git and project folders.

Alternatively set `CLIPLOOM_API_BASE_URL`, `CLIPLOOM_API_MODEL`, and `CLIPLOOM_API_KEY` in the server's environment using your preferred secret-management method. Refresh Intelligence status after restarting.

The studio still defaults to Local. For a paid analysis you must select API and explicitly agree to send the transcript/content goal to the displayed provider. Usage may incur charges. No source video, audio, frames, or unrelated project files are sent. Requests are bounded and have no automatic retries or paid fallback. Token/request limits are not a guaranteed currency spending cap; use your provider's own billing controls as needed.

API credentials are not returned to the browser, included in project metadata, or bundled for transfer. The paid protocol is covered with deterministic fixtures. A live paid-provider test requires separately configured credentials and explicit approval of provider, data, and cost scope.

## Local automatic framing

Manual crop always remains available. Face-following uses local landmarks and stable face tracks. Speaker mode estimates the speaking face using temporal mouth movement and local speech activity, then smooths the crop path. It does not identify people or guarantee correct speaker attribution. Multiple speakers, occluded faces, camera cuts, and background motion can reduce confidence.

Analyze only the selected clip range. Inspect the resulting crop preview/path before exporting. Uncertain frames use a stable fallback instead of arbitrary rapid switching. Changing the cut, aspect ratio, or choosing a manual override invalidates use of the old path. Preview and export consume the same recorded crop points.

Vision weights live at `models/vision/face_landmarker.task`, under `CLIPLOOM_MODELS` when configured. Missing optional packages/models leave basic editing and manual framing usable. The model setup script uses a pinned official model URL and verifies SHA-256 before installation.

## Bounds and troubleshooting

- Local/API text analysis has input/output, chunk-count, response-byte, per-request, and overall time limits. Extremely long/dense transcripts may need shorter source material or split captions. No transcript section is silently skipped to fit a budget.
- Processing is serialized. Cancel a job or wait before starting another on the same project. Restart-interrupted work can be retried.
- Missing local model: install/pull it, start Ollama, then refresh status. The app will not silently use an API.
- Invalid model output: retry, adjust the goal/duration range, or choose Basic suggestions. Previous saved results are preserved.
- API unavailable/configuration error: confirm your provider contract and environment settings. The app does not print the provider's error body or your key.
- Uncertain framing: inspect the crop, use face-follow/manual framing, or choose a wider aspect. Automatic framing is an aid, not a substitute for reviewing the export.
