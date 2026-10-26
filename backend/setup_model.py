"""Explicit, one-time speech-model download; inference never downloads implicitly."""
import argparse
import os
from pathlib import Path

from .speech import MODELS


def main():
    parser = argparse.ArgumentParser(description='Download a local Cliploom speech model')
    parser.add_argument('--model', choices=MODELS, default='tiny')
    args = parser.parse_args()
    from faster_whisper.utils import download_model
    root = Path(os.getenv('CLIPLOOM_MODELS', Path(__file__).resolve().parents[1] / 'models'))
    root.mkdir(parents=True, exist_ok=True)
    download_model(args.model, output_dir=str(root / args.model))
    print(f'Local {args.model} model is ready in {root / args.model}')


if __name__ == '__main__':
    main()
