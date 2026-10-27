import importlib
import importlib.util
import math
import subprocess
import threading
import time

import pytest
from fastapi.testclient import TestClient

from backend import media
from backend.app import create_app


def test_framing_feature_is_present():
    assert importlib.util.find_spec('backend.framing') is not None, 'Local framing implementation is missing'


@pytest.fixture
def framing():
    return importlib.import_module('backend.framing')


def face(x, jaw=0, size=.12, y=.5):
    return dict(x=x, y=y, width=size, height=size, mouth=jaw)


def samples(moving='right', speech=True, count=24):
    return [dict(time=5+i*.25, faces=[face(.2, .6 if moving=='left' and i%2 else 0, .2),
           face(.8, .6 if moving=='right' and i%2 else 0)], speech=speech, shot=False) for i in range(count)]


def path(framing, frames, mode='speaker', fallback=.5):
    return framing.choose_path(frames, 5, 11, mode, 'vertical', fallback, 640, 360, threading.Event())


def test_speaker_uses_temporal_motion_and_speech_instead_of_largest_face(framing):
    points, summary=path(framing,samples())
    assert points[-1]['crop']>.85
    assert summary['confidentSamples']>10
    still=[dict(s,faces=[face(.2,.7,.2),face(.8,.1)]) for s in samples()]
    assert all(p['crop']==.5 for p in path(framing,still)[0])
    assert all(p['crop']==.5 for p in path(framing,samples(speech=False))[0])


def test_ambiguous_overlap_and_no_faces_hold_stable_fallback(framing):
    ambiguous=[dict(s,faces=[face(.2,.6 if i%2 else 0),face(.8,.6 if i%2 else 0)]) for i,s in enumerate(samples())]
    assert all(p['crop']==.35 for p in path(framing,ambiguous,fallback=.35)[0])
    blank=[dict(s,faces=[]) for s in samples()]
    points, summary=path(framing,blank)
    assert all(p['crop']==.5 and p['confidence']==0 for p in points)
    assert summary['fallbackSamples']==len(blank)
    assert 'No confident' in summary['message']


def test_face_track_stays_stable_when_detector_order_changes(framing):
    frames=samples()
    frames=[dict(s,faces=s['faces'][::-1] if i%2 else s['faces']) for i,s in enumerate(frames)]
    points,_=path(framing,frames,mode='face')
    assert points[-1]['crop']<.15
    assert all(0<=p['crop']<=1 for p in points)
    assert max(abs(b['crop']-a['crop'])/(b['time']-a['time']) for a,b in zip(points,points[1:]))<=.351


def test_shot_change_resets_speaker_evidence_and_holds_crop(framing):
    frames=samples(count=8)
    frames += [dict(time=7+i*.25,faces=[face(.2, .6 if i%2 else 0)],speech=True,shot=i==0) for i in range(16)]
    points,summary=path(framing,frames)
    before=max((p for p in points if p['time']<7),key=lambda p:p['time'])
    after=next(p for p in points if p['time']==7)
    assert after['crop']==before['crop']
    assert after['confidence']==0
    assert points[-1]['crop']<.2
    assert summary['shotChanges']==1


def test_bounded_path_and_cancellation(framing):
    frames=[dict(time=i*.25,faces=[face(2 if i%2 else -1)],speech=True,shot=False) for i in range(720)]
    points,_=framing.choose_path(frames,0,180,'face','square',.5,640,360,threading.Event())
    assert 2<=len(points)<=framing.MAX_POINTS
    assert points[0]['time']==0 and points[-1]['time']==180
    assert all(0<=p['crop']<=1 and 0<=p['confidence']<=1 for p in points)
    cancel=threading.Event();cancel.set()
    with pytest.raises(media.Cancelled):
        framing.choose_path(frames,0,180,'face','square',.5,640,360,cancel)


