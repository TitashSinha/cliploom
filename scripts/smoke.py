"""Exercise real HTTP import, local speech recognition, captions, and MP4 export."""
import argparse
import json
import subprocess
import time
from pathlib import Path

import httpx


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--url', default='http://127.0.0.1:8765')
    parser.add_argument('--fixture', type=Path, default=Path('data/fixtures/studio-soundcheck.mp4'))
    args = parser.parse_args()
    result = {}
    with httpx.Client(base_url=args.url, timeout=120) as client:
        def call(method, path, **kwargs):
            response = client.request(method, '/api'+path, **kwargs)
            response.raise_for_status()
            return response.json()
        def wait(project_id):
            deadline = time.monotonic()+240
            while time.monotonic() < deadline:
                p = call('GET', '/projects/'+project_id)
                if p['status'] in {'completed','failed','cancelled'}:
                    assert p['status']=='completed', p.get('job')
                    return p
                time.sleep(.7)
            raise AssertionError('Processing exceeded four minutes')
        print('Uploading the synthesized-speech video', flush=True)
        with args.fixture.open('rb') as file:
            p = call('POST','/projects/upload',content=file,headers={'x-filename':'Studio-soundcheck.mp4'})
        project_id=p['id']; base='/projects/'+project_id
        result['projectId']=project_id
        result['sourceDuration']=p['duration']
        assert p['hasAudio'] and p['duration']>30
        response=client.get('/api'+base+'/media',headers={'Range':'bytes=0-127'})
        assert response.status_code==206 and len(response.content)==128
        print('Transcribing with the local tiny model',flush=True)
        began=time.monotonic()
        call('POST',base+'/transcribe',json={'model':'tiny'})
        p=wait(project_id)
        result['transcriptionSeconds']=round(time.monotonic()-began,2)
        result['segments']=len(p['transcript']);result['candidates']=len(p['candidates'])
        text=' '.join(s['text'] for s in p['transcript']).lower()
        assert len(text.split())>50 and 'video' in text and 'thought' in text, text
        assert p['candidates']
        # Round-trip a real edit through storage before rendering.
        p['transcript'][0]['text']='One complete thought. A Cliploom soundcheck.'
        p=call('PUT',base+'/transcript',json={'segments':p['transcript']})
        assert p['transcript'][0]['text'].startswith('One complete thought.')
        print('Rendering a vertical clip with burned-in captions',flush=True)
        began=time.monotonic()
        call('POST',base+'/render',json={'start':0,'end':12,'aspect':'vertical','crop':.5,'style':'bold','captions':True,'title':'Soundcheck — captioned vertical'})
        p=wait(project_id)
        result['renderSeconds']=round(time.monotonic()-began,2)
        rendered=p['renders'][-1]
        downloaded=client.get('/api'+base+'/exports/'+rendered['id'])
        downloaded.raise_for_status()
        output=args.fixture.parent/'smoke-export.mp4';output.write_bytes(downloaded.content)
        metadata=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-show_format','-of','json',str(output)]))
        video=next(s for s in metadata['streams'] if s['codec_type']=='video')
        assert abs(float(metadata['format']['duration'])-12)<.2
        assert abs(video['width']/video['height']-9/16)<.01
        assert any(s['codec_type']=='audio' for s in metadata['streams'])
        result['output']={'width':video['width'],'height':video['height'],'bytes':len(downloaded.content),'duration':metadata['format']['duration']}
        assert call('GET',base)['transcript'][0]['text']==p['transcript'][0]['text']
        result['passed']=True
        target=args.fixture.parent/'smoke-result.json';target.write_text(json.dumps(result,indent=2))
        print(json.dumps(result,indent=2),flush=True)


if __name__=='__main__':
    main()
