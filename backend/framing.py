"""Bounded local face/speaker framing. Optional vision dependencies are imported on demand."""
import importlib.util
import math
import os
import tempfile
import threading
import uuid
import wave
from pathlib import Path

from . import media

ANALYSIS_VERSION = 'landmarks-motion-v2'
MAX_POINTS = 96
SAMPLE_HZ = 4
MAX_DIMENSION = 640


def model_path(root=None):
    return Path(root or os.getenv('CLIPLOOM_MODELS', Path(__file__).resolve().parents[1] / 'models')) / 'vision' / 'face_landmarker.task'


def status(root=None):
    missing = [name for name in ('av', 'mediapipe', 'numpy') if importlib.util.find_spec(name) is None]
    ready = model_path(root).is_file()
    result = dict(available=not missing, modelReady=ready)
    if missing:
        result['error'] = 'Install optional local framing dependencies using the vision setup command. Manual framing remains available.'
    elif not ready:
        result['error'] = 'Local face model is missing. Run the vision setup command, then retry.'
    return result


def check_cancel(cancel):
    if cancel.is_set():
        raise media.Cancelled()


def source_metadata(source, info):
    stat = source.stat()
    return dict(filename=source.name, size=stat.st_size, mtimeNs=stat.st_mtime_ns,
                width=info['width'], height=info['height'], duration=info['duration'], rotation=info.get('rotation', 0), sampleAspectRatio=info.get('sampleAspectRatio', 1))


def check_orientation(info):
    if abs(float(info.get('rotation', 0))) % 360 > .01:
        raise ValueError('Automatic framing does not support rotated video yet. Export an upright copy and re-import it, or use manual framing.')
    if abs(float(info.get('sampleAspectRatio', 1)) - 1) > .001:
        raise ValueError('Automatic framing requires square pixels. Export a square-pixel copy and re-import it, or use manual framing.')


def validate_cached(track, framing_id, source, info, start, end, aspect):
    error = 'Saved framing is stale or invalid. Analyze framing again for this source, range, and aspect.'
    if (not isinstance(track, dict) or track.get('id') != framing_id or track.get('version') != 1
            or track.get('analysisVersion') != ANALYSIS_VERSION or track.get('source') != source_metadata(source, info)
            or track.get('start') != start or track.get('end') != end or track.get('aspect') != aspect
            or track.get('mode') not in {'face', 'speaker'} or aspect not in {'vertical', 'square'}):
        raise ValueError(error)
    check_orientation(info)
    points = track.get('points')
    if not isinstance(points, list) or not 2 <= len(points) <= MAX_POINTS:
        raise ValueError(error)
    previous = -math.inf
    for point in points:
        if not isinstance(point, dict):
            raise ValueError(error)
        values = [point.get(k) for k in ('time', 'crop', 'confidence')]
        if any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) for v in values):
            raise ValueError(error)
        t, crop, confidence = values
        if not start <= t <= end or t <= previous or not 0 <= crop <= 1 or not 0 <= confidence <= 1:
            raise ValueError(error)
        previous = t
    if points[0]['time'] != start or points[-1]['time'] != end:
        raise ValueError(error)
    return points


def presentation_origin(container):
    """Return the input origin used by FFmpeg's presentation-relative input seek.

    Container start includes audio/video offsets; zeroing only the video stream
    would desynchronize it from the preview and selected-range VAD. When absent,
    allow zero only if every audio/video stream explicitly starts at zero.
    Ambiguous origins require re-import rather than silently tracking other frames.
    """
    if container.start_time is not None:
        origin = container.start_time / 1_000_000  # libav AV_TIME_BASE units
        if math.isfinite(origin):
            return origin
    else:
        streams = [s for s in container.streams if s.type in {'audio', 'video'}]
        if streams and all(s.start_time == 0 for s in streams):
            return 0.
    raise ValueError("Automatic framing cannot determine this video's presentation timeline. "
                     'Export a fresh copy and re-import it, or use manual framing.')


