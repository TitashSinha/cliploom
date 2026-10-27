"""Build a transfer ZIP from tracked app files, compiled UI, and the tiny model."""
import argparse
import hashlib
import json
import subprocess
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    if output.exists():
        raise SystemExit('Choose a new archive path; existing archives are not overwritten.')
    tracked = subprocess.check_output(['git', 'ls-files', '-z'], cwd=ROOT).decode().split('\0')
    files = {ROOT / path for path in tracked if path and (ROOT / path).is_file()}
    if not (ROOT / 'dist/index.html').is_file():
        raise SystemExit('Run npm run build before packaging.')
    files.update(path for path in (ROOT / 'dist').rglob('*') if path.is_file())
    for name in ('config.json', 'model.bin', 'tokenizer.json', 'vocabulary.txt'):
        path = ROOT / 'models/tiny' / name
        if not path.is_file():
            raise SystemExit(f'Missing speech model file: {name}')
        files.add(path)
    vision = ROOT / 'models/vision/face_landmarker.task'
    if vision.is_file():
        files.add(vision)
    forbidden = {'.git', '.venv', 'node_modules', 'data', '__pycache__'}
    manifest = {}
    output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for path in sorted(files):
            relative = path.relative_to(ROOT)
            if any(part in forbidden for part in relative.parts) or path.name.startswith('.env'):
                raise SystemExit(f'Refusing to bundle runtime/private file: {relative}')
            archive_path = 'Cliploom/' + relative.as_posix()
            with path.open('rb') as stream:
                manifest[archive_path] = hashlib.file_digest(stream, 'sha256').hexdigest()
            archive.write(path, archive_path)
        archive.writestr('Cliploom/TRANSFER-MANIFEST.json', json.dumps(manifest, indent=2))
    with zipfile.ZipFile(output) as archive:
        if archive.testzip():
            raise SystemExit('Archive CRC verification failed.')
        for name, expected in manifest.items():
            if hashlib.sha256(archive.read(name)).hexdigest() != expected:
                raise SystemExit(f'Archive checksum mismatch: {name}')
    with output.open('rb') as stream:
        digest = hashlib.file_digest(stream, 'sha256').hexdigest()
    output.with_suffix(output.suffix + '.sha256').write_text(f'{digest}  {output.name}\n', encoding='ascii')
    print(json.dumps({'archive': str(output), 'files': len(manifest)+1, 'megabytes': round(output.stat().st_size/1024/1024, 1), 'sha256': digest, 'verified': True}, indent=2))


if __name__ == '__main__':
    main()
