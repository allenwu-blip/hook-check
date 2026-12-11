"""判断层：自动草稿、给看图的人的稿子（judge.md）、judgment.json 的检查（lint）、report.md。

分工：数和风险等级由脚本出（可复现，能校准）；逐秒的画面描述、原因措辞、三种重剪法，
由调用工具的 agent 看一次 sheet_phone.jpg 后写进 judgment.json。没写就用自动草稿，报告上标「自动草稿」。
"""
import json, re
from pathlib import Path

from rules import hook_group, group_text, words, read_secs, LV, TAG_ZH, TAG_EN

VAGUE = re.compile(r'(不够吸引|吸引力不足|更有吸引力|提升吸引|不够抓人|节奏(有点|比较)?慢$|更有趣|more engaging|not engaging|more compelling|boring|lacks? (a )?hook)', re.I)
TYPES_ZH = ['结果先放', '动作切入', '数字开场', '前后对照', '屏幕提问', '反常识']
TYPES_EN = ['Payoff first', 'Cut into the action', 'Number up front', 'Before and after', 'Question on screen', 'Counter-intuitive claim']


def screen_desc(m, r, k, lang):
    fr = next((f for f in m['frames'] if abs(f['t'] - k) < 1e-6), None)
    if not fr:
        return ''
    g = group_text(hook_group(fr))
    tags = r['seconds'][k]['tags']
    parts = []
    if g:
        parts.append(f'大字「{g[:40]}」' if lang == 'zh' else f'main text "{g[:40]}"')
    if fr['faces']:
        parts.append(f'人脸 {len(fr["faces"])} 张' if lang == 'zh' else f'{len(fr["faces"])} face(s)')
    if fr['n_small'] >= 8:
        parts.append(f'{fr["n_small"]} 行小字' if lang == 'zh' else f'{fr["n_small"]} lines of small text')
    bins = [b for b in r['bins'] if k <= b['t0'] < k + 1]
    mv = []
    for b in bins:
        name = (TAG_ZH if lang == 'zh' else TAG_EN)[b['tag']]
        mv.append(f"{b['t0']:.1f}s {name} {b['span_chg'] * 100:.1f}%")
    cuts = [c for c in m['cuts'] if k <= c < k + 1]
    if cuts:
        mv.append(('剪切 ' if lang == 'zh' else 'cut ') + ', '.join(f'{c:.1f}s' for c in cuts))
    parts.append('，'.join(mv) if lang == 'zh' else ', '.join(mv))
    return ('。' if lang == 'zh' else '; ').join(parts)


def heard_desc(m, k, lang):
    asr = m.get('asr')
    au = m['audio']
    if not au.get('has_audio'):
        return '没有音轨' if lang == 'zh' else 'no audio track'
    Ms = [x['M'] for x in au.get('momentary', []) if k + 0.4 <= x['t'] <= k + 1.4]
    lv = f'{max(Ms):.0f} LUFS' if Ms else ''
    gaps = [g for g in au.get('gaps', []) if g[0] < k + 1 and g[1] > k]
    gap = ('，' if lang == 'zh' else ', ') + (f'{gaps[0][0]:.1f}–{gaps[0][1]:.1f}s 断声' if lang == 'zh' else f'silence {gaps[0][0]:.1f}–{gaps[0][1]:.1f}s') if gaps else ''
    if asr and asr.get('words') is not None:
        ws = [w['w'] for w in asr['words'] if k <= w['t0'] < k + 1]
        if ws:
            return f'「{" ".join(ws)}」' + gap if lang == 'zh' else f'"{" ".join(ws)}"' + gap
        return (f'没人声，音乐或音效 {lv}' if lang == 'zh' else f'no speech, music or effects {lv}') + gap
    return (f'声音 {lv}（没转写）' if lang == 'zh' else f'sound {lv} (not transcribed)') + gap