def choose_path(samples, start, end, mode, aspect, fallback, width, height, cancel):
    """Match face tracks, require temporal mouth evidence, and hold on uncertainty.

    Crop is CSS object-position: (face_x*width - crop_width/2)/(width-crop_width).
    Each output knot is shared by preview and export; all interpolation is linear.
    """
    ratio = 9/16 if aspect == 'vertical' else 1
    crop_width = min(width, height*ratio)
    position = min(1., max(0., fallback))
    tracks, next_id = {}, 0
    selected = pending = None
    pending_since = None
    last_time = start
    shot_until = start
    points = [dict(time=start, crop=position, confidence=0.)]
    confident = fallback_count = shots = total = 0
    for sample in samples:
        check_cancel(cancel)
        now = float(sample['time'])
        if now < start or now >= end or now < last_time:
            continue
        total += 1
        if sample.get('shot'):
            tracks.clear()
            selected = pending = None
            pending_since = None
            shot_until = now + .5
            shots += 1
        tracks = {key: value for key, value in tracks.items() if now-value['time'] <= .8}
        unmatched = set(tracks)
        visible = []
        for face in sample['faces'][:4]:
            candidates = [(math.hypot(face['x']-tracks[key]['x'], face['y']-tracks[key]['y']), key) for key in unmatched]
            distance, key = min(candidates, default=(math.inf, None))
            if distance > .18:
                key = next_id; next_id += 1
                old = None
            else:
                unmatched.remove(key)
                old = tracks[key]
            mouth = face['mouth']
            # Open mouths alone carry no motion evidence. A gap invalidates the old sample.
            motion = (.65*old['motion'] + .35*abs(mouth-old['mouth'])) if old and now-old['time'] <= .5 else 0.
            tracks[key] = dict(face, time=now, first=old['first'] if old else now, motion=motion)
            visible.append(key)
        winner, confidence = None, 0.
        if now >= shot_until:
            if mode == 'face' and visible:
                winner = selected if selected in visible else max(visible, key=lambda key: tracks[key]['width']*tracks[key]['height'])
                if now-tracks[winner]['first'] >= .25:
                    confidence = .8
                else:
                    winner = None
            elif mode == 'speaker' and sample.get('speech'):
                ranked = sorted(visible, key=lambda key: tracks[key]['motion'], reverse=True)
                if ranked:
                    best = tracks[ranked[0]]['motion']
                    second = tracks[ranked[1]]['motion'] if len(ranked)>1 else 0.
                    # Overlap/weak separation deliberately produces no new target.
                    if best >= .012 and best-second >= .008 and best >= 1.5*second:
                        winner = ranked[0]
                        confidence = min(.95, .6+.35*(best-second)/(best+.001))
        if winner is not None:
            if winner != selected:
                if pending != winner:
                    pending, pending_since = winner, now
                if now-pending_since >= .5:
                    selected = winner
                else:
                    confidence = 0.
            else:
                pending = None
        else:
            pending, pending_since = None, None
        if confidence and winner == selected:
            target = (tracks[selected]['x']*width-crop_width/2)/(width-crop_width) if width>crop_width else .5
            target = min(1., max(0., target))
            dt = max(0., now-last_time)
            # Limit motion to 35% of the available horizontal crop travel per second.
            position += min(.35*dt, max(-.35*dt, target-position))
            confident += 1
        else:
            confidence = 0.
            fallback_count += 1
        # Keep full PTS precision: rounding can move a boundary sample before start.
        point = dict(time=now, crop=round(position, 6), confidence=round(confidence, 4))
        if points[-1]['time'] == point['time']:
            points[-1] = point
        else:
            points.append(point)
        last_time = now
    points.append(dict(time=end, crop=round(position, 6), confidence=points[-1]['confidence']))
    # Deterministic bounded knots avoid Windows command-line and FFmpeg expression limits.
    points = compact_points(points)
    return points, dict(samples=total, confidentSamples=confident, fallbackSamples=fallback_count, shotChanges=shots,
                        message=(('No confident visible speaker was identified. ' if mode=='speaker' else 'No confident visible face was identified. ') if not confident else 'Estimated visible speaker from temporal mouth motion and local speech activity. ' if mode=='speaker' else 'Followed a stable visible face. ')
                        + 'Low-confidence samples hold the previous crop; inspect the preview before exporting.')


def compact_points(points):
    """Keep the largest linear-interpolation errors first, preserving short pans.

    Unlike uniform decimation, a brief motion/hold transition survives a long
    otherwise static selection. No more than MAX_POINTS knots leave analysis.
    """
    if len(points) <= MAX_POINTS:
        return points
    import heapq
    def segment(a, b):
        if b-a < 2:
            return None
        left, right = points[a], points[b]
        def error(index):
            fraction = (points[index]['time']-left['time'])/(right['time']-left['time'])
            expected = left['crop']+(right['crop']-left['crop'])*fraction
            return abs(points[index]['crop']-expected)
        middle = max(range(a+1,b),key=error)
        return (-error(middle),a,b,middle)
    keep = {0,len(points)-1}
    queue = [segment(0,len(points)-1)]
    while queue and len(keep)<MAX_POINTS:
        negative_error,a,b,middle = heapq.heappop(queue)
        if -negative_error < .0025:
            break
        keep.add(middle)
        for left,right in ((a,middle),(middle,b)):
            next_segment = segment(left,right)
            if next_segment:
                heapq.heappush(queue,next_segment)
    return [points[index] for index in sorted(keep)]


def speech_intervals(source, start, end, cancel):
    """Actual local Silero VAD; never treat RMS/sound as speech."""
    check_cancel(cancel)
    import numpy as np
    from faster_whisper.vad import get_speech_timestamps
    with tempfile.TemporaryDirectory(prefix='cliploom-vad-') as temp:
        wav = Path(temp)/'speech.wav'
        media.run(['ffmpeg','-v','error','-y','-ss',str(start),'-i',str(source),'-t',str(end-start),
                   '-vn','-ac','1','-ar','16000','-c:a','pcm_s16le',str(wav)],cancel,timeout=120)
        with wave.open(str(wav),'rb') as audio:
            samples = np.frombuffer(audio.readframes(180*16000+1),dtype=np.int16).astype(np.float32)/32768.
        check_cancel(cancel)
        intervals = get_speech_timestamps(samples, sampling_rate=16000)
        check_cancel(cancel)
        return [(start+s['start']/16000.,start+s['end']/16000.) for s in intervals]


