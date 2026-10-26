import subprocess
import threading
import time

import pytest
from fastapi.testclient import TestClient

from backend.app import create_app
from backend.jobs import Jobs
from backend.store import Store


@pytest.fixture
def client(tmp_path):
    with TestClient(create_app(tmp_path / 'data', tmp_path / 'models')) as client:
        yield client


def test_local_service_blocks_untrusted_browser_origins(client):
    assert client.get('/api/health').status_code == 200
    assert client.get('/api/health', headers={'host': 'evil.example'}).status_code == 400
    assert client.post('/api/projects/url', headers={'origin': 'https://evil.example'}, json={'url': 'https://youtu.be/abc'}).status_code == 403


def test_bad_upload_and_url_do_not_create_usable_projects(client):
    assert client.post('/api/projects/upload', content=b'fake', headers={'x-filename': 'bad.mp4'}).status_code == 422
    assert client.post('/api/projects/url', json={'url': 'http://127.0.0.1/private'}).status_code == 422
    assert client.get('/api/projects/' + 'a'*32).status_code == 404


def test_upload_caption_validation_and_missing_model(client, tmp_path):
    source = tmp_path / 'source.mp4'
    subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'color=s=320x180:d=3', '-f', 'lavfi', '-i', 'sine=duration=3', '-shortest', '-y', str(source)], check=True)
    response = client.post('/api/projects/upload', content=source.read_bytes(), headers={'x-filename': 'Episode.mp4'})
    assert response.status_code == 201
    project = response.json()
    url = '/api/projects/' + project['id']
    assert project['duration'] == pytest.approx(3, abs=.1)
    assert client.get(url + '/media', headers={'range': 'bytes=0-99'}).status_code == 206
    # Projects created before codec/preview metadata was added remain playable.
    client.app.state.store.update(project['id'], videoCodec=None, preview=None)
    assert client.get(url + '/media').status_code == 200
    assert client.put(url + '/transcript', json={'segments': [{'start': 0, 'end': 5, 'text': 'bad'}]}).status_code == 422
    valid = client.put(url + '/transcript', json={'segments': [{'start': 0, 'end': 2, 'text': 'A good thought.'}]})
    assert valid.status_code == 200
    assert client.post(url + '/render', json={'start': 2, 'end': 1}).status_code == 422
    response = client.post(url + '/transcribe', json={'model': 'tiny'})
    assert response.status_code == 409
    assert 'model' in response.json()['detail'].lower()


def test_queue_cancels_and_prevents_overlapping_project_jobs(tmp_path):
    store = Store(tmp_path)
    project = store.create('Queue fixture')
    jobs = Jobs(store)
    entered = threading.Event()
    def wait(cancel, update):
        entered.set()
        cancel.wait(3)
        from backend.media import Cancelled
        raise Cancelled()
    jobs.submit(project['id'], 'rendering', wait)
    assert entered.wait(2)
    with pytest.raises(ValueError):
        jobs.submit(project['id'], 'rendering', wait)
    jobs.cancel(project['id'])
    jobs.close()
    assert store.get(project['id'])['status'] == 'cancelled'


def test_restart_marks_abandoned_work_as_retryable(tmp_path):
    store = Store(tmp_path)
    project = store.create('Interrupted')
    store.update(project['id'], status='rendering', job={'state': 'rendering'})
    store.recover()
    assert store.get(project['id'])['status'] == 'failed'
    assert 'restart' in store.get(project['id'])['job']['message']


def test_mov_upload_creates_a_browser_playable_preview(client, tmp_path):
    source = tmp_path / 'legacy.mov'
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'color=s=160x90:d=1', '-c:v', 'prores_ks', str(source)], check=True)
    response = client.post('/api/projects/upload', content=source.read_bytes(), headers={'x-filename':'legacy.mov'})
    assert response.status_code == 201
    project = response.json()
    deadline = time.monotonic()+8
    while project['status'] in {'queued','importing'} and time.monotonic()<deadline:
        time.sleep(.05)
        project = client.get('/api/projects/'+project['id']).json()
    assert project['status'] == 'completed', project['job']
    assert project['preview'] == 'preview.mp4'
    video = client.get('/api/projects/'+project['id']+'/media')
    assert video.status_code == 200
    assert video.headers['content-type'] == 'video/mp4'