def draft(m, r):
    secs = []
    for s in r['seconds']:
        k = s['t']
        f = s['flags'][0] if s['flags'] else None
        p = s['pos'][0] if s['pos'] else None
        secs.append({'t': k, 'level': s['level'], 'rule_level': s['level'],
                     'screen_zh': screen_desc(m, r, k, 'zh'), 'screen_en': screen_desc(m, r, k, 'en'),
                     'heard_zh': heard_desc(m, k, 'zh'), 'heard_en': heard_desc(m, k, 'en'),
                     'reason_zh': f['zh'] if f else (p['zh'] if p else '这一秒有新东西，没有掉人的信号'),
                     'reason_en': f['en'] if f else (p['en'] if p else 'Something new this second; no drop-off signal'),
                     'fix_zh': f['fix_zh'] if f else '', 'fix_en': f['fix_en'] if f else '',
                     'flags': [x['id'] for x in s['flags']]})
    top = sorted([x for x in r['flags'] if x['kind'] == 'risk'], key=lambda x: (-LV[x['level']], x['t0']))[:2]
    v = r['verdict']
    line_zh = '。'.join(x['zh'] for x in top) if top else '前 6 秒每秒都有新东西，没量到掉人的信号'
    line_en = '; '.join(x['en'] for x in top) if top else 'Something new every second; no drop-off signal measured'
    # 三个开头的自动草稿：只给有数的骨架，文案要看图的人改
    spans = r['spans']
    pay = next((s for s in spans if s['t0'] > 0 and s['text']), None)
    first_big = next((b['t0'] for b in r['bins'] if b['t0'] >= 0.5 and b['tag'] in ('big', 'cut')), None)
    hook = r['hook_text']
    short = ' '.join(hook.split()[:6]) if hook else ''
    ops = [
        {'type_zh': '结果先放', 'type_en': 'Payoff first',
         'first_shot_zh': f'把 {pay["t0"]:.1f} 秒那一帧（「{pay["text"][:30]}」）提到第 1 秒' if pay else '第 1 秒直接放结果画面',
         'first_shot_en': f'Open on the {pay["t0"]:.1f}s frame ("{pay["text"][:30]}")' if pay else 'Open on the result',
         'on_screen_zh': pay['text'][:40] if pay else '（看图后写）', 'on_screen_en': pay['text'][:40] if pay else '(write after viewing)',
         'say_zh': '', 'say_en': '', 'why_zh': '先让人看到得到什么，再倒回去讲怎么做', 'why_en': 'Show the payoff first, then rewind to how'},
        {'type_zh': '动作切入', 'type_en': 'Cut into the action',
         'first_shot_zh': f'从 {first_big:.1f} 秒的大变化开始，剪掉前面 {first_big:.1f} 秒' if first_big else '从第一个动作开始',
         'first_shot_en': f'Start at the {first_big:.1f}s change; cut the first {first_big:.1f}s' if first_big else 'Start on the first action',
         'on_screen_zh': short or '（看图后写）', 'on_screen_en': short or '(write after viewing)',
         'say_zh': '', 'say_en': '', 'why_zh': '第 1 帧就在动，不给划走的空档', 'why_en': 'Motion from frame 1 leaves no gap to swipe'},
        {'type_zh': '屏幕提问', 'type_en': 'Question on screen',
         'first_shot_zh': '（看图后写）', 'first_shot_en': '(write after viewing)',
         'on_screen_zh': '（看图后写，一句问题，6 个词以内）', 'on_screen_en': '(write after viewing: one question, 6 words max)',
         'say_zh': '', 'say_en': '', 'why_zh': '', 'why_en': ''}]
    keep = [{'zh': p['zh'], 'en': p['en']} for p in r['pos'][:3]]
    jar = r.get('jargon', [])
    aud = {'level': 'narrow' if len(jar) >= 2 else 'medium',
           'zh': (f'前 3 秒大字里有专业词 {"、".join(jar[:4])}，只有学这个的人看得懂（自动草稿，看图后改）' if len(jar) >= 2 else '（看图后写：开头招的是谁，多宽）'),
           'en': (f'Specialist terms in the first 3 s ({", ".join(jar[:4])}); only people in that subject get it (auto draft)' if len(jar) >= 2 else '(write after viewing: who the opening is for, how wide)')}
    acc = r.get('account')
    fit = {'level': 'unknown', 'zh': (f'号：{acc["handle"]}，{acc["audience_zh"]}（看图后判对不对得上）' if acc else '没给 --account，号对不对得上没判'),
           'en': (f'Account {acc["handle"]}: {acc["audience_en"]} (judge the fit after viewing)' if acc else 'No --account given; fit not judged')}
    return {'draft': True, 'verdict': {'level': v, 'line_zh': line_zh, 'line_en': line_en},
            'seconds': secs, 'openings': ops, 'keep': keep, 'audience': aud, 'fit': fit, 'judge': 'auto-draft'}


