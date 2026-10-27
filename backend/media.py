import json
import math
import os
import signal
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
                                       creationflags=(subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP) if os.name == 'nt' else 0,
                                       start_new_session=os.name != 'nt')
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
                if os.name == 'nt':
                    subprocess.run(['taskkill', '/PID', str(process.pid), '/T', '/F'], stdout=subprocess.DEVNULL,
                                   stderr=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW, timeout=10)
                else:
                    os.killpg(process.pid, signal.SIGKILL)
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
        audio = next((s for s in info['streams'] if s['codec_type']=='audio'), {})
        rotation = float(video.get('tags', {}).get('rotate', 0))
        for side in video.get('side_data_list', []):
            if 'rotation' in side:
                rotation = float(side['rotation'])
        sar = video.get('sample_aspect_ratio', '1:1')
        try:
            numerator, denominator = map(float, sar.split(':'))
            sample_aspect = numerator/denominator if denominator else 1.
        except (ValueError, AttributeError):
            sample_aspect = 1.
        return dict(duration=duration, width=width, height=height, videoCodec=video.get('codec_name'),
                    audioCodec=audio.get('codec_name'), pixelFormat=video.get('pix_fmt'), hasAudio=bool(audio),
                    rotation=rotation, sampleAspectRatio=sample_aspect)
    except (KeyError, StopIteration, json.JSONDecodeError):
        raise ValueError('This file does not contain a readable video stream.') from None


def validate_range(start: float, end: float, duration: float):
    if not all(math.isfinite(x) for x in (start, end, duration)) or start < 0 or end > duration + .02 or end - start < .1:
        raise ValueError('Choose a valid start and end within the video (at least 0.1 seconds).')
    if end - start > 180:
        raise ValueError('Keep each clip under three minutes.')


def needs_preview(extension: str, info: dict) -> bool:
    return (extension.lower() != '.mp4' or info.get('videoCodec') != 'h264'
            or info.get('pixelFormat') != 'yuv420p' or info.get('audioCodec') not in {None, 'aac', 'mp3'})


def preview(source: Path, target: Path, cancel: threading.Event):
    run(['ffmpeg', '-v', 'error', '-y', '-i', str(source), '-map', '0:v:0', '-map', '0:a:0?',
         '-vf', "scale=w='min(960,iw)':h=-2:force_divisible_by=2,setsar=1", '-c:v', 'libx264', '-preset', 'veryfast',
         '-crf', '25', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-movflags', '+faststart', str(target)], cancel)


def render(source: Path, target: Path, start: float, end: float, aspect: str, crop: float,
           subtitle: Path | None, cancel: threading.Event, crop_track: list[dict] | None = None):
    filters = []
    if aspect != 'original':
        ratio = '9/16' if aspect == 'vertical' else '1'
        position = crop_expression(crop_track, start) if crop_track else str(crop)
        filters.append(f"crop=w='min(iw,ih*{ratio})':h='min(ih,iw/({ratio}))':x='clip((iw-ow)*({position}),0,iw-ow)':y='(ih-oh)/2'")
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


def crop_expression(points: list[dict], start: float) -> str:
    """Bounded piecewise-linear normalized path; t is relative to input -ss.

    Sum finite clipped ramps rather than deeply nested conditionals. Each ramp
    contributes its delta only over its own segment, including flat segments.
    Preserve double precision for time offsets and durations:
    fixed decimal rounding can turn a valid tiny interval into division by zero.
    """
    if not 2 <= len(points) <= 96:
        raise ValueError('Framing crop path must contain 2 to 96 points.')
    for index, point in enumerate(points):
        if (not all(math.isfinite(point[key]) for key in ('time','crop')) or not 0<=point['crop']<=1
                or (index and point['time']<=points[index-1]['time'])):
            raise ValueError('Framing crop path contains invalid points.')
    terms = [f"{points[0]['crop']:.8f}"]
    for a,b in zip(points,points[1:]):
        delta = b['crop']-a['crop']
        if abs(delta)>1e-8:
            terms.append(f"({delta:.8f})*clip((t-({a['time']-start:.17g}))/{b['time']-a['time']:.17g},0,1)")
    return 'clip('+ '+'.join(terms)+',0,1)'
