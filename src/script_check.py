"""拍之前只有脚本：查开头几行字，出 script_check.md 给看的人照着写三个开头。
脚本格式随意，一行一句；行首可以写时间（0s、0-2s、[0:03]）或「字幕：」「说：」「画面：」。
"""
import re
from pathlib import Path

import rules

TIME = re.compile(r'^\s*\[?(\d+(?:\.\d+)?)\s*(?:s|秒)?(?:\s*[-–~到]\s*(\d+(?:\.\d+)?)\s*(?:s|秒)?)?\]?\s*[:：]?\s*|^\s*\[?(\d+):(\d{2})\]?\s*')
KIND = re.compile(r'^\s*(字幕|屏幕字|on[- ]?screen|caption|说|旁白|台词|vo|voice ?over|say|画面|镜头|shot|visual)\s*[:：]\s*', re.I)


def parse(text):
    out, t = [], 0.0
    for raw in text.splitlines():
        s = raw.strip()
        if not s or s.startswith('#'):
            continue
        m = TIME.match(s)
        if m and m.group(0).strip():
            if m.group(3):
                t = int(m.group(3)) * 60 + int(m.group(4))
            elif m.group(1):
                t = float(m.group(1))
            s = s[m.end():]
        k = KIND.match(s)
        kind = 'text'
        if k:
            w = k.group(1).lower()
            kind = 'shot' if w in ('画面', '镜头', 'shot', 'visual') else 'say' if w in ('说', '旁白', '台词', 'vo', 'voiceover', 'voice over', 'say') else 'text'
            s = s[k.end():]
        out.append({'t': t, 'kind': kind, 'text': s.strip()})
    return out


def check(path, out_dir=None):
    path = Path(path)
    items = parse(path.read_text(encoding='utf-8'))
    out_dir = Path(out_dir) if out_dir else path.parent / 'hookcheck' / (path.stem + '_script')
    out_dir.mkdir(parents=True, exist_ok=True)
    words_said = [x for x in items if x['kind'] in ('text', 'say')]
    first = words_said[0]['text'] if words_said else ''
    flags = []
    if not items:
        flags.append('脚本是空的')
    if first:
        if rules.GREET.search(first):
            flags.append(f'高：第一句「{first[:40]}」是打招呼或「今天我来」，前 1.5 秒没给任何理由留下')
        if rules.MIDVERB.search(first):
            flags.append(f'中：第一句「{first[:40]}」从半句的动词开始，没有主语')
        elif rules.SELF.search(first):
            flags.append(f'中：第一句「{first[:40]}」主语是自己，观众要先猜和自己有什么关系')
        w = rules.words(first)
        rs = rules.read_secs(first)
        if w > 10:
            flags.append(f'中：第一句 {w} 个词，读完要 {rs:.1f} 秒，屏幕字最好 10 个词以内')
    jar = rules.jargon([{'text': x['text'], 'pt': 30} for x in items if x['t'] < 3 and x['kind'] != 'shot'])
    if len(jar) >= 2:
        flags.append(f'中：前 3 秒有专业词 {"、".join(jar[:5])}，不学这个的人会觉得和自己无关')
    shots = [x for x in items if x['kind'] == 'shot']
    if not shots:
        flags.append('提醒：脚本里没写画面，第 1 秒看到什么要写出来（写「画面：」开头的一行）')
    elif shots[0]['t'] > 0.5:
        flags.append(f'中：第一个画面写在 {shots[0]["t"]:.1f} 秒，第 0 秒看到什么没写')
    pay = [x for x in items if re.search(r'结果|答案|result|answer|reveal|before|after|对比', x['text'], re.I)]
    if pay and pay[0]['t'] > 3:
        flags.append(f'中：结果或答案写在 {pay[0]["t"]:.1f} 秒，超过 3 秒才兑现')
    tail = items[-3:] if items else []
    if not any(rules_cta(x['text']) for x in tail):
        flags.append('提醒：最后几行没写去向（link in bio、网址、关注、评论区）')
    L = ['# 脚本检查（拍之前）', '', f'- 脚本：{path}', f'- 一共 {len(items)} 行，第一句：「{first}」', '', '## 规则查到的', '']
    L += [f'- {f}' for f in flags] or ['- 没查到问题（规则只查字面，画面和节奏要拍出来再 scan）']
    L += ['', '## 逐行', ''] + [f"- {x['t']:.1f}s [{x['kind']}] {x['text']}" for x in items]
    L += ['', '## 看的人接着写', '',
          '- 三种不同类型的重剪法（从结果先放、动作切入、数字开场、前后对照、屏幕提问、反常识里挑三种），每个写第 1 秒画面、屏幕字（英文 10 个词以内）、为什么。',
          '- 该保留的 1 到 3 条。',
          '- 不要编播放量、留存百分比。拍完以后用 scan 查成片，规则会量画面、字号、遮挡、声音。']
    (out_dir / 'script_check.md').write_text('\n'.join(L), encoding='utf-8')
    return out_dir / 'script_check.md', flags


def rules_cta(s):
    from measure import CTA
    return bool(CTA.search(s))
