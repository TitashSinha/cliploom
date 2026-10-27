"""Local-only evaluation: contextual transcript analysis and optional real framing/export."""
import argparse
import json
import subprocess
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--url', default='http://127.0.0.1:8765')
    parser.add_argument('--model', default='qwen3.5:4b')
    parser.add_argument('--video', type=Path, help='An authorized multi-person speaking clip for local framing QA')
    args = parser.parse_args()
    results = {}
    fixture = json.loads((ROOT / 'scripts/fixtures/analysis-context.json').read_text())
    work = ROOT / 'data/intelligence-fixtures'
    work.mkdir(parents=True, exist_ok=True)
    source = work / 'context-evaluation.mp4'
    subprocess.run(['ffmpeg','-v','error','-y','-f','lavfi','-i','color=c=0x57445f:s=320x180:r=1:d=85',
                    '-c:v','libx264','-pix_fmt','yuv420p',str(source)],check=True)
    with httpx.Client(base_url=args.url, timeout=120) as client:
        def call(method, path, **kwargs):
            response = client.request(method, '/api'+path, **kwargs)
            response.raise_for_status()
            return response.json()
        def wait(project_id):
            deadline = time.monotonic()+600
            while time.monotonic()<deadline:
                project = call('GET','/projects/'+project_id)
                if project['status'] in {'completed','failed','cancelled'}:
                    assert project['status']=='completed',project.get('job')
                    return project
                time.sleep(.8)
            raise AssertionError('Local intelligence job exceeded ten minutes')
        def upload(path, filename):
            with path.open('rb') as stream:
                return call('POST','/projects/upload',content=stream,headers={'x-filename':filename})
        status = call('GET','/intelligence/status')
        assert status['local']['available'],status
        project = upload(source,'Synthetic-context-evaluation.mp4')
        base='/projects/'+project['id']
        call('PUT',base+'/transcript',json={'segments':fixture['segments']})
        print('Analyzing synthetic context fixture locally (no paid API)',flush=True)
        started=time.monotonic()
        call('POST',base+'/analyze',json={'engine':'local','model':args.model,'goal':fixture['goal'],
                                        'minDuration':15,'maxDuration':30,'apiConsent':False})
        project=wait(project['id'])
        assert project['candidates'],'No contextual candidates were produced'
        for candidate in project['candidates']:
            assert 0<=candidate['start']<candidate['end']<=85
            assert 15<=candidate['end']-candidate['start']<=30
            assert all(0<=value<=5 for value in candidate['scores'].values())
            assert candidate['engine']=='local'
            ids=candidate['sourceSegments']
            assert ids==list(range(ids[0],ids[-1]+1))
            if 0 in ids:
                assert 1 in ids and 2 in ids,'The attractive revenue quote lost its corrective context'
        results['analysis']={'projectId':project['id'],'model':args.model,'seconds':round(time.monotonic()-started,2),
                             'candidates':project['candidates'],'provenance':project.get('analysis')}
        if args.video:
            print('Testing real local speaker framing and tracked MP4 export',flush=True)
            project=upload(args.video,'Multi-person-framing-QA.mp4')
            if project['status'] in {'queued','importing'}:
                project=wait(project['id'])
            base='/projects/'+project['id']
            end=min(12,project['duration'])
            started=time.monotonic()
            call('POST',base+'/framing',json={'start':0,'end':end,'mode':'speaker','aspect':'vertical','crop':.5})
            project=wait(project['id'])
            track=project['framing']
            assert track['points']
            assert all(0<=point['crop']<=1 for point in track['points'])
            assert all(0<=point['time']<=end for point in track['points'])
            results['framing']={'projectId':project['id'],'seconds':round(time.monotonic()-started,2),'track':track}
            call('POST',base+'/render',json={'start':0,'end':end,'aspect':'vertical','crop':.5,'style':'plain',
                                           'captions':False,'title':'Tracked speaker QA','framingId':track['id']})
            project=wait(project['id'])
            exported=project['renders'][-1]
            response=client.get('/api'+base+'/exports/'+exported['id']);response.raise_for_status()
            target=work/'tracked-export.mp4';target.write_bytes(response.content)
            info=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_format','-show_streams','-of','json',str(target)]))
            video=next(s for s in info['streams'] if s['codec_type']=='video')
            assert abs(float(info['format']['duration'])-end)<.2
            assert abs(video['width']/video['height']-9/16)<.01
            assert any(s['codec_type']=='audio' for s in info['streams'])
            results['framing']['export']={'bytes':len(response.content),'width':video['width'],'height':video['height']}
    (work/'intelligence-smoke-result.json').write_text(json.dumps(results,indent=2),encoding='utf-8')
    print(json.dumps(results,indent=2),flush=True)


if __name__=='__main__':
    main()