def judge_md(m, r, run_dir):
    L = []
    L.append(f"# 看图稿：{m['name']}\n")
    L.append('看 `sheet_phone.jpg` 一次（0 到 7.5 秒每 0.5 秒一帧，信息流里一格的大小，绿框是 18pt 以上的字，黄框 13 到 18pt，蓝框人脸），'
             '再对着下面的数，把 `judgment.draft.json` 另存成 `judgment.json` 改好，然后跑 `hookcheck.sh render <这个目录>`。\n')
    info = m['info']
    act = m['luma'].get('active', {})
    L.append('## 量到的\n')
    L.append(f"- 时长 {info['duration']:.1f}s，{info['w']}x{info['h']}，{info['fps']}fps；画面占屏 {act.get('frac', 1) * 100:.0f}%；首帧亮度 {m['luma']['first_frame_luma']}")
    L.append(f"- 剪切：{', '.join(f'{c:.2f}s' for c in m['cuts']) or '前 8 秒没有'}；第一次新东西 {r['first_new_t']}s")
    au = m['audio']
    L.append(f"- 声音：第一次出声 {au.get('first_sound_t')}s，断声 {au.get('gaps')}，整条 {au.get('integrated_lufs')} LUFS，真峰值 {au.get('true_peak_dbfs')} dBFS")
    asr = m.get('asr')
    if asr and asr.get('segments') is not None:
        L.append('- 转写（前 8.5 秒）：' + (' / '.join(f"{s['t0']:.1f}-{s['t1']:.1f}s「{s['text']}」" for s in asr['segments']) or '没有可信的人声'))
    else:
        L.append('- 转写：没跑（--asr off，或者不是 Apple 芯片 Mac）。听到什么只能靠响度，别编台词。')
    L.append('- 每 0.5 秒：')
    for b in r['bins'][:16]:
        fr = next((f for f in m['frames'] if abs(f['t'] - b['t0']) < 1e-6), None)
        g = group_text(hook_group(fr)) if fr else ''
        L.append(f"  - {b['t0']:.1f}s {TAG_ZH[b['tag']]} 变化 {b['span_chg'] * 100:.2f}% 平移 {b['pan_px']:.0f}px"
                 + (f"｜大字「{g[:50]}」" if g else '') + (f"｜人脸 {len(fr['faces'])}" if fr and fr['faces'] else '')
                 + (f"｜小字 {fr['n_small']} 行" if fr and fr['n_small'] else ''))
    L.append('- 大字段：' + '；'.join(f"{s['t0']:.1f}-{s['t1']:.1f}s「{s['text'][:40]}」" for s in r['spans'] if s['text']))
    tl = m.get('tail') or {}
    if tl.get('end'):
        L.append(f"- 片尾：全长 {tl['end']:.1f}s，最后一次大变化 {tl.get('last_big_change_t')}s，最后一次换字 {tl.get('last_text_change_t')}s，拖 {tl.get('dead_tail_s')}s；"
                 + ('去向字：' + '；'.join(f"{c['t']:.1f}s「{c['text'][:30]}」" for c in tl.get('cta', [])[-3:]) if tl.get('cta') else '最后 6 秒没有去向字'))
        md = tl.get('mid') or {}
        if md:
            L.append(f"- 6 秒以后最长一段没有大变化：{md['from']:.1f} 到 {md['to']:.1f} 秒，{md['longest_still_s']:.1f} 秒")
        L.append('  - 片尾大字：' + ' / '.join(f"{f['t']:.1f}s「{f['big_text'][:40]}」" for f in tl.get('frames', [])[::3]))
    L.append(f"- 前 3 秒的专业词（粗筛）：{'、'.join(r.get('jargon', [])) or '没有'}")
    acc = r.get('account')
    if acc:
        g = lambda k: acc.get(k + '_zh') or acc.get(k + '_en') or '没写'
        L.append(f"- 要发的号：{acc.get('handle', '?')}（{acc.get('platform', '?')}）。冲什么来的：{g('audience')} 合适：{g('fits')}。不合适：{g('misfits')}")
    else:
        L.append('- 没给 --account：fit 写「没判」，level 用 unknown。')
    L.append('\n## 规则判的风险（逐秒）\n')
    for s in r['seconds']:
        L.append(f"- {s['t']}s {s['level']}：" + ('；'.join(f"{f['id']} {f['zh']}" for f in s['flags'][:3]) or '无'))
    L.append('\n## 检查清单（不进逐秒风险）\n')
    for f in r['flags']:
        if f['kind'] == 'check':
            L.append(f"- {f['id']} {f['zh']}")
    L.append('\n## 写的时候照这几条\n')
    L.append('- 每秒的原因要落到第几秒、哪个元素、量到的数或画面里看得到的东西。不准写「不够吸引人」这类空话，lint 会拦。')
    L.append('- 画面描述照拼图写：主体是什么、在干什么、字说了什么。看不清的别猜，写「看不清」。')
    L.append('- 规则等级可以改，改了写 override_zh 说为什么（比如字幕跟着唱，读字速度不算）。')
    L.append('- 三种重剪法用不同类型（结果先放、动作切入、数字开场、前后对照、屏幕提问、反常识），每个写第 1 秒画面、第一句屏幕字，有人声再写说什么。只用这条片子里已有的素材和事实，不编数字。')
    L.append('- 中英两份都写（en 字段给英文平台），屏幕字英文 10 个词以内。')
    L.append('- audience：这个开头招的是谁，level 用 wide（大多数刷到的人）、medium、narrow（只有一小群人），写一句为什么。')
    L.append('- fit：开头和要发的号、平台对不对得上，level 用 good、partial、poor（没给号就 unknown），写一句为什么。')
    L.append('- keep：该保留的 1 到 3 条，改的人别把好的一起改掉。')
    (Path(run_dir) / 'judge.md').write_text('\n'.join(L), encoding='utf-8')


