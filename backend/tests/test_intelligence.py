import json
import threading
import time

import httpx
import pytest
from fastapi.testclient import TestClient

from backend import intelligence
from backend.app import create_app
from backend.media import Cancelled


def transcript(count=12, text='A source thought.'):
    return [dict(start=i*5, end=(i+1)*5, text=text) for i in range(count)]


def answer(ids=(0, 1, 2, 3), score=4):
    return {'sourceSegments': list(ids), 'title': 'Source-grounded title', 'reason': 'A complete argument.',
            'scores': dict(hook=score, clarity=score, payoff=score, completeness=score)}


def encoded(*items):
    return json.dumps({'candidates': list(items)})


@pytest.fixture
def client(tmp_path):
    with TestClient(create_app(tmp_path/'data', tmp_path/'models')) as client:
        yield client


def project(client):
    store = client.app.state.store
    value = store.create('Private project name')
    return store.update(value['id'], duration=60, status='ready', source='private-video.mp4',
                        transcript=transcript(), candidates=[{'title': 'Previous working result'}])


def finished(client, project_id):
    deadline = time.monotonic()+3
    while time.monotonic() < deadline:
        value = client.get('/api/projects/'+project_id).json()
        if value['status'] not in {'queued', 'analyzing'}:
            return value
        time.sleep(.01)
    pytest.fail('Analysis did not finish')


def test_chunks_bound_prompt_bytes_cover_every_segment_and_overlap():
    source = transcript(140, 'A source thought. '*35)
    chunks = intelligence.chunk_segments(source, max_duration=60)
    ids = {s['id'] for chunk in chunks for s in chunk}
    assert ids == set(range(len(source)))
    assert len(chunks) > 1
    assert all(len(json.dumps(chunk, ensure_ascii=False).encode()) <= intelligence.MAX_CHUNK_BYTES for chunk in chunks)
    assert set(s['id'] for s in chunks[0]) & set(s['id'] for s in chunks[1])
    with pytest.raises(ValueError, match='too long|limit'):
        intelligence.chunk_segments(transcript(15000, 'x'*2000), max_duration=60)


@pytest.mark.parametrize('raw', ['invalid JSON', '{"candidates":null}', '{"candidates":[],"extra":true}',
    encoded(answer((0, 99))), encoded(answer((1, 0))), encoded(answer((0, 2))), encoded(answer((True, 1))),
    encoded(answer(score=6)), encoded(answer(score=float('nan'))), encoded(answer((0,))),
    encoded(dict(answer(), start=999)), encoded(dict(answer(), title=''))])
def test_model_output_rejects_invalid_json_ids_scores_ranges_and_duration(raw):
    with pytest.raises(ValueError):
        intelligence.validate_response(raw, transcript(), list(range(12)), 20, 40, 'local', 'qwen3.5:4b')


def test_valid_output_is_source_bound_editorial_deduplicated_and_top_twelve():
    source = transcript(100)
    result = intelligence.validate_response(encoded(answer(), answer((1,2,3,4), 5)), source, list(range(100)), 20,40,'local','qwen3.5:4b')
    ranked = intelligence.rank_candidates(result+[dict(result[0], start=i*25, end=i*25+20) for i in range(1,20)])
    assert len(ranked) == 12
    assert ranked[0]['sourceSegments'] == [1,2,3,4]
    assert ranked[0]['start'] == 5 and ranked[0]['end'] == 25
    assert ranked[0]['score'] == 100
    assert ranked[0]['engine'] == 'local'
    assert all(a['end'] <= b['start'] or a['start'] >= b['end'] for i,a in enumerate(ranked) for b in ranked[i+1:])


