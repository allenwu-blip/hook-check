"""和对照片比前 3 秒：bench/<id>.json 存你挑的对照片（自己号上跑得好的、同类爆款）的几项数，scan 时拿这条片子去比。没有对照片就跳过。"""
import json, statistics
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ROWS = [  # key, 中文, 英文, 好的方向, 容差
    ('first_action_frame', '第一个动作在第几帧（30fps）', 'First action (frame @30fps)', 'low', 6),
    ('first_caption_words', '第一句屏幕字几个词', 'Words in the first on-screen line', 'low', 3),
    ('first_cut_t', '第一次剪切（秒）', 'First cut (s)', 'low', 0.5),
    ('changes_in_3s', '前 3 秒大变化几次（每 0.5 秒一格）', 'Big changes in the first 3 s (per 0.5 s)', 'high', 1),
    ('frozen_s_in_3s', '前 3 秒定住几秒', 'Frozen seconds in the first 3 s', 'low', 0.5),
    ('first_sound_t', '第一次出声（秒）', 'First sound (s)', 'low', 0.3),
    ('first_word_t', '第一个字说出来（秒）', 'First spoken word (s)', 'low', 0.5),
    ('face_at_0', '0 秒有人脸', 'Face at 0 s', 'bool', 0),
]


def load():
    return [json.load(open(p)) for p in sorted((ROOT / 'bench').glob('*.json'))]


def fmt(v, lang):
    if v is None:
        return '没有' if lang == 'zh' else 'none'
    if isinstance(v, bool):
        return ('有' if v else '没有') if lang == 'zh' else ('yes' if v else 'no')
    if isinstance(v, float):
        return f'{v:.1f}'
    return str(v)


def compare(ours, benches, lang_note=True):
    if not benches:
        return None
    cols = [{'label_zh': '这条', 'label_en': 'This video'}] + [{'label_zh': b['label_zh'], 'label_en': b['label_en']} for b in benches]
    rows = []
    for key, zh, en, better, tol in ROWS:
        vals = [ours.get(key)] + [b['metrics'].get(key) for b in benches]
        if all(v is None for v in vals) and key == 'first_word_t':
            continue
        bv = [v for v in vals[1:] if v is not None]
        behind = False
        o = vals[0]
        if better == 'bool':
            behind = (sum(1 for v in vals[1:] if v) > len(vals[1:]) / 2) and not o
        elif bv:
            med = statistics.median(bv)
            if o is None:
                behind = better == 'low' and key in ('first_cut_t', 'first_action_frame', 'first_sound_t')
            elif better == 'low':
                behind = o > med + tol
            else:
                behind = o < med - tol
        rows.append({'key': key, 'label_zh': zh, 'label_en': en, 'behind': behind,
                     'values': [fmt(v, 'zh') for v in vals], 'values_en': [fmt(v, 'en') for v in vals]})
    names = '、'.join(b['label_zh'] for b in benches)
    note_zh = (f'对照片是 {names}（' + '，'.join(b.get('stats_zh', '') for b in benches) + '）。题材和做法不同，只比节奏，不比内容。'
               '「落后」是指比对照片的中位数差出容差以上。')
    note_en = ('Reference videos: ' + ', '.join(b['label_en'] for b in benches) + ' (' + '; '.join(b.get('stats_en', '') for b in benches) + '). '
               'Different topics and formats: compare pacing only. "behind" = worse than the reference videos\' median by more than the tolerance.')
    return {'columns': cols, 'rows': rows, 'note_zh': note_zh, 'note_en': note_en}
