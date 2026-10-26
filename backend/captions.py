import math
import re


def validate_segments(segments: list[dict], duration: float) -> list[dict]:
    if len(segments) > 15000:
        raise ValueError('A transcript can contain at most 15,000 segments.')
    result, previous = [], 0
    for segment in segments:
        start, end = float(segment['start']), float(segment['end'])
        text = str(segment['text']).strip()
        if not all(math.isfinite(x) for x in (start, end)) or start < previous or start < 0 or end <= start or end > duration + .05:
            raise ValueError('Caption times must be ordered, non-overlapping, and inside the video.')
        if not text or len(text) > 2000:
            raise ValueError('Each caption needs 1–2,000 characters.')
        result.append(dict(start=round(start, 3), end=round(end, 3), text=text))
        previous = end
    return result


def parse_srt(text: str, duration: float) -> list[dict]:
    segments = []
    pattern = re.compile(r'(\d{2}):(\d{2}):(\d{2})[,.](\d{3})\s*-->\s*(\d{2}):(\d{2}):(\d{2})[,.](\d{3})')
    for block in re.split(r'\n\s*\n', text.replace('\r', '').strip()):
        match = pattern.search(block)
        if not match:
            raise ValueError('Use an SRT file with numbered captions and timestamps.')
        numbers = list(map(int, match.groups()))
        if any(numbers[i] >= 60 for i in (1, 2, 5, 6)):
            raise ValueError('Invalid SRT timestamp.')
        def seconds(values):
            return values[0]*3600 + values[1]*60 + values[2] + values[3]/1000
        body = block[match.end():].strip()
        segments.append(dict(start=seconds(numbers[:4]), end=seconds(numbers[4:]), text=body))
    if not segments:
        raise ValueError('The SRT file is empty.')
    return validate_segments(segments, duration)


def timestamp(value: float) -> str:
    centis = max(0, round(value * 100))
    return f'{centis//360000}:{centis//6000%60:02}:{centis//100%60:02}.{centis%100:02}'


def safe_text(text: str) -> str:
    return text.replace('\\', '').replace('{', '').replace('}', '').replace('\r', '').replace('\n', ' ')


def build_ass(segments: list[dict], start: float, end: float, style: str) -> str:
    header = '''[Script Info]
ScriptType: v4.00+
PlayResX: 720
PlayResY: 1280
WrapStyle: 0
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Arial,48,&H00FFFFFF,&H00FFFFFF,&H00201925,&H80201925,-1,0,0,0,100,100,0,0,1,3,1,2,55,55,190,1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
'''
    lines = []
    for segment in segments:
        a, b = max(start, segment['start']), min(end, segment['end'])
        if b <= a:
            continue
        words = safe_text(segment['text']).split()
        if not words:
            continue
        # Readable short groups; highlight timing is approximate within a transcript segment.
        step = (segment['end']-segment['start']) / len(words)
        for i in range(0, len(words), 5):
            group = words[i:i+5]
            group_start = segment['start'] + i*step
            group_end = segment['start'] + (i+len(group))*step
            shown_start, shown_end = max(start, group_start), min(end, group_end)
            if shown_end <= shown_start:
                continue
            text = ' '.join(group)
            if style == 'bold':
                text = r'{\c&H83D1FF&}' + text.upper()
            elif style == 'karaoke':
                text = r'{\1c&H83D1FF&\2c&HFFFFFF&}' + ' '.join(r'{\k' + str(max(1, round(step*100))) + '}' + word for word in group)
            lines.append(f'Dialogue: 0,{timestamp(shown_start-start)},{timestamp(shown_end-start)},Default,,0,0,0,,{text}')
    return header + '\n'.join(lines) + '\n'