def test_status_never_contacts_api_or_leaks_secrets_and_filters_cloud(monkeypatch, client):
    monkeypatch.setenv('CLIPLOOM_API_BASE_URL', 'https://provider.example/v1')
    monkeypatch.setenv('CLIPLOOM_API_MODEL', 'text-model')
    monkeypatch.setenv('CLIPLOOM_API_KEY', 'SECRET-key')
    seen = []
    def send(request):
        seen.append(request)
        return httpx.Response(200, json={'models':[{'name':'qwen3.5:4b'}, {'name':'huge:cloud'},
            {'name':'remote:latest','remote_host':'https://ollama.com'}, {'name':'nomic-embed-text:latest'}]})
    monkeypatch.setattr(intelligence, 'HTTP_TRANSPORT', httpx.MockTransport(send))
    result = client.get('/api/intelligence/status').json()
    assert result['local']['models'] == ['qwen3.5:4b']
    assert result['local']['defaultModel'] == 'qwen3.5:4b'
    assert result['api'] == {'configured':True,'model':'text-model','providerHost':'provider.example'}
    assert 'SECRET' not in json.dumps(result)
    assert len(seen) == 1 and seen[0].url.host in {'localhost','127.0.0.1'}


@pytest.mark.parametrize('url', ['http://provider.example/v1','https://user:SECRET@provider.example/v1','https://provider.example/v1?key=SECRET','https://provider.example/v1#SECRET'])
def test_invalid_api_configuration_is_safe_and_never_called(url, monkeypatch, client):
    monkeypatch.setenv('CLIPLOOM_API_BASE_URL',url)
    monkeypatch.setenv('CLIPLOOM_API_MODEL','text-model')
    monkeypatch.setenv('CLIPLOOM_API_KEY','SECRET')
    monkeypatch.setattr(intelligence,'HTTP_TRANSPORT',httpx.MockTransport(lambda req: httpx.Response(503)))
    data = client.get('/api/intelligence/status').json()
    assert not data['api']['configured']
    assert 'SECRET' not in json.dumps(data)
    p = project(client)
    response = client.post('/api/projects/'+p['id']+'/analyze', json={'engine':'api','apiConsent':True})
    assert response.status_code == 422
    assert 'SECRET' not in response.text


def test_api_requires_explicit_consent_and_sends_only_transcript_goal(monkeypatch, client):
    monkeypatch.setenv('CLIPLOOM_API_BASE_URL','https://provider.example/v1')
    monkeypatch.setenv('CLIPLOOM_API_MODEL','text-model')
    monkeypatch.setenv('CLIPLOOM_API_KEY','SECRET')
    seen = []
    def send(request):
        seen.append(request)
        return httpx.Response(200,json={'choices':[{'message':{'content':encoded(answer())}}]})
    monkeypatch.setattr(intelligence,'HTTP_TRANSPORT',httpx.MockTransport(send))
    p = project(client)
    url = '/api/projects/'+p['id']+'/analyze'
    assert client.post(url,json={'engine':'api'}).status_code == 422
    assert not seen
    assert client.post(url,json={'engine':'api','apiConsent':True,'goal':'Complete teaching stories.'}).status_code == 202
    done = finished(client,p['id'])
    assert done['status'] == 'completed', done['job']
    assert done['analysis']['label'] == 'Editorial estimates; not a prediction of social performance.'
    assert done['analysis']['engine'] == 'api'
    assert done['candidates'][0]['sourceSegments'] == [0,1,2,3]
    payload = json.loads(seen[0].content)
    assert seen[0].url == 'https://provider.example/v1/chat/completions'
    assert seen[0].headers['authorization'] == 'Bearer SECRET'
    assert payload['max_tokens'] <= intelligence.MAX_OUTPUT_TOKENS
    text = json.dumps(payload)
    assert 'Complete teaching stories.' in text and 'A source thought.' in text
    assert 'Private project name' not in text and 'private-video' not in text and p['id'] not in text
    assert 'SECRET' not in json.dumps(done)


