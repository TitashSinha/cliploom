"""Download and verify the optional local face-landmark model."""
import hashlib
import os
from pathlib import Path
from urllib.request import urlopen

MODEL_URL = 'https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task'
MODEL_SHA256 = '64184e229b263107bc2b804c6625db1341ff2bb731874b0bcc2fe6544e0bc9ff'


def main():
    root = Path(os.getenv('CLIPLOOM_MODELS', Path(__file__).resolve().parents[1] / 'models')) / 'vision'
    root.mkdir(parents=True, exist_ok=True)
    target = root / 'face_landmarker.task'
    if target.is_file() and hashlib.sha256(target.read_bytes()).hexdigest() == MODEL_SHA256:
        print('Local face landmark model is already verified and ready.')
        return
    temporary = root / 'face_landmarker.part'
    try:
        with urlopen(MODEL_URL, timeout=60) as source, temporary.open('wb') as output:
            size = 0
            while chunk := source.read(1024*1024):
                size += len(chunk)
                if size > 20_000_000:
                    raise ValueError('Unexpected vision-model download size.')
                output.write(chunk)
        if hashlib.sha256(temporary.read_bytes()).hexdigest() != MODEL_SHA256:
            raise ValueError('Vision-model checksum mismatch. The existing model was not replaced.')
        temporary.replace(target)
    finally:
        temporary.unlink(missing_ok=True)
    print(f'Local face landmark model verified and ready: {target}')


if __name__ == '__main__':
    main()
