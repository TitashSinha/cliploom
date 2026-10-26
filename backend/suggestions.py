"""Explainable transcript heuristics, not a prediction of social performance."""
import re


def suggest(segments: list[dict], duration: float) -> list[dict]:
    if not segments:
        return []
    options = []
    for i, first in enumerate(segments):
        selected = []
        for segment in segments[i:]:
            length = segment['end'] - first['start']
            if length > 60:
                break
            selected.append(segment)
            if length >= 25 and re.search(r'[.!?]["\']?$', segment['text'].strip()):
                break
        if not selected:
            continue
        end = min(selected[-1]['end'], duration)
        if end - first['start'] < min(15, duration):
            continue
        text = ' '.join(s['text'] for s in selected)
        terms = re.findall(r'\b(secret|why|how|mistake|learn|never|best|because|imagine|actually)\b', text.lower())
        score = min(98, 50 + len(set(terms))*5 + (8 if '?' in text else 0) + (5 if 25 <= end-first['start'] <= 45 else 0))
        title = first['text'].strip()
        options.append(dict(start=first['start'], end=end, title=title[:85] + ('…' if len(title)>85 else ''),
                            score=score, reason='Hook language and a complete thought' if terms else 'A standalone transcript segment'))
    chosen = []
    for option in sorted(options, key=lambda c: c['score'], reverse=True):
        if all(option['end'] <= c['start'] or option['start'] >= c['end'] for c in chosen):
            chosen.append(option)
        if len(chosen) == 12:
            break
    return chosen