def test_provider_redirect_error_preserves_results_and_secret_isolation(monkeypatch, client):
    monkeypatch.setenv('CLIPLOOM_API_BASE_URL','https://provider.example/v1')
    monkeypatch.setenv('CLIPLOOM_API_MODEL','text-model')
    monkeypatch.setenv('CLIPLOOM_API_KEY','SECRET')
    seen=[]
    def send(request):
        seen.append(request)
        return httpx.Response(307,headers={'location':'https://evil.example/SECRET'},text='SECRET body')
    monkeypatch.setattr(intelligence,'HTTP_TRANSPORT',httpx.MockTransport(send))
    p=project(client)
    assert client.post('/api/projects/'+p['id']+'/analyze',json={'engine':'api','apiConsent':True}).status_code==202
    done=finished(client,p['id'])
    assert done['status']=='failed'
    assert done['candidates']==p['candidates']
    assert 'SECRET' not in json.dumps(done)
    assert len(seen)==1


def test_local_unavailable_does_not_fallback_and_basic_is_explicit(monkeypatch, client):
    monkeypatch.setattr(intelligence,'HTTP_TRANSPORT',httpx.MockTransport(lambda req: httpx.Response(503)))
    p=project(client)
    assert client.post('/api/projects/'+p['id']+'/analyze',json={}).status_code==422
    response=client.post('/api/projects/'+p['id']+'/analyze',json={'engine':'basic'})
    assert response.status_code==200
    assert response.json()['analysis']['engine']=='basic'
    assert all(c['engine']=='basic' and c['model'] is None for c in response.json()['candidates'])


@pytest.mark.parametrize('mode',['cancel','edit','failure'])
def test_cancel_transcript_change_or_failure_preserves_candidates(monkeypatch, client, mode):
    entered, release=threading.Event(),threading.Event()
    monkeypatch.setattr(intelligence,'local_models',lambda: ['qwen3.5:4b'])
    def analyze(*args,**kwargs):
        entered.set()
        release.wait(2)
        if mode=='failure':
            raise ValueError('Model returned invalid JSON.')
        return [dict(answer(), start=0,end=20,score=80,engine='local',model='qwen3.5:4b')]
    monkeypatch.setattr(intelligence,'analyze',analyze)
    p=project(client)
    assert client.post('/api/projects/'+p['id']+'/analyze',json={}).status_code==202
    assert entered.wait(2)
    if mode=='cancel':
        client.post('/api/projects/'+p['id']+'/cancel')
    if mode=='edit':
        client.app.state.store.update(p['id'],transcript=transcript(text='Edited.'))
    release.set()
    done=finished(client,p['id'])
    assert done['status']==('cancelled' if mode=='cancel' else 'failed')
    assert done['candidates']==p['candidates']


def test_non_loopback_ollama_config_and_cloud_selection_are_rejected(monkeypatch, client):
    monkeypatch.setenv('CLIPLOOM_OLLAMA_URL','https://remote.example')
    data=client.get('/api/intelligence/status').json()
    assert not data['local']['available']
    monkeypatch.delenv('CLIPLOOM_OLLAMA_URL')
    monkeypatch.setattr(intelligence,'local_models',lambda:['qwen3.5:4b'])
    p=project(client)
    assert client.post('/api/projects/'+p['id']+'/analyze',json={'model':'big:cloud'}).status_code==422


def test_local_requests_fit_context_budget_with_large_goal(monkeypatch):
    captured=[]
    def send(request):
        payload=json.loads(request.content)
        captured.append(payload)
        choices=json.loads(payload['messages'][1]['content'])['validRanges']
        item=answer(choices[0]['sourceSegments']) if choices else None
        return httpx.Response(200,json={'message':{'content':encoded(*([item] if item else []))}})
    monkeypatch.setattr(intelligence,'HTTP_TRANSPORT',httpx.MockTransport(send))
    result=intelligence.analyze(transcript(30,'x'*400),engine='local',model='qwen3.5:4b',goal='g'*1000,
        min_duration=20,max_duration=60,cancel=threading.Event(),update=lambda *args:None)
    assert result
    assert len(captured)>1
    for payload in captured:
        assert sum(len(message['content'].encode('utf-8')) for message in payload['messages'])<=6000
        assert payload['options']['num_ctx']==8192
        assert payload['options']['num_predict']<=2048
        assert payload['think'] is False