def test_cache_rejects_source_range_aspect_version_and_bad_points(framing,tmp_path):
    source=tmp_path/'source.mp4';source.write_bytes(b'fixture')
    info=dict(width=640,height=360,duration=20,rotation=0)
    track=dict(version=1,analysisVersion=framing.ANALYSIS_VERSION,id='track',start=5,end=11,aspect='vertical',mode='face',
               source=framing.source_metadata(source,info),points=[dict(time=5,crop=0,confidence=.8),dict(time=11,crop=1,confidence=.8)])
    assert framing.validate_cached(track,'track',source,info,5,11,'vertical')==track['points']
    for changes in [dict(analysisVersion='old'),dict(start=4),dict(aspect='square'),dict(source={}),
                    dict(points=[dict(time=5,crop=float('nan'),confidence=.8),dict(time=11,crop=1,confidence=.8)])]:
        with pytest.raises(ValueError,match='framing|Framing'):
            framing.validate_cached(dict(track,**changes),'track',source,info,5,11,'vertical')
    source.write_bytes(b'changed!')
    with pytest.raises(ValueError,match='framing|Framing'):
        framing.validate_cached(track,'track',source,info,5,11,'vertical')


def test_cancelled_tracking_never_publishes(framing,tmp_path,monkeypatch):
    app=create_app(tmp_path/'data',tmp_path/'models')
    project=app.state.store.create('fixture')
    source=app.state.store.directory(project['id'])/'source.mp4';source.write_bytes(b'fixture')
    monkeypatch.setattr(media,'probe',lambda source:dict(duration=20,width=640,height=360,rotation=0))
    old={'id':'old'}
    app.state.store.update(project['id'],source=source.name,duration=20,width=640,height=360,status='completed',framing=old)
    monkeypatch.setattr(framing,'status',lambda root:dict(available=True,modelReady=True))
    entered=threading.Event()
    def analyze(*args,**kwargs):
        cancel=kwargs['cancel'];entered.set();cancel.wait(3)
        return {'id':'new'}
    monkeypatch.setattr(framing,'analyze',analyze)
    with TestClient(app) as client:
        url='/api/projects/'+project['id']
        assert client.post(url+'/framing',json=dict(start=5,end=11,mode='face',aspect='vertical',crop=.5)).status_code==202
        assert entered.wait(2)
        client.post(url+'/cancel')
        deadline=time.monotonic()+3
        while client.get(url).json()['status'] in {'queued','tracking'} and time.monotonic()<deadline:
            time.sleep(.02)
        result=client.get(url).json()
        assert result['status']=='cancelled'
        assert result['framing']==old


def test_framing_status_and_rotated_source_rejection(framing,tmp_path,monkeypatch):
    app=create_app(tmp_path/'data',tmp_path/'models')
    p=app.state.store.create('rotated')
    (app.state.store.directory(p['id'])/'source.mp4').write_bytes(b'fixture')
    app.state.store.update(p['id'],source='source.mp4',duration=20,width=640,height=360,rotation=90,status='completed')
    monkeypatch.setattr(framing,'status',lambda root:dict(available=True,modelReady=True))
    monkeypatch.setattr(media,'probe',lambda source:dict(duration=20,width=640,height=360,rotation=90))
    with TestClient(app) as client:
        assert client.get('/api/framing/status').status_code==200
        response=client.post('/api/projects/'+p['id']+'/framing',json=dict(start=5,end=11,mode='face',aspect='vertical',crop=.5))
        assert response.status_code==422
        assert 'rotat' in response.json()['detail'].lower()


def test_missing_optional_dependencies_keep_basic_app_available(framing,tmp_path,monkeypatch):
    monkeypatch.setattr(framing.importlib.util,'find_spec',lambda name:None)
    with TestClient(create_app(tmp_path/'data',tmp_path/'models')) as client:
        assert client.get('/api/health').status_code==200
        status=client.get('/api/framing/status').json()
        assert status['available'] is False
        assert 'error' in status


