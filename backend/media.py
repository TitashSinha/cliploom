import json
import math
import shutil
import subprocess
import tempfile
import threading
from pathlib import Path


class Cancelled(Exception):
    pass


def run(command: list[str], cancel: threading.Event | None = None, timeout: int = 3600) -> str:
    """Use argument arrays, bound memory use, and terminate owned subprocesses."""
    with tempfile.TemporaryFile() as output:
        try:
            process = subprocess.Popen(command, stdout=output, stderr=subprocess.STDOUT,
                                       creationflags=subprocess.CREATE_NO_WINDOW if hasattr(subprocess, 'CREATE_NO_WINDOW') else 0)
        except FileNotFoundError:
            raise ValueError(f'{command[0]} is not installed or is missing from PATH.') from None
        import time
        deadline = time.monotonic() + timeout
        try:
            while process.poll() is None:
                if cancel and cancel.wait(.15):
                    raise Cancelled('Cancelled')
                if not cancel:
                    time.sleep(.15)
                if time.monotonic() > deadline:
                    raise ValueError('Processing timed out. Try a shorter source video.')
        finally:
            if process.poll() is None:
                process.kill()
                process.wait()
        output.seek(0)
        text = output.read(128_000).decode('utf-8', errors='replace')
        if process.returncode:
            raise ValueError(text[-1800:].strip() or 'Media processing failed')
        return text


def probe(path: Path) -> dict:
    try:
        info = json.loads(run(['ffprobe', '-v', 'error', '-show_format', '-show_streams', '-of', 'json', str(path)], timeout=30))
        video = next(stream for stream in info['streams'] if stream['codec_type'] == 'video')
        duration = float(info['format'].get('duration') or video.get('duration') or 0)
        width, height = int(video['width']), int(video['height'])
        if not math.isfinite(duration) or duration <= 0 or width <= 0 or height <= 0:
            raise ValueError('Video has invalid dimensions or duration.')
        if duration > 7200:
            raise ValueError('Please use a video no longer than two hours.')
        return dict(duration=duration, width=width, height=height,
                    hasAudio=any(s['codec_type'] == 'audio' for s in info['streams']))
    except (KeyError, StopIteration, json.JSONDecodeError):
        raise ValueError('This file does not contain a readable video stream.') from None


def validate_range(start: float, end: float, duration: float):
    if not all(math.isfinite(x) for x in (start, end, duration)) or start < 0 or end > duration + .02 or end - start < .1:
        raise ValueError('Choose a valid start and end within the video (at least 0.1 seconds).')
    if end - start > 180:
        raise ValueError('Keep each clip under three minutes.')


def render(source: Path, target: Path, start: float, end: float, aspect: str, crop: float,
           subtitle: Path | None, cancel: threading.Event):
    filters = []
    if aspect != 'original':
        ratio = '9/16' if aspect == 'vertical' else '1'
        filters.append(f"crop=w='min(iw,ih*{ratio})':h='min(ih,iw/({ratio}))':x='(iw-ow)*{crop}':y='(ih-oh)/2'")
    filters.append("scale=w='min(720,iw)':h=-2:force_divisible_by=2,setsar=1")
    if subtitle:
        # FFmpeg filter escaping differs from argument escaping, especially on Windows.
        safe_path = str(subtitle.resolve()).replace('\\', '/').replace(':', r'\:').replace("'", r"\'")
        filters.append(f"ass=filename='{safe_path}'")
    command = ['ffmpeg', '-hide_banner', '-loglevel', 'error', '-y', '-ss', str(start), '-i', str(source),
               '-t', str(end-start), '-map', '0:v:0', '-map', '0:a:0?', '-vf', ','.join(filters),
               '-c:v', 'libx264', '-preset', 'fast', '-crf', '21', '-pix_fmt', 'yuv420p',
               '-c:a', 'aac', '-b:a', '160k', '-movflags', '+faststart', str(target)]
    run(command, cancel)
