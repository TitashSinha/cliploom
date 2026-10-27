import os
import importlib.util
import re
import shutil
import sys
import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import unquote, urlparse

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import captions, intelligence, intelligence_routes, framing, framing_routes, media, speech
from .jobs import Jobs
from .store import ACTIVE, Store

ROOT = Path(__file__).resolve().parents[1]


class Segment(BaseModel):
    start: float
    end: float
    text: str = Field(min_length=1, max_length=2000)


class Transcript(BaseModel):
    segments: list[Segment] = Field(max_length=15000)


class ImportURL(BaseModel):
    url: str = Field(max_length=2048)


class Transcribe(BaseModel):
    model: str = 'tiny'


class Render(BaseModel):
    start: float
    end: float
    aspect: str = 'vertical'
    crop: float = Field(default=.5, ge=0, le=1, allow_inf_nan=False)
    style: str = 'bold'
    captions: bool = True
    title: str = Field(default='My clip', max_length=180)
    framingId: str | None = Field(default=None, max_length=64)


def create_app(data: Path | None = None, models: Path | None = None):
    store = Store(data or Path(os.getenv('CLIPLOOM_DATA', ROOT / 'data')))
    model_root = (models or Path(os.getenv('CLIPLOOM_MODELS', ROOT / 'models'))).resolve()
    max_bytes = int(os.getenv('CLIPLOOM_MAX_MB', '2048')) * 1024 * 1024
    downloader = [sys.executable, '-m', 'yt_dlp'] if importlib.util.find_spec('yt_dlp') else (['yt-dlp'] if shutil.which('yt-dlp') else [])
    jobs = Jobs(store)

    @asynccontextmanager
    async def lifespan(app):
        store.recover()
        yield
        jobs.close()

    app = FastAPI(title='Cliploom', lifespan=lifespan)
    app.state.store = store
    app.state.jobs = jobs
    intelligence_routes.register(app, store, jobs)
    framing_routes.register(app, store, jobs, model_root)

    @app.middleware('http')
    async def local_only(request: Request, call_next):
        host = request.headers.get('host', '').split(':')[0].lower()
        if host not in {'127.0.0.1', 'localhost', 'testserver'}:
            return JSONResponse({'detail': 'Cliploom only accepts localhost requests.'}, 400)
        origin = request.headers.get('origin')
        if origin:
            parsed = urlparse(origin)
            if parsed.scheme != 'http' or parsed.hostname not in {'127.0.0.1', 'localhost'} or parsed.port not in {4173, 5173, 8765}:
                return JSONResponse({'detail': 'This browser origin cannot access Cliploom.'}, 403)
        response = await call_next(request)
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['Referrer-Policy'] = 'no-referrer'
        return response

    @app.exception_handler(KeyError)
    async def missing(request, exc):
        return JSONResponse({'detail': 'Project or file not found.'}, 404)

    @app.exception_handler(ValueError)
    async def invalid(request, exc):
        return JSONResponse({'detail': str(exc)}, 422)

    def available(project_id: str):
        project = store.get(project_id)
        if project['status'] in ACTIVE:
            raise HTTPException(409, 'Wait for the current job or cancel it first.')
        return project

    def source_path(project: dict):
        if not project['source']:
            raise HTTPException(409, 'The source video is not ready yet.')
        path = store.directory(project['id']) / project['source']
        if not path.is_file():
            raise HTTPException(404, 'The source file is missing from this computer.')
        return path

    def finish_import(project_id: str, source: Path, cancel, update):
        info = media.probe(source)
        preview_path = source
        if media.needs_preview(source.suffix, info):
            update('importing', .5, 'Preparing a browser-friendly preview')
            preview_path = source.with_name('preview.mp4')
            try:
                media.preview(source, preview_path, cancel)
            except Exception:
                preview_path.unlink(missing_ok=True)
                raise
        store.update(project_id, source=source.name, preview=preview_path.name, **info)

    @app.get('/api/health')
    def health():
        return dict(name='Cliploom', ffmpeg=bool(shutil.which('ffmpeg')), ffprobe=bool(shutil.which('ffprobe')),
                    downloader=bool(downloader), models={m: speech.ready(model_root, m) for m in speech.MODELS},
                    maxUploadMB=max_bytes//1024//1024, dataDirectory=str(store.root))

    @app.get('/api/projects')
    def listing():
        return [dict(id=p['id'], name=p['name'], duration=p['duration'], createdAt=p['createdAt'], status=p['status'],
                     clips=len(p['renders']), source=p['source'], job=p['job']) for p in store.list()]

    @app.post('/api/projects/upload', status_code=201)
    async def upload(request: Request):
        filename = Path(unquote(request.headers.get('x-filename', 'video.mp4'))).name
        extension = Path(filename).suffix.lower()
        if extension not in {'.mp4', '.mov', '.webm', '.mkv'}:
            raise ValueError('Choose an MP4, MOV, WebM, or MKV video.')
        size = request.headers.get('content-length')
        if size and int(size) > max_bytes:
            raise HTTPException(413, f'Upload limit is {max_bytes//1024//1024} MB.')
        project = store.create(Path(filename).stem or 'Untitled video')
        path = store.directory(project['id']) / ('source' + extension)
        total = 0
        try:
            with path.open('wb') as output:
                async for chunk in request.stream():
                    total += len(chunk)
                    if total > max_bytes:
                        raise HTTPException(413, 'Upload exceeds the configured size limit.')
                    output.write(chunk)
            # Probe outside the event loop; upload stays bounded in memory.
            from starlette.concurrency import run_in_threadpool
            info = await run_in_threadpool(media.probe, path)
            if media.needs_preview(extension, info):
                store.update(project['id'], source=path.name, **info)
                return jobs.submit(project['id'], 'importing', lambda cancel, update: finish_import(project['id'], path, cancel, update))
            return store.update(project['id'], source=path.name, preview=path.name, status='ready', **info)
        except Exception:
            path.unlink(missing_ok=True)
            store.update(project['id'], status='failed', job={'message': 'Import failed. Choose a readable video file.', 'state': 'failed', 'progress': 0})
            raise

    @app.post('/api/projects/url', status_code=201)
    def import_url(payload: ImportURL):
        parsed = urlparse(payload.url)
        if parsed.scheme != 'https' or parsed.hostname not in {'youtube.com', 'www.youtube.com', 'm.youtube.com', 'youtu.be'} or parsed.username or parsed.password or parsed.port:
            raise ValueError('Use a public HTTPS YouTube video link, or upload a video file.')
        if not downloader:
            raise HTTPException(409, 'yt-dlp is missing. Install it or upload a file.')
        project = store.create('YouTube video')
        directory = store.directory(project['id'])
        def operation(cancel, update):
            media.run([*downloader, '--ignore-config', '--no-playlist', '--no-progress', '--js-runtimes', 'node', '--socket-timeout', '15', '--retries', '2', '--no-write-info-json', '--no-write-thumbnail',
                       '--max-filesize', str(max_bytes), '--match-filter', 'duration <= 7200', '--restrict-filenames',
                       '-f', 'bv*[height<=1080]+ba/b[height<=1080]', '--merge-output-format', 'mp4',
                       '-o', str(directory / 'source.%(ext)s'), '--', payload.url], cancel)
            sources = [p for p in directory.glob('source.*') if p.suffix in {'.mp4', '.mkv', '.webm', '.mov'}]
            if not sources:
                raise ValueError('No video was downloaded. Check the link, duration, and size limit.')
            source = sources[0]
            if source.stat().st_size > max_bytes:
                source.unlink()
                raise ValueError('Downloaded video exceeds the configured file limit.')
            finish_import(project['id'], source, cancel, update)
        return jobs.submit(project['id'], 'importing', operation)

    @app.get('/api/projects/{project_id}')
    def get_project(project_id: str):
        return store.get(project_id)

    @app.get('/api/projects/{project_id}/media')
    def get_media(project_id: str):
        project = store.get(project_id)
        source = source_path(project)
        if not project.get('videoCodec'):
            project = store.update(project_id, **media.probe(source))
        if project.get('preview'):
            path = store.directory(project_id) / project['preview']
            if not path.is_file():
                raise HTTPException(409, 'Preview is not ready yet.')
        elif media.needs_preview(source.suffix, project):
            raise HTTPException(409, 'This video needs a browser preview. Re-import it to prepare one.')
        else:
            path = source
        return FileResponse(path)

    @app.put('/api/projects/{project_id}/transcript')
    def save_transcript(project_id: str, payload: Transcript):
        project = available(project_id)
        segments = captions.validate_segments([s.model_dump() for s in payload.segments], project['duration'])
        return store.update(project_id, transcript=segments, candidates=intelligence.basic_candidates(segments, project['duration']), analysis=intelligence.provenance('basic', None, 'Basic transcript suggestions', 15, 60))

    @app.post('/api/projects/{project_id}/srt')
    async def import_srt(project_id: str, request: Request):
        project = available(project_id)
        content = bytearray()
        async for chunk in request.stream():
            content.extend(chunk)
            if len(content) > 2_000_000:
                raise HTTPException(413, 'Keep caption files below 2 MB.')
        try:
            segments = captions.parse_srt(content.decode('utf-8-sig'), project['duration'])
        except UnicodeDecodeError:
            raise ValueError('Save the SRT file with UTF-8 encoding.') from None
        return store.update(project_id, transcript=segments, candidates=intelligence.basic_candidates(segments, project['duration']), analysis=intelligence.provenance('basic', None, 'Basic transcript suggestions', 15, 60))

    @app.post('/api/projects/{project_id}/transcribe', status_code=202)
    def transcribe(project_id: str, payload: Transcribe):
        project = available(project_id)
        source = source_path(project)
        if not project.get('hasAudio'):
            raise HTTPException(409, 'This video has no audio. Import SRT captions or trim manually.')
        if not speech.ready(model_root, payload.model):
            raise HTTPException(409, 'Speech model is missing. Run the setup command in Settings, then retry.')
        def operation(cancel, update):
            result = speech.transcribe(source, model_root, payload.model, cancel, update)
            # Whisper occasionally extends the last segment beyond container duration.
            result = [dict(s, end=min(s['end'], project['duration'])) for s in result if s['start'] < project['duration']]
            result = captions.validate_segments(result, project['duration'])
            update('suggesting', .95, 'Finding complete thoughts and hook language')
            store.update(project_id, transcript=result, candidates=intelligence.basic_candidates(result, project['duration']), analysis=intelligence.provenance('basic', None, 'Basic transcript suggestions', 15, 60))
        return jobs.submit(project_id, 'transcribing', operation)

    @app.post('/api/projects/{project_id}/cancel')
    def cancel(project_id: str):
        store.get(project_id)
        jobs.cancel(project_id)
        return {'message': 'Cancellation requested'}

    @app.post('/api/projects/{project_id}/render', status_code=202)
    def render(project_id: str, payload: Render):
        with jobs.lock, store.lock:
            project = available(project_id)
            source = source_path(project)
            media.validate_range(payload.start, payload.end, project['duration'])
            if payload.aspect not in {'vertical', 'square', 'original'} or payload.style not in {'plain', 'bold', 'karaoke'}:
                raise ValueError('Choose a supported aspect ratio and caption style.')
            crop_track = None
            if payload.framingId:
                crop_track = framing.validate_cached(project.get('framing'),payload.framingId,source,media.probe(source),
                                                     payload.start,payload.end,payload.aspect)
            render_id = uuid.uuid4().hex
            directory = store.directory(project_id)
            target = directory / f'{render_id}.mp4'
            subtitle = directory / f'{render_id}.ass'
            def operation(cancel, update):
                try:
                    caption_path = None
                    if payload.captions and project['transcript']:
                        subtitle.write_text(captions.build_ass(project['transcript'], payload.start, payload.end, payload.style), encoding='utf-8-sig')
                        caption_path = subtitle
                    if crop_track:
                        media.render(source, target, payload.start, payload.end, payload.aspect, payload.crop, caption_path, cancel, crop_track)
                    else:
                        media.render(source, target, payload.start, payload.end, payload.aspect, payload.crop, caption_path, cancel)
                    if cancel.is_set():
                        raise media.Cancelled()
                    result = dict(id=render_id, filename=target.name, title=payload.title, **payload.model_dump(exclude={'title'}), **media.probe(target))
                    if crop_track:
                        result['framingMode'] = project['framing']['mode']
                        result['framingAnalysisVersion'] = project['framing']['analysisVersion']
                    with jobs.lock, store.lock:
                        current = store.get(project_id)
                        jobs.publish(project_id,cancel,renders=[*current['renders'],result])
                except Exception:
                    target.unlink(missing_ok=True)
                    raise
                finally:
                    subtitle.unlink(missing_ok=True)
            return jobs.submit(project_id, 'rendering', operation)

    @app.get('/api/projects/{project_id}/exports/{render_id}')
    def download(project_id: str, render_id: str):
        project = store.get(project_id)
        result = next((r for r in project['renders'] if r['id'] == render_id), None)
        if not result:
            raise KeyError('Export not found')
        path = store.directory(project_id) / result['filename']
        if not path.is_file():
            raise KeyError('Export file missing')
        filename = re.sub(r'[^\w .-]', '', result['title'])[:100] or 'clip'
        return FileResponse(path, media_type='video/mp4', filename=filename+'.mp4', content_disposition_type='attachment')

    if (ROOT / 'dist').exists():
        app.mount('/', StaticFiles(directory=ROOT / 'dist', html=True), name='frontend')
    return app


app = create_app()