@pytest.mark.parametrize('aspect,start', [('square',1),('vertical',1.03)])
def test_real_render_matches_source_time_crop_path(tmp_path,framing,aspect,start):
    source=tmp_path/'gradient.mp4';target=tmp_path/'tracked.mp4'
    subprocess.run(['ffmpeg','-v','error','-y','-f','lavfi','-i',"nullsrc=s=320x180:d=4:r=10,geq=r='255*X/W':g=0:b=0",'-c:v','libx264','-pix_fmt','yuv420p',str(source)],check=True)
    points=[dict(time=start,crop=0,confidence=1),dict(time=start+1,crop=1,confidence=1),dict(time=start+2,crop=0,confidence=1)]
    media.render(source,target,start,start+2,aspect,.5,None,threading.Event(),points)
    import av
    import numpy as np
    with av.open(str(target)) as video:
        values=[(float(f.time),float(np.mean(f.to_ndarray(format='rgb24')[:,:,0]))) for f in video.decode(video=0)]
    for index,(output_time,actual) in enumerate(values):
        # Crop uses the true source timestamp minus -ss; output encoder time may
        # round that offset to the nearest frame period for non-frame-aligned trims.
        t=math.ceil(start*10-1e-8)/10+index*.1-start
        expected_crop=t if t<=1 else 2-t
        crop_width=180 if aspect=='square' else 100
        expected=255*(crop_width/2+(320-crop_width)*expected_crop)/320
        assert actual==pytest.approx(expected,abs=5), (t,actual,expected)


def test_tracking_route_preserves_previous_on_failure_and_rejects_stale_render(framing,tmp_path,monkeypatch):
    app=create_app(tmp_path/'data',tmp_path/'models')
    p=app.state.store.create('fixture')
    source=app.state.store.directory(p['id'])/'source.mp4';source.write_bytes(b'fixture')
    info=dict(duration=20,width=640,height=360,rotation=0)
    old=dict(version=1,analysisVersion=framing.ANALYSIS_VERSION,id='old',start=5,end=11,aspect='vertical',mode='face',
             source=framing.source_metadata(source,info),points=[dict(time=5,crop=.2,confidence=.8),dict(time=11,crop=.3,confidence=.8)])
    app.state.store.update(p['id'],source=source.name,status='completed',framing=old,**info)
    monkeypatch.setattr(media,'probe',lambda source:info)
    monkeypatch.setattr(framing,'status',lambda root:dict(available=True,modelReady=True))
    def failure(*args,**kwargs):
        raise ValueError('Vision fixture failed')
    monkeypatch.setattr(framing,'analyze',failure)
    with TestClient(app) as client:
        url='/api/projects/'+p['id']
        assert client.post(url+'/render',json=dict(start=5,end=10,framingId='old')).status_code==422
        assert client.post(url+'/render',json=dict(start=5,end=11,framingId='missing')).status_code==422
        assert client.post(url+'/framing',json=dict(start=5,end=11)).status_code==202
        deadline=time.monotonic()+3
        while client.get(url).json()['status'] in {'queued','tracking'} and time.monotonic()<deadline:
            time.sleep(.02)
        result=client.get(url).json()
        assert result['status']=='failed' and result['framing']==old
        assert 'Vision fixture failed' in result['job']['message']


def test_successful_tracking_and_render_use_same_saved_points(framing,tmp_path,monkeypatch):
    app=create_app(tmp_path/'data',tmp_path/'models')
    p=app.state.store.create('fixture')
    source=app.state.store.directory(p['id'])/'source.mp4';source.write_bytes(b'fixture')
    info=dict(duration=20,width=640,height=360,rotation=0)
    app.state.store.update(p['id'],source=source.name,status='completed',**info)
    points=[dict(time=5,crop=.2,confidence=.8),dict(time=11,crop=.3,confidence=.8)]
    result=dict(version=1,analysisVersion=framing.ANALYSIS_VERSION,id='new',start=5,end=11,aspect='vertical',mode='speaker',
                source=framing.source_metadata(source,info),points=points)
    monkeypatch.setattr(media,'probe',lambda source:info)
    monkeypatch.setattr(framing,'status',lambda root:dict(available=True,modelReady=True))
    monkeypatch.setattr(framing,'analyze',lambda *args,**kwargs:result)
    received=[]
    def render(source,target,start,end,aspect,crop,caption,cancel,crop_track=None):
        target.write_bytes(b'fixture')
        received.append(crop_track)
    monkeypatch.setattr(media,'render',render)
    with TestClient(app) as client:
        url='/api/projects/'+p['id']
        def wait():
            deadline=time.monotonic()+3
            while time.monotonic()<deadline:
                state=client.get(url).json()
                if state['status'] not in {'queued','tracking','rendering'}:
                    return state
                time.sleep(.02)
            pytest.fail('Job timed out')
        assert client.post(url+'/framing',json=dict(start=5,end=11,mode='speaker')).status_code==202
        assert wait()['framing']==result
        assert client.post(url+'/render',json=dict(start=5,end=11,framingId='new',captions=False)).status_code==202
        output=wait()
        assert output['status']=='completed',output['job']
        assert received==[points]
        assert output['renders'][0]['framingId']=='new'
        assert output['renders'][0]['framingMode']=='speaker'
        assert client.post(url+'/render',json=dict(start=5,end=11,captions=False)).status_code==202
        assert wait()['status']=='completed'
        assert received[-1] is None