def lint(j, r):
    errs = []
    n = int(r.get('window', 6))
    secs = j.get('seconds', [])
    if [s.get('t') for s in secs] != list(range(n)):
        errs.append(f'seconds 要正好 {n} 条，t 从 0 到 {n - 1}')
    for s in secs:
        t = s.get('t')
        if s.get('level') not in LV:
            errs.append(f'{t}s level 只能是 low、medium、high')
            continue
        for lang in ('zh', 'en'):
            for k in ('screen', 'reason'):
                if not (s.get(f'{k}_{lang}') or '').strip():
                    errs.append(f'{t}s 缺 {k}_{lang}')
            rs = s.get(f'reason_{lang}', '')
            if VAGUE.search(rs) and not re.search(r'\d|「|“|"', rs):
                errs.append(f'{t}s reason_{lang} 是空话（{rs[:30]}），要写第几秒、哪个元素、量到多少')
            if s['level'] != 'low' and not (s.get(f'fix_{lang}') or '').strip():
                errs.append(f'{t}s 是 {s["level"]}，缺 fix_{lang}（改成什么）')
        rl = r['seconds'][t]['level'] if t is not None and t < len(r['seconds']) else 'low'
        if LV[rl] - LV[s['level']] >= 2 and not (s.get('override_zh') or '').strip():
            errs.append(f'{t}s 规则判 {rl}，你判 {s["level"]}，降两级要写 override_zh 说为什么')
    ops = j.get('openings', [])
    if len(ops) != 3:
        errs.append('openings 要正好 3 个')
    types = [o.get('type_zh') for o in ops]
    if len(set(types)) != len(types):
        errs.append('三个开头的类型要不一样')
    for i, o in enumerate(ops):
        for k in ('type', 'first_shot', 'on_screen'):
            for lang in ('zh', 'en'):
                v = (o.get(f'{k}_{lang}') or '').strip()
                if not v or '看图后写' in v or 'write after viewing' in v:
                    errs.append(f'开头 {i + 1} 缺 {k}_{lang}')
        if len((o.get('on_screen_en') or '').split()) > 12:
            errs.append(f'开头 {i + 1} 的 on_screen_en 超过 12 个词')
    zh_bad = []
    def walk(o, path=''):
        if isinstance(o, dict):
            for k, v in o.items():
                walk(v, f'{path}.{k}')
        elif isinstance(o, list):
            for i, v in enumerate(o):
                walk(v, f'{path}[{i}]')
        elif isinstance(o, str) and path.endswith('_zh') or (isinstance(o, str) and path.endswith('.zh')):
            if re.search(r'[；—]|(?<![0-9a-zA-Z])/(?![0-9a-zA-Z])', o):
                zh_bad.append(path)
    walk(j)
    if zh_bad:
        errs.append('中文只用逗号句号，这几处有分号、破折号或斜杠：' + '、'.join(zh_bad[:4]))
    au = j.get('audience') or {}
    if au.get('level') not in ('wide', 'medium', 'narrow') or '看图后写' in au.get('zh', '') or not au.get('en'):
        errs.append('audience 要写 level（wide、medium、narrow）和 zh、en 两句')
    ft = j.get('fit') or {}
    if r.get('account') and (ft.get('level') not in ('good', 'partial', 'poor') or '看图后判' in ft.get('zh', '')):
        errs.append('给了 --account，fit 要判 good、partial、poor，并写 zh、en 理由')
    v = j.get('verdict', {})
    if v.get('level') not in ('post', 'fix', 'recut'):
        errs.append('verdict.level 只能是 post、fix、recut')
    for lang in ('zh', 'en'):
        if not (v.get(f'line_{lang}') or '').strip():
            errs.append(f'verdict 缺 line_{lang}')
    return errs


