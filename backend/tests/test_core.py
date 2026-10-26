import json
import math
import subprocess

import pytest

from backend import captions, media, suggestions
from backend.store import Store


def test_store_persists_and_rejects_paths(tmp_path):
    store = Store(tmp_path)
    project = store.create('My podcast')
    store.update(project['id'], duration=42)
    assert Store(tmp_path).get(project['id'])['duration'] == 42
    assert len(store.list()) == 1
    with pytest.raises(ValueError):
        store.get('../secret')


@pytest.mark.parametrize('start,end', [(5, 2), (-1, 2), (0, 99), (math.nan, 2), (0, math.inf)])
def test_invalid_clip_ranges(start, end):
    with pytest.raises(ValueError):
        media.validate_range(start, end, 20)


def test_srt_import_validates_bounds_and_escapes_ass():
    segments = captions.parse_srt('1\n00:00:01,000 --> 00:00:03,000\nHello {\\pos(0,0)} world\n', 10)
    assert segments[0]['start'] == 1
    ass = captions.build_ass(segments, 2, 4, 'bold')
    assert '0:00:00.00,0:00:01.00' in ass
    assert r'{\pos(0,0)}' not in ass
    with pytest.raises(ValueError):
        captions.parse_srt('1\n00:00:01,000 --> 00:00:30,000\nOut of bounds', 10)


def test_candidates_end_at_complete_segments_and_do_not_overlap():
    segments = [{'start': i * 5, 'end': (i + 1) * 5, 'text': f'The secret to better work is focus. Step {i}.'} for i in range(16)]
    result = suggestions.suggest(segments, 80)
    assert result
    for clip in result:
        assert 0 <= clip['start'] < clip['end'] <= 80
        assert 15 <= clip['end'] - clip['start'] <= 60
        assert clip['end'] % 5 == 0
    chronological = sorted(result, key=lambda c: c['start'])
    assert all(a['end'] <= b['start'] for a, b in zip(chronological, chronological[1:]))


def test_probe_real_video_and_reject_fake(tmp_path):
    source = tmp_path / 'test.mp4'
    subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'color=c=purple:s=320x180:d=2', '-y', str(source)], check=True)
    info = media.probe(source)
    assert info['width'] == 320
    assert info['duration'] == pytest.approx(2, abs=.1)
    fake = tmp_path / 'fake.mp4'
    fake.write_text('not a video')
    with pytest.raises(ValueError):
        media.probe(fake)