def test_anamorphic_source_is_rejected_and_cache_records_pixel_aspect(framing,tmp_path):
    with pytest.raises(ValueError,match='square pixels'):
        framing.check_orientation(dict(rotation=0,sampleAspectRatio=1.5))
    source=tmp_path/'source.mp4';source.write_bytes(b'fixture')
    info=dict(duration=20,width=640,height=360,rotation=0,sampleAspectRatio=1)
    assert framing.source_metadata(source,info)['sampleAspectRatio']==1


def test_path_compaction_preserves_short_reframe_in_long_static_clip(framing):
    # Uniform downsampling can erase a brief reframe altogether. Preserve meaningful knots.
    points=[dict(time=i*.25,crop=.5,confidence=0) for i in range(721)]
    points[361]['crop']=.58
    compact=framing.compact_points(points)
    assert len(compact)<=framing.MAX_POINTS
    assert any(p['time']==90.25 and p['crop']==.58 for p in compact)
    assert compact[0]==points[0] and compact[-1]==points[-1]


def test_speaker_switch_requires_sustained_separated_motion(framing):
    frames=samples()
    frames[13]=dict(frames[13],faces=[face(.2,.9,.2),face(.8,.6)])
    points,_=path(framing,frames)
    assert points[-1]['crop']>.85
    frames=samples(count=32)
    frames=[dict(s,faces=[face(.2,.6 if i%2 else 0,.2),face(.8,0)]) if i>=12 else s for i,s in enumerate(frames)]
    points,_=framing.choose_path(frames,5,13,'speaker','vertical',.5,640,360,threading.Event())
    assert points[-1]['crop']<.15


def test_expression_stays_below_windows_command_line_budget(framing):
    points=[dict(time=i*180/95,crop=(i%2)*.5,confidence=.8) for i in range(96)]
    expression=media.crop_expression(points,0)
    assert len(expression)<16000
    assert expression==media.crop_expression(points,0)
    assert 'clip(' in expression
    with pytest.raises(ValueError):
        media.crop_expression(points+[dict(time=181,crop=.5)],0)


def test_real_local_models_on_optional_multi_person_fixture(framing):
    from pathlib import Path
    root=Path(__file__).resolve().parents[2]
    fixture=root/'data/intelligence-fixtures/talknet-demo.mp4'
    available=framing.status(root/'models')
    if not fixture.is_file() or not available['available'] or not available['modelReady']:
        pytest.skip('Local QA fixture/optional model is not installed; deterministic tests still run')
    info=media.probe(fixture)
    updates=[]
    result=framing.analyze(fixture,info,4,8,'speaker','vertical',.5,root/'models',cancel=threading.Event(),update=lambda *args:updates.append(args))
    assert result['speechActivity']=='silero-vad' and result['warnings']==[]
    assert result['summary']['confidentSamples']>0
    assert 0<result['summary']['samples']<=4*framing.SAMPLE_HZ+1
    assert 2<=len(result['points'])<=framing.MAX_POINTS
    assert result['points'][0]['time']==4 and result['points'][-1]['time']==8
    # Qualitative fixture receipt: the right-front speaker is the clear mouth-motion winner.
    assert result['points'][-1]['crop']>.85
    assert all(4<=p['time']<=8 and 0<=p['crop']<=1 for p in result['points'])
    assert all(state=='tracking' and 0<=progress<=1 for state,progress,message in updates)