def report_md(m, r, j, run_dir, bench):
    P = {'tiktok': 'TikTok', 'reels': 'Reels', 'shorts': 'Shorts', 'douyin': '抖音'}
    out = []
    for lang in ('zh', 'en'):
        zh = lang == 'zh'
        V = {'zh': {'recut': '重剪开头', 'fix': '先改再发', 'post': '可以发'}, 'en': {'recut': 'Re-cut', 'fix': 'Fix first', 'post': 'Ready'}}[lang]
        LZ = {'zh': {'high': '高', 'medium': '中', 'low': '低'}, 'en': {'high': 'High', 'medium': 'Medium', 'low': 'Low'}}[lang]
        if zh:
            out.append(f"# 开头 6 秒实测：{m['name']}\n")
            out.append(f"结论：**{V[j['verdict']['level']]}**（规则分 {r['score']}/100，未校准）{'（自动草稿）' if j.get('draft') else ''}\n")
        else:
            out.append(f"\n---\n\n# Opening audit, 0 to 6 s: {m['name']}\n")
            out.append(f"Result: **{V[j['verdict']['level']]}** (rule score {r['score']}/100, uncalibrated){' (auto draft)' if j.get('draft') else ''}\n")
        out.append(j['verdict']['line_' + lang] + '\n')
        # 实测检查在前
        out.append('## ' + ('实测检查' if zh else 'Measured checks') + '\n')
        cov = [c for c in r['cover'] if c['tier'] != 'envelope']
        if zh:
            out.append('- 平台界面遮挡：' + ('0 处' if not cov else '。'.join(sorted(set(f"{c['t0']:.1f}s「{c['text'][:24]}」{P[c['platform']]} {c['zone_zh']}{'' if c['tier'] == 'measured' else '（估）'}" for c in cov)))))
        else:
            out.append('- UI overlap: ' + ('none' if not cov else '; '.join(sorted(set(f"{c['t0']:.1f}s \"{c['text'][:24]}\" {P[c['platform']]} {c['zone_en']}{'' if c['tier'] == 'measured' else ' (est.)'}" for c in cov)))))
        for f in r['flags']:
            if f['kind'] == 'check':
                out.append(f"- {f[lang]}")
        if bench:
            out.append('\n' + ('### 和对照片比前 3 秒' if zh else '### First 3 s vs. your reference videos') + '\n')
            out.append('| ' + ' | '.join([('项' if zh else 'Item')] + [c.get('label_' + lang, c['label_zh']) for c in bench['columns']]) + ' |')
            out.append('|' + '---|' * (len(bench['columns']) + 1))
            for row in bench['rows']:
                vals = [str(v) + (' **落后**' if zh and i == 0 and row.get('behind') else ' **behind**' if i == 0 and row.get('behind') else '') for i, v in enumerate(row['values'])]
                out.append('| ' + ' | '.join([row['label_' + lang]] + vals) + ' |')
            out.append('\n' + bench['note_' + lang])
        # 可能划走的点
        out.append('\n## ' + ('可能划走的点' if zh else 'Where viewers may swipe') + '\n')
        out.append('| ' + ' | '.join(('时间', '风险', '量到的', '为什么会划走', '怎么剪') if zh else ('When', 'Risk', 'Measured', 'Why it costs viewers', 'Edit')) + ' |')
        out.append('|---|---|---|---|---|')
        for s in j['seconds']:
            meas = s['screen_' + lang] + ((' ' + ('声音：' if zh else 'Audio: ') + s['heard_' + lang]) if s.get('heard_' + lang) else '')
            fx = s.get('fix_' + lang, '') if s['level'] != 'low' else ''
            cell = lambda t: str(t).replace('|', '/').replace('\n', ' ')
            out.append(f"| {s['t']}-{s['t'] + 1}s | {LZ[s['level']]} | {cell(meas)} | {cell(s['reason_' + lang])} | {cell(fx)} |")
        out.append('\n## ' + ('三种重剪法' if zh else 'Three re-cut recipes') + '\n')
        for i, o in enumerate(j['openings']):
            lab = chr(65 + i)
            if zh:
                out.append(f"{lab}. **{o['type_zh']}**　开场镜头：{o['first_shot_zh']}　字卡：{o['on_screen_zh']}" + (f"　旁白：{o['say_zh']}" if o.get('say_zh') else '') + (f"　依据：{o['why_zh']}" if o.get('why_zh') else ''))
            else:
                out.append(f"{lab}. **{o['type_en']}**  Opening frame: {o['first_shot_en']}  Caption card: {o['on_screen_en']}" + (f"  Voice line: {o['say_en']}" if o.get('say_en') else '') + (f"  Why it holds: {o['why_en']}" if o.get('why_en') else ''))
        if j.get('keep'):
            out.append('\n## ' + ('别动这些' if zh else 'Leave as is') + '\n')
            out += [f"- {k.get(lang) or k.get('zh')}" for k in j['keep']]
    (Path(run_dir) / 'report.md').write_text('\n'.join(out), encoding='utf-8')
