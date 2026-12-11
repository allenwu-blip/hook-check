"""前几秒的人声转写（whisper-large-v3-turbo，本机 MLX，只能在 Apple 芯片 Mac 上跑）。第一次会从 Hugging Face 下载约 1.6 GB 模型。

whisper 碰到纯音乐、按键声会编台词，所以：
- 段落 no_speech_prob > 0.6 或 avg_logprob < -1.0 的丢掉；
- 常见幻觉句（Thanks for watching、字幕由…提供 这类）丢掉；
- 留下的才算「听到的话」，并给出 speech_spans 让规则判断字幕是不是跟着人声走。
"""
import json, os, re, subprocess, sys, tempfile
from pathlib import Path

MODEL = os.environ.get('HOOKCHECK_ASR_MODEL', 'mlx-community/whisper-large-v3-turbo')
HALLU = re.compile(r'(thanks? for watching|subscribe|字幕(由|提供)|请不吝点赞|明镜与点点|amara\.org|transcribed by|♪+$)', re.I)


def transcribe(video, T=8.5):
    import mlx_whisper
    with tempfile.TemporaryDirectory() as td:
        wav = Path(td) / 'a.wav'
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-t', f'{T:.2f}', '-i', str(video), '-vn', '-ac', '1', '-ar', '16000', str(wav)], check=True)
        r = mlx_whisper.transcribe(str(wav), path_or_hf_repo=MODEL, word_timestamps=True, condition_on_previous_text=False,
                                   no_speech_threshold=0.6, compression_ratio_threshold=2.2, temperature=0.0, verbose=None)
    segs, words = [], []
    for s in r.get('segments', []):
        txt = s.get('text', '').strip()
        if not txt or s.get('no_speech_prob', 0) > 0.6 or s.get('avg_logprob', 0) < -1.0 or HALLU.search(txt):
            continue
        segs.append({'t0': round(s['start'], 2), 't1': round(s['end'], 2), 'text': txt,
                     'no_speech_prob': round(s.get('no_speech_prob', 0), 2), 'avg_logprob': round(s.get('avg_logprob', 0), 2)})
        for w in s.get('words', []):
            if w.get('probability', 1) < 0.2:
                continue
            words.append({'w': w['word'].strip(), 't0': round(w['start'], 2), 't1': round(w['end'], 2), 'p': round(w.get('probability', 1), 2)})
    spans = []
    for w in words:
        if spans and w['t0'] - spans[-1][1] <= 0.35:
            spans[-1][1] = w['t1']
        else:
            spans.append([w['t0'], w['t1']])
    return {'language': r.get('language'), 'segments': segs, 'words': words, 'speech_spans': spans,
            'first_word_t': words[0]['t0'] if words else None, 'first_sentence': segs[0]['text'] if segs else '',
            'model': Path(MODEL).parts[-3] if 'models--' in MODEL else MODEL}


if __name__ == '__main__':
    video, out = sys.argv[1], sys.argv[2]
    res = transcribe(video)
    json.dump(res, open(out, 'w'), ensure_ascii=False, indent=1)
    print(json.dumps({'first_word_t': res['first_word_t'], 'first_sentence': res['first_sentence'][:60], 'n_words': len(res['words'])}, ensure_ascii=False))
