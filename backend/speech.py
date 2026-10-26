import os
import threading
from pathlib import Path

from .media import Cancelled

MODELS = ('tiny', 'base', 'small')
_cached = {}


def ready(root: Path, name: str) -> bool:
    return name in MODELS and (root / name / 'model.bin').is_file()


def transcribe(source: Path, models: Path, name: str, cancel: threading.Event, progress):
    if not ready(models, name):
        raise ValueError('Speech model is missing. Run the model setup command in Settings.')
    from faster_whisper import WhisperModel
    key = str(models / name)
    if key not in _cached:
        _cached.clear()
        _cached[key] = WhisperModel(key, device='cpu', compute_type='int8', cpu_threads=min(8, os.cpu_count() or 4), local_files_only=True)
    if cancel.is_set():
        raise Cancelled()
    segments, info = _cached[key].transcribe(str(source), beam_size=3, vad_filter=True)
    result = []
    for segment in segments:
        if cancel.is_set():
            raise Cancelled()
        text = segment.text.strip()
        if text and segment.end > segment.start:
            result.append(dict(start=segment.start, end=segment.end, text=text))
        progress('transcribing', min(.92, segment.end / max(info.duration, 1)), f'Transcribing {segment.end:.0f}s of {info.duration:.0f}s')
    if not result:
        raise ValueError('No speech was detected. You can import captions or trim the video manually.')
    return result