def test_cancellation_interrupts_wait_for_provider_response(monkeypatch):
    import asyncio
    entered=threading.Event()
    async def send(request):
        entered.set()
        await asyncio.sleep(30)
        return httpx.Response(200,json={})
    monkeypatch.setattr(intelligence,'HTTP_TRANSPORT',httpx.MockTransport(send))
    cancel=threading.Event()
    def stop():
        entered.wait(1)
        cancel.set()
    thread=threading.Thread(target=stop)
    thread.start()
    started=time.monotonic()
    with pytest.raises(Cancelled):
        intelligence.request_json('POST','http://127.0.0.1:11434/api/chat',cancel=cancel)
    thread.join()
    assert time.monotonic()-started<1


def test_status_is_time_bounded_when_ollama_hangs(monkeypatch):
    import asyncio
    async def send(request):
        await asyncio.sleep(30)
        return httpx.Response(200,json={})
    monkeypatch.setattr(intelligence,'HTTP_TRANSPORT',httpx.MockTransport(send))
    started=time.monotonic()
    value=intelligence.status()
    assert time.monotonic()-started<3
    assert not value['local']['available']


def test_publication_finishes_atomically_before_subsequent_cancel(tmp_path):
    from backend.jobs import Jobs
    from backend.store import Store
    store=Store(tmp_path)
    p=store.create('Publication')
    store.update(p['id'],transcript=transcript())
    jobs=Jobs(store)
    entered,release=threading.Event(),threading.Event()
    def operation(cancel,update):
        jobs.publish(p['id'],cancel,expected_transcript=transcript(),candidates=[{'title':'Published'}])
        entered.set()
        release.wait(2)
    jobs.submit(p['id'],'analyzing',operation)
    assert entered.wait(2)
    jobs.cancel(p['id'])
    release.set()
    jobs.close()
    assert store.get(p['id'])['status']=='completed'
    assert store.get(p['id'])['candidates']==[{'title':'Published'}]


def test_mixed_model_proposals_keep_only_fully_valid_source_bound_moments():
    result=intelligence.validate_response(encoded(answer((0,1)),answer((2,3,4,5)),answer((6,7,8,9),6)),
        transcript(),list(range(12)),20,40,'local','qwen3.5:4b')
    assert len(result)==1
    assert result[0]['sourceSegments']==[2,3,4,5]


def test_old_published_job_cannot_overwrite_a_new_queued_job(tmp_path):
    from backend.jobs import Jobs
    from backend.store import Store
    store=Store(tmp_path)
    p=store.create('Queue publication race')
    jobs=Jobs(store)
    published,release=threading.Event(),threading.Event()
    def old(cancel,update):
        jobs.publish(p['id'],cancel,candidates=[{'title':'Published'}])
        published.set()
        release.wait(2)
        # Force the same boundary as a worker finishing after the next submission.
        assert store.get(p['id'])['status']=='queued'
    jobs.submit(p['id'],'analyzing',old)
    assert published.wait(2)
    observed=[]
    done=threading.Event()
    def new(cancel,update):
        observed.append(store.get(p['id'])['job']['id'])
        done.set()
    queued=jobs.submit(p['id'],'analyzing',new)
    old_updates=[]
    original=store.update
    def capture(project_id,**changes):
        if threading.current_thread().name.startswith('cliploom') and changes.get('status')=='completed':
            old_updates.append(changes['job']['id'])
        return original(project_id,**changes)
    store.update=capture
    release.set()
    assert done.wait(2)
    jobs.executor.shutdown(wait=True)
    assert queued['job']['id'] in observed
    assert old_updates==[queued['job']['id']]