def analyze(source, info, start, end, mode, aspect, crop, models=None, *, cancel, update):
    media.validate_range(start,end,info['duration'])
    check_orientation(info)
    check_cancel(cancel)
    available = status(models)
    if not available['available'] or not available['modelReady']:
        raise ValueError(available['error'])
    import av
    import mediapipe as mp
    import numpy as np
    from mediapipe.tasks import python
    from mediapipe.tasks.python import vision
    metadata = source_metadata(source,info)
    intervals = []
    warning = None
    if mode=='speaker':
        if info.get('hasAudio'):
            update('tracking',.04,'Detecting local speech activity')
            try:
                intervals = speech_intervals(source,start,end,cancel)
            except media.Cancelled:
                raise
            except (ImportError, RuntimeError, ValueError, OSError) as exc:
                warning = 'Local speech activity was unavailable; held the manual crop instead of guessing a speaker.'
        else:
            warning = 'This video has no audio; held the manual crop instead of guessing a speaker.'
    options = vision.FaceLandmarkerOptions(base_options=python.BaseOptions(model_asset_path=str(model_path(models))),
                running_mode=vision.RunningMode.VIDEO,num_faces=4,output_face_blendshapes=True,
                min_face_detection_confidence=.5,min_face_presence_confidence=.5,min_tracking_confidence=.5)
    samples = []
    with vision.FaceLandmarker.create_from_options(options) as detector, av.open(str(source)) as container:
        stream = container.streams.video[0]
        origin = presentation_origin(container)
        # PyAV seeks/decodes raw stream PTS; UI, VAD and FFmpeg input -ss use
        # seconds relative to the container origin (which may precede video).
        container.seek(math.floor((start+origin) / float(stream.time_base)),stream=stream,backward=True)
        next_time, previous, timestamp = start, None, -1
        for frame in container.decode(stream):
            check_cancel(cancel)
            if frame.time is None:
                continue
            now = float(frame.time)-origin
            if now >= end:
                break
            if now < start or now < next_time-.0001:
                continue
            if len(samples)>=math.ceil((end-start)*SAMPLE_HZ)+1:
                break
            scale = min(1.,MAX_DIMENSION/max(frame.width,frame.height))
            rgb = frame.reformat(width=max(2,int(frame.width*scale)),height=max(2,int(frame.height*scale)),format='rgb24').to_ndarray()
            thumbnail = rgb[::max(1,rgb.shape[0]//24),::max(1,rgb.shape[1]//32)].astype(np.float32)/255.
            shot = previous is not None and previous.shape==thumbnail.shape and float(np.mean(np.abs(thumbnail-previous)))>.23
            previous = thumbnail
            timestamp = max(timestamp+1,round((now-start)*1000))
            result = detector.detect_for_video(mp.Image(image_format=mp.ImageFormat.SRGB,data=np.ascontiguousarray(rgb)),timestamp)
            faces = []
            for landmarks, blend in zip(result.face_landmarks,result.face_blendshapes):
                xs,ys = [p.x for p in landmarks],[p.y for p in landmarks]
                jaw = next((b.score for b in blend if b.category_name=='jawOpen'),0.)
                faces.append(dict(x=(min(xs)+max(xs))/2,y=(min(ys)+max(ys))/2,width=max(xs)-min(xs),height=max(ys)-min(ys),mouth=jaw))
            samples.append(dict(time=now,faces=faces,shot=bool(shot),speech=any(a<=now<=b for a,b in intervals)))
            next_time = now+1/SAMPLE_HZ
            update('tracking',.12+.83*(now-start)/(end-start),'Tracking local faces and estimating motion')
    check_cancel(cancel)
    if not samples:
        raise ValueError('No video frames were decoded in the selected range. Adjust the range or re-import this video.')
    points, summary = choose_path(samples,start,end,mode,aspect,crop,info['width'],info['height'],cancel)
    if source_metadata(source,media.probe(source))!=metadata:
        raise ValueError('Source changed during framing. Retry; the previous framing is safe.')
    return dict(version=1,analysisVersion=ANALYSIS_VERSION,id=uuid.uuid4().hex,start=start,end=end,mode=mode,aspect=aspect,
                points=points,summary=summary,source=metadata,sampleHz=SAMPLE_HZ,maxDimension=MAX_DIMENSION,
                speechActivity='silero-vad' if mode=='speaker' and not warning else 'unavailable' if mode=='speaker' else 'not-needed',
                warnings=[warning] if warning else [],interpolation='linear',fallbackCrop=crop)