@pytest.mark.parametrize('content',['invalid JSON',encoded(answer((0,1))),encoded(answer((99,))),encoded(answer(score=6))])
def test_all_invalid_real_adapter_output_preserves_prior_candidates_and_analysis(monkeypatch,client,content):
    monkeypatch.setattr(intelligence,'local_models',lambda:['qwen3.5:4b'])
    monkeypatch.setattr(intelligence,'HTTP_TRANSPORT',httpx.MockTransport(lambda req:httpx.Response(200,json={'message':{'content':content}})))
    p=project(client)
    client.app.state.store.update(p['id'],analysis={'engine':'basic','label':'Existing provenance'})
    assert client.post('/api/projects/'+p['id']+'/analyze',json={}).status_code==202
    done=finished(client,p['id'])
    assert done['status']=='failed'
    assert done['candidates']==p['candidates']
    assert done['analysis']=={'engine':'basic','label':'Existing provenance'}


def test_malformed_local_envelope_has_safe_actionable_error(monkeypatch):
    monkeypatch.setattr(intelligence,'HTTP_TRANSPORT',httpx.MockTransport(lambda req:httpx.Response(200,json={'message':['SECRET']})))
    with pytest.raises(ValueError,match='unsupported|invalid') as exc:
        intelligence.analyze(transcript(),engine='local',model='qwen3.5:4b',goal='Goal',
            min_duration=20,max_duration=60,cancel=threading.Event(),update=lambda *args:None)
    assert 'SECRET' not in str(exc.value)


def test_non_ascii_secret_configuration_is_rejected_before_network(monkeypatch):
    monkeypatch.setenv('CLIPLOOM_API_BASE_URL','https://provider.example/v1')
    monkeypatch.setenv('CLIPLOOM_API_MODEL','text-model')
    monkeypatch.setenv('CLIPLOOM_API_KEY','SECRET-\u263a')
    with pytest.raises(ValueError,match='environment-only'):
        intelligence.api_config()


def test_local_schema_only_offers_bounded_valid_source_ranges(monkeypatch):
    captured=[]
    def send(request):
        payload=json.loads(request.content)
        captured.append(payload)
        user=json.loads(payload['messages'][1]['content'])
        choices=payload['format']['properties']['candidates']['items']['properties']['sourceSegments']['enum']
        assert choices==[option['sourceSegments'] for option in user['validRanges']]
        assert 0<len(choices)<=32
        assert payload['format']['properties']['candidates']['maxItems']==4
        for choice in choices:
            assert choice==list(range(choice[0],choice[-1]+1))
            assert 15<=source[choice[-1]]['end']-source[choice[0]]['start']<=30
        return httpx.Response(200,json={'message':{'content':encoded(answer(choices[0]))}})
    source=transcript(16)
    monkeypatch.setattr(intelligence,'HTTP_TRANSPORT',httpx.MockTransport(send))
    result=intelligence.analyze(source,engine='local',model='qwen3.5:4b',goal='Find complete thoughts.',
        min_duration=15,max_duration=30,cancel=threading.Event(),update=lambda *args:None)
    assert result and captured


def test_no_source_range_can_fit_duration_fails_before_inference(monkeypatch):
    requests=[]
    monkeypatch.setattr(intelligence,'HTTP_TRANSPORT',httpx.MockTransport(lambda req: requests.append(req)))
    with pytest.raises(ValueError,match='duration|range'):
        intelligence.analyze(transcript(2),engine='local',model='qwen3.5:4b',goal='Goal',
            min_duration=20,max_duration=30,cancel=threading.Event(),update=lambda *args:None)
    assert not requests


def test_uncovered_chunk_without_eligible_ranges_fails_before_network(monkeypatch):
    source=transcript(5)
    monkeypatch.setattr(intelligence,'chunk_segments',lambda *args,**kwargs:[
        [dict(source[i],id=i) for i in range(4)], [dict(source[4],id=4)]])
    requests=[]
    monkeypatch.setattr(intelligence,'HTTP_TRANSPORT',httpx.MockTransport(lambda req:requests.append(req)))
    with pytest.raises(ValueError,match='covered|coverage'):
        intelligence.analyze(source,engine='local',model='qwen3.5:4b',goal='Goal',
            min_duration=20,max_duration=30,cancel=threading.Event(),update=lambda *args:None)
    assert not requests
