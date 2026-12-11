"""hook-check 规则层：把测量值变成逐 0.5 秒的风险，每条风险都写清第几秒、哪个元素、量到多少、改成什么。

规则出处：短视频剪辑的通行做法。超过 1.5 秒画面没变算掉人；钩子 3 秒内要兑现；首帧缩到手机大小要认得出；
开头先说事，不先打招呼、不放片头；第一句别拖；前 6 秒别有长停顿和长时间静止。
阈值是第一版定的，靠 calibration.csv 慢慢调，别当真理。
"""
import re

LV = {'low': 0, 'medium': 1, 'high': 2}
LV_ZH = {'low': '低', 'medium': '中', 'high': '高'}
STILL, SMALL = 0.0015, 0.02           # 0.5 秒内变化面积：< 0.15% 定住；0.15% 到 2% 小动；≥ 2% 大动
PLAT_ZH = {'tiktok': 'TikTok', 'reels': 'Reels', 'shorts': 'Shorts', 'douyin': '抖音'}
GREET = re.compile(r"^\s*(hi|hey|hello|welcome|what'?s up|so,? (today|in this)|today i|in this video|大家好|哈喽|嗨|欢迎|今天(我|给大家|来)|这期)", re.I)
SELF = re.compile(r"^\s*(i\b|i'm|i’m|i've|i’ve|my\b|we\b|we're|our\b|so i\b|我|我们)", re.I)
MIDVERB = re.compile(r"^\s*(asked|made|built|tried|told|got|went|turned|spent|used)\b", re.I)


def tag_of(b):
    if b['cuts']:
        return 'cut'
    if b['span_chg'] >= SMALL or b['pan_px'] > 40:
        return 'big'
    if b['span_chg'] >= STILL or b['pan_px'] > 6:
        return 'small'
    return 'still'


TAG_ZH = {'cut': '剪切', 'big': '大变化', 'small': '小变化', 'still': '定住'}
TAG_EN = {'cut': 'cut', 'big': 'big change', 'small': 'small change', 'still': 'frozen'}


def norm(s):
    return re.sub(r'[^a-z0-9㐀-鿿]+', ' ', s.lower()).strip()


def hook_group(f):
    """一帧里最显眼的那一块字：从最大的一行出发，把字号相近（≥80%）、上下挨着的行并进来，按从上到下排。"""
    big = [l for l in f['lines'] if l['pt'] >= 13]
    if not big:
        return []
    top = max(big, key=lambda l: l['pt'])
    g = [top]
    grew = True
    while grew:
        grew = False
        y0 = min(l['sbox'][1] for l in g); y1 = max(l['sbox'][3] for l in g)
        for l in big:
            if l in g or l['pt'] < 0.8 * top['pt']:
                continue
            h = l['sbox'][3] - l['sbox'][1]
            gap = max(l['sbox'][1] - y1, y0 - l['sbox'][3])
            if gap <= 1.2 * h:
                g.append(l); grew = True
    return sorted(g, key=lambda l: (l['sbox'][1], l['sbox'][0]))


def read_secs(s):
    """读完要几秒：英文一秒 4 个词，中文一秒 8 个字（手机信息流里扫读的速度，第一版的数）。"""
    cjk = len(re.findall(r'[\u3400-\u9fff]', s))
    lat = len(re.findall(r"[A-Za-z0-9]+(?:['’][A-Za-z]+)?", s))
    return lat / 4 + cjk / 8


def group_text(g):
    return ' '.join(l['text'] for l in g).strip()


def jacc(a, b):
    A, B = set(norm(a).split()), set(norm(b).split())
    if not A and not B:
        return 1.0
    return len(A & B) / max(1, len(A | B))


def text_events(frames):
    """最显眼的字什么时候换了。返回 [(t, 新字)]，以及每段字挂了多久。"""
    ev, spans = [], []
    prev, start = None, 0.0
    for f in frames:
        txt = group_text(hook_group(f))
        if prev is None:
            prev, start = txt, f['t']
            continue
        if jacc(prev, txt) < 0.5:
            ev.append((f['t'], txt))
            spans.append({'text': prev, 't0': start, 't1': f['t']})
            prev, start = txt, f['t']
    if frames:
        spans.append({'text': prev, 't0': start, 't1': frames[-1]['t'] + 0.5, 'open': True})
    return ev, spans


def words(s):
    return len(re.findall(r'[㐀-鿿]', s)) + len(re.findall(r"[A-Za-z0-9]+(?:['’][A-Za-z]+)?", s))


def flag(fid, t0, t1, level, element, value, zh, en, fix_zh, fix_en, kind='risk'):
    return {'id': fid, 't0': round(t0, 2), 't1': round(t1, 2), 'level': level, 'element': element, 'value': value,
            'zh': zh, 'en': en, 'fix_zh': fix_zh, 'fix_en': fix_en, 'kind': kind}


def evaluate(m, window=6.0, platforms=('tiktok', 'reels', 'shorts')):
    bins = [b for b in m['bins'] if b['t0'] < window + 2.0]
    for b in bins:
        b['tag'] = tag_of(b)
    frames = m['frames']
    f0 = frames[0]
    au = m['audio']
    asr = m.get('asr') or {}
    flags, pos = [], []
    ev, spans = text_events(frames)

    # ---- 首帧 ----
    g0 = hook_group(f0)
    hook = group_text(g0)
    hook_pt = max([l['pt'] for l in g0], default=0)
    n_small0 = f0['n_small']
    face0 = max([fc['area'] for fc in f0['faces']], default=0)
    anchor = bool(g0) or face0 >= 0.01 or f0['animals']
    if m['luma']['first_frame_luma'] < 20:
        flags.append(flag('F3a', 0, 0.5, 'high', '首帧', f"平均亮度 {m['luma']['first_frame_luma']}/255",
                          f"0 秒是黑场（平均亮度 {m['luma']['first_frame_luma']}），刷到时什么都看不到",
                          f"0s is a black frame (mean luma {m['luma']['first_frame_luma']}/255); nothing to see in the feed",
                          '删掉黑场和淡入，第 1 帧就放主体', 'Cut the fade-in; open on the subject at frame 1'))
    if not anchor:
        flags.append(flag('F3b', 0, 1.0, 'high', '首帧', f'≥13pt 的字 0 行，人脸 0',
                          '首帧没有手机上读得出的字，也没有人脸或动物，缩到信息流大小认不出一样东西',
                          'Frame 1 has no text readable on a phone and no face or animal; nothing to recognize at feed size',
                          '第 1 帧放一样一眼认得出的东西：人脸、结果画面，或 18pt 以上的一句话', 'Open on one thing that reads at a glance: a face, the result, or one line of 18pt+ text'))
    if n_small0 >= 12:
        lv = 'high' if hook_pt < 18 else 'medium'
        flags.append(flag('F3c', 0, 1.0, lv, '首帧小字', f'{n_small0} 行小于 13pt',
                          f'首帧有 {n_small0} 行手机上小于 13pt 的小字，一屏密字，眼睛不知道先看哪',
                          f'Frame 1 has {n_small0} lines of text under 13pt on a phone; a wall of small text with no clear focus',
                          '开头 1 秒把页面放大到只剩要看的那一块，或者先放结果再回到页面', 'For the first second crop in on the one block that matters, or open on the result'))
    if hook and read_secs(hook) > 3.0:
        flags.append(flag('F3d', 0, 1.0, 'medium', '首屏大字', f'{words(hook)} 个词，读完约 {read_secs(hook):.1f} 秒',
                          f'第一屏大字有 {words(hook)} 个词（「{hook[:40]}」），读完要 {read_secs(hook):.1f} 秒，刷的人只给 1 秒',
                          f'The first on-screen line is {words(hook)} words ("{hook[:40]}"), about {read_secs(hook):.1f}s to read; scrollers give it 1s',
                          '压到 6 个词以内，只留观众的处境或反常的那一点', 'Cut it to 6 words or fewer: the viewer\'s situation or the one odd detail'))
    first_line = (asr.get('first_sentence') or '').strip() or hook
    if first_line and GREET.search(first_line):
        flags.append(flag('F6a', 0, 1.5, 'high', '第一句', f'「{first_line[:30]}」',
                          f'第一句是问候或开场白（「{first_line[:30]}」），没给继续看的理由',
                          f'The first line is a greeting or preamble ("{first_line[:30]}"); it gives no reason to stay',
                          '删掉问候，第一句直接说结果或观众的处境', 'Drop the greeting; open with the result or the viewer\'s situation'))
    elif first_line and MIDVERB.search(first_line):
        flags.append(flag('F6c', 0, 1.0, 'medium', '第一句', f'「{first_line[:30]}」',
                          f'第一句从半句开始（「{first_line[:30]}」），没有主语，观众要先猜是谁在做',
                          f'The first line starts mid-sentence ("{first_line[:30]}") with no subject; the viewer has to guess who',
                          '补上主语，最好是观众：「you」或他的处境', 'Add the subject, ideally the viewer: "you" or their situation'))
    elif first_line and SELF.search(first_line):
        flags.append(flag('F6b', 0, 1.0, 'medium', '第一句主语', f'「{first_line[:30]}」',
                          f'第一句主语是自己（「{first_line[:30]}」），观众先要猜和自己有什么关系',
                          f'The first line is about the maker ("{first_line[:30]}"); the viewer has to guess why it matters to them',
                          '主语换成观众：说他的处境或他会得到什么', 'Make the viewer the subject: their situation or what they get'))

    # ---- 画面定住、只有小变化 ----
    def runs(pred):
        out, cur = [], None
        for b in bins:
            if b['t0'] >= window:
                break
            if pred(b):
                cur = [b['t0'], b['t1'], [b]] if cur is None else [cur[0], b['t1'], cur[2] + [b]]
            else:
                if cur:
                    out.append(cur)
                cur = None
        if cur:
            out.append(cur)
        return out

    for t0, t1, bs in runs(lambda b: b['tag'] == 'still'):
        L = t1 - t0
        if t0 == 0 and L <= 0.5:
            continue
        if L >= 1.0:
            lv = 'high' if L >= 1.5 else 'medium'
            flags.append(flag('F1', t0, t1, lv, '画面', f'{t0:.1f}–{t1:.1f} 秒变化 <0.15%',
                              f'{t0:.1f}–{t1:.1f} 秒画面定住（变化面积不到 0.15%），连续 {L:.1f} 秒',
                              f'{t0:.1f}–{t1:.1f}s the picture is frozen (under 0.15% of pixels change) for {L:.1f}s',
                              f'在 {t0 + 0.5:.1f} 秒前加一个变化：推近、切到结果、或把这段剪短', f'Add a change before {t0 + 0.5:.1f}s: push in, cut to the result, or trim this stretch'))
    for t0, t1, bs in runs(lambda b: b['tag'] in ('still', 'small')):
        L = t1 - t0
        if L < 2.0 or (t0 == 0 and L < 2.5):
            continue
        area = max(b['span_chg'] for b in bs) * 100
        ck = [c for c in au.get('clicks', []) if t0 <= c < t1]
        lv = 'high' if L >= 3.0 and len(ck) < L else 'medium'
        fb = max(bs, key=lambda b: b['span_chg'])
        where_zh = where_en = ''
        if fb.get('focus'):
            cy = (fb['focus'][1] + fb['focus'][3]) / 2
            where_zh = '，变化在屏幕' + ('上部' if cy < 640 else '中间' if cy < 1280 else '下部') + f"（y {fb['focus'][1]}–{fb['focus'][3]}）"
            where_en = ', changes sit in the ' + ('top' if cy < 640 else 'middle' if cy < 1280 else 'bottom') + f" third (y {fb['focus'][1]}–{fb['focus'][3]})"
        flags.append(flag('F2', t0, t1, lv, '画面', f'{t0:.1f}–{t1:.1f} 秒最大变化 {area:.1f}%',
                          f'{t0:.1f}–{t1:.1f} 秒只有小变化（最多 {area:.1f}% 的画面在变{where_zh}），手机上看着像没动，{L:.1f} 秒' + (f'，只靠 {len(ck)} 下点击声撑着' if ck else ''),
                          f'{t0:.1f}–{t1:.1f}s only small changes (at most {area:.1f}% of the frame{where_en}); on a phone it reads as static for {L:.1f}s' + (f', carried only by {len(ck)} clicks' if ck else ''),
                          '把正在变的那一块放大到半屏以上，或者剪到 1 秒以内', 'Zoom the changing area to half the screen or more, or trim it under 1 second'))

    # ---- 什么时候第一次给新东西 ----
    new_t = None
    for b in bins:
        if b['t0'] >= 0.5 and b['tag'] in ('cut', 'big'):
            new_t = b['t0']; break
    tev = next((t for t, _ in ev if t >= 0.5), None)
    first_new = min([x for x in (new_t, tev) if x is not None], default=None)
    if first_new is None or first_new > 3.0:
        fn = '窗口内没有' if first_new is None else f'{first_new:.1f} 秒'
        flags.append(flag('F4', 2.5, 3.0, 'high' if first_new is None or first_new > 6 else 'medium', '新信息', fn,
                          f'到 3 秒还没有新画面或新字幕（第一次在 {fn}），钩子说的事还没兑现',
                          f'No new picture or caption by 3s (first one at {fn if first_new else "none in window"}); the hook is not paid off yet',
                          '把兑现的那一帧挪到 1 秒内，或先闪 0.5 秒结果', 'Move the payoff frame inside 1s, or flash the result for 0.5s first'))
    hold = next((s for s in spans if s['t0'] == 0), None)
    if hold and hold['text'] and hold['t1'] > window and hold.get('open'):
        flags.append(flag('F4b', 3.0, window, 'medium', '第一句字幕', f'挂到 {hold["t1"]:.1f} 秒以后',
                          f'第一句字幕从 0 秒挂到 {window:.0f} 秒以后都没换，前 6 秒只说了一件事',
                          f'The first caption stays on from 0s past {window:.0f}s; the opening says only one thing',
                          '3 秒内换第二句，第二句就是兑现', 'Change to a second line within 3s, and make it the payoff'))
    elif hold and hold['text'] and hold['t1'] > 3.5:
        flags.append(flag('F4c', 3.0, min(window, hold['t1']), 'medium', '第一句字幕', f'挂到 {hold["t1"]:.1f} 秒',
                          f'第一句字幕挂到 {hold["t1"]:.1f} 秒才换', f'The first caption stays until {hold["t1"]:.1f}s',
                          '3 秒内换第二句', 'Change to a second line within 3s'))

    # ---- 读得完吗、看得清吗 ----
    speech = asr.get('speech_spans')     # 转写过才有；有人声时字幕跟着说，读字速度不按这个算
    for s in spans:
        if not s['text'] or s['t0'] >= window:
            continue
        D = min(s['t1'], window + 2) - s['t0']
        W = words(s['text'])
        need = read_secs(s['text'])
        if W >= 16:
            flags.append(flag('F7c', s['t0'], min(window, s['t0'] + 1), 'medium', '一屏字数', f'{W} 个词',
                              f'{s["t0"]:.1f} 秒这一屏大字有 {W} 个词，太多', f'{s["t0"]:.1f}s: {W} words of large text on one screen; too many',
                              '一屏不超过 10 个词，拆成两屏', 'Keep it under 10 words per screen; split into two'))
        elif D > 0 and need > 1.25 * D and not s.get('open'):
            talking = speech is None or any(a < s['t1'] and b > s['t0'] for a, b in speech)
            flags.append(flag('F7d', s['t0'], min(window, s['t1']), 'medium', '读字速度', f'{W} 个词挂 {D:.1f} 秒',
                              f'{s["t0"]:.1f}–{s["t1"]:.1f} 秒这句字幕挂 {D:.1f} 秒，静音看要 {need:.1f} 秒才读得完',
                              f'{s["t0"]:.1f}–{s["t1"]:.1f}s: this caption is up {D:.1f}s but needs {need:.1f}s to read with sound off',
                              f'挂到 {need:.1f} 秒，或删到 {max(1, int(W * D / need))} 个词', f'Hold it {need:.1f}s, or cut it to {max(1, int(W * D / need))} words',
                              kind='check' if talking else 'risk'))
    seen = set()
    for f in frames:
        if f['t'] >= window:
            break
        g = hook_group(f)
        for l in f['lines']:
            if l['pt'] < 13 or l['contrast'] is None:
                continue
            key = ('c', norm(l['text'])[:30])
            if key in seen:
                continue
            if l['contrast'] < 3.0 and l in g:
                seen.add(key)
                lv = 'high' if l['contrast'] < 2.0 else 'medium'
                flags.append(flag('F7a', f['t'], f['t'] + 0.5, lv, '字的对比度', f'{l["contrast"]}:1',
                                  f'「{l["text"][:24]}」字和底的对比度只有 {l["contrast"]}:1，手机上在户外看不清',
                                  f'"{l["text"][:24]}" contrast is only {l["contrast"]}:1; hard to read on a phone outdoors',
                                  '加深色底条或描边，对比度到 4.5:1 以上', 'Add a dark bar or outline; reach 4.5:1 or more'))
        if f['lines'] and max(l['pt'] for l in f['lines']) < 13 and f['t'] <= 1.0:
            key = ('s', f['t'])
            seen.add(key)
            mx = max(l['pt'] for l in f['lines'])
            flags.append(flag('F7b', f['t'], f['t'] + 0.5, 'high', '字号', f'最大 {mx}pt',
                              f'{f["t"]:.1f} 秒画面上最大的字在手机上只有 {mx}pt，看不清', f'{f["t"]:.1f}s: the largest text is only {mx}pt on a phone',
                              '主字放到 18pt 以上（1080 宽画面里字高 50 像素以上）', 'Make the main text 18pt+ (50px+ tall on a 1080-wide frame)'))
        for l in g:
            if 13 <= l['pt'] < 16:
                key = ('p', norm(l['text'])[:30])
                if key in seen:
                    continue
                seen.add(key)
                flags.append(flag('F7e', f['t'], f['t'] + 0.5, 'medium', '主字字号', f'{l["pt"]}pt',
                                  f'「{l["text"][:24]}」是这一屏最大的字，手机上只有 {l["pt"]}pt，要凑近才看得清',
                                  f'"{l["text"][:24]}" is the biggest text on screen but only {l["pt"]}pt on a phone',
                                  '主字放到 18pt 以上（1080 宽画面里字高 50 像素以上）', 'Make it 18pt+ (50px+ tall on a 1080-wide frame)'))

    # ---- 字出了画（字框贴到画面左右边，多半有字母被切掉）----
    vw = (m.get('info') or {}).get('w') or 1080
    edge = {}
    for f in frames:
        if f['t'] >= window:
            break
        for l in f['lines']:
            if l['pt'] < 13:
                continue
            bx = l['box']
            if bx[0] <= vw * 0.006 or bx[2] >= vw * 0.994:
                k = norm(l['text'])[:20]
                e = edge.setdefault(k, {'text': l['text'], 't0': f['t'], 't1': f['t'] + 0.5, 'box': bx})
                e['t1'] = f['t'] + 0.5
    for e in edge.values():
        flags.append(flag('E1', e['t0'], e['t1'], 'medium', '字出了画', f"字框 x {e['box'][0]}–{e['box'][2]}（画面宽 {vw}）",
                          f"「{e['text'][:30]}」贴到画面边上，两头的字母多半被切掉了，读出来不完整",
                          f'"{e["text"][:30]}" touches the frame edge, so letters at the ends are probably cut off',
                          '缩小字号或拆成两行，左右各留出画面宽度 10% 以上', 'Make it smaller or split it into two lines; keep at least 10% of the frame width clear on each side'))

    # ---- 平台遮挡（只算要发的平台；最显眼的字和人脸进逐秒风险，别的字只进检查清单）----
    cover = {}
    for f in frames:
        if f['t'] >= window:
            break
        g = hook_group(f)
        fb = next((b for b in bins if abs(b['t0'] - f['t']) < 1e-6), None)
        foc = fb['focus'] if fb and fb.get('focus') and fb['tag'] != 'cut' else None
        def in_focus(l):   # 这 0.5 秒里正在变的那一块（打字、弹出），也算要紧的字
            if not foc:
                return False
            from measure import overlap_frac
            return overlap_frac(l['sbox'], foc) > 0.3
        items = [('text', l, (l in g) or in_focus(l)) for l in f['lines'] if l['pt'] >= 13] + [('face', fc, True) for fc in f['faces'] if fc['area'] >= 0.004]
        for kind, it, main in items:
            for h in it['hits']:
                if h['platform'] not in platforms:
                    continue
                key = (kind, norm(it.get('text', 'face'))[:30], h['platform'], h['tier'] == 'envelope')
                if key in cover:
                    cover[key]['t1'] = f['t'] + 0.5
                    cover[key]['main'] = cover[key]['main'] or main
                    continue
                cover[key] = {'kind': kind, 'text': it.get('text', '人脸'), 'platform': h['platform'], 'zone_zh': h['zh'], 'zone_en': h['en'],
                              'tier': h['tier'], 'frac': h['frac'], 't0': f['t'], 't1': f['t'] + 0.5, 'main': main, 'sbox': it['sbox'], 'pt': it.get('pt'),
                              'official_out': h.get('official_out')}
    m['cover'] = list(cover.values())
    # 同一块界面区盖住的要紧东西合成一条（比如一句句换的歌词都在描述区里），次要的字合成一条检查
    groups = {}
    for c in cover.values():
        if c['tier'] == 'envelope':
            continue
        imp = c['main'] or c['kind'] == 'face'
        key = (imp, c['kind'] == 'face', c['zone_zh'] if False else c['zone_zh'][:4], )
        bx = c['sbox']
        ccy, ccx = (bx[1] + bx[3]) / 2, (bx[0] + bx[2]) / 2
        region = 'top' if ccy < 500 else 'right' if ccx >= 880 else 'bottom'   # 顶栏、右列、底部分开报，不混成一条
        groups.setdefault((imp, c['kind'] == 'face', region), {}).setdefault(c['platform'], []).append(c)
    for (imp, face, region), byp in groups.items():
        cs = [c for v in byp.values() for c in v]
        plats = '、'.join(PLAT_ZH[p] for p in byp)
        plats_en = ', '.join(PLAT_ZH[p].replace('抖音', 'Douyin') for p in byp)
        meas = any(c['tier'] == 'measured' for c in cs)
        t0 = min(c['t0'] for c in cs); t1 = min(window, max(c['t1'] for c in cs))
        texts = []
        for c in sorted(cs, key=lambda c: c['t0']):
            if c['text'] not in texts:
                texts.append(c['text'])
        ys = [c['sbox'][1] for c in cs]; ye = [c['sbox'][3] for c in cs]
        zone = dict(max(cs, key=lambda c: c['frac']))
        cy = sum((c['sbox'][1] + c['sbox'][3]) / 2 for c in cs) / len(cs)
        cx = sum((c['sbox'][0] + c['sbox'][2]) / 2 for c in cs) / len(cs)
        if len(byp) > 1:
            if cy >= 1300:
                zone['zone_zh'], zone['zone_en'] = '底部用户名和描述', 'bottom username and caption block'
            elif cy <= 300:
                zone['zone_zh'], zone['zone_en'] = '顶部栏', 'top bar'
            elif cx >= 880:
                zone['zone_zh'], zone['zone_en'] = '右侧按钮列', 'right button rail'
        if face:
            what, what_en = f'人脸（y {min(ys)}–{max(ye)}）', f'the face (y {min(ys)}–{max(ye)})'
        else:
            ex = '」「'.join(t[:16] for t in texts[:2])
            what = f'「{ex}」等 {len(texts)} 处字（y {min(ys)}–{max(ye)}）' if len(texts) > 1 else f'「{texts[0][:24]}」（y {min(ys)}–{max(ye)}）'
            ex_en = '", "'.join(t[:16] for t in texts[:2])
            what_en = f'"{ex_en}" and {len(texts) - 1} more (y {min(ys)}–{max(ye)})' if len(texts) > 1 else f'"{texts[0][:24]}" (y {min(ys)}–{max(ye)})'
        lv = 'high' if (imp and meas) or face else 'medium'
        offo = all(c.get('official_out') for c in cs)
        off_zh = '，也在官方安全区（广告版）外' if offo else ''
        off_en = '; also outside the official (ads) safe zone' if offo else ''
        flags.append(flag('F8', t0, t1, lv, '平台遮挡', plats,
                          f'{what}在 {plats} 上会被{zone["zone_zh"]}这类界面盖住{"（估的区）" if not meas else ""}{off_zh}' + ('' if imp else '，是次要的字'),
                          f'{what_en} sits under the {zone["zone_en"]} on {plats_en}{" (estimated zone)" if not meas else ""}{off_en}' + ('' if imp else '; secondary text'),
                          '挪进三家官方安全区的交集：x 120–888、y 288–1248（1080x1920），右下 x 780 以右、y 840 以下也空着',
                          'Move it into the overlap of the three official safe zones: x 120–888, y 288–1248 (1080x1920); keep x>780, y>840 clear too',
                          kind='risk' if imp else 'check'))
    act = m['luma'].get('active', {})
    if act and act.get('frac', 1) < 0.8:
        flags.append(flag('I1', 0, window, 'low', '画幅', f'画面占屏幕 {act["frac"] * 100:.0f}%',
                          f'上下或左右有黑边，画面只占手机屏幕 {act["frac"] * 100:.0f}%', f'Letterboxed: the picture fills {act["frac"] * 100:.0f}% of the phone screen',
                          '黑边里放大字幕或把画面裁满竖屏', 'Use the bars for big captions, or crop to full 9:16', kind='check'))
    # ---- 声音 ----
    if not au.get('has_audio'):
        flags.append(flag('F5a', 0, 1.0, 'high', '声音', '没有音轨', '没有音轨，静音刷过去，信息流里少了一半抓人的东西',
                          'No audio track; half of the feed hook is missing', '加音效或配乐，第 0 秒就要有声', 'Add sound from frame 1'))
    else:
        fs = au.get('first_sound_t')
        if fs is None or fs > 0.3:
            flags.append(flag('F5b', 0, min(window, fs or window), 'medium', '声音', f'{fs} 秒才出声' if fs is not None else '窗口内没出声',
                              f'开头 {fs if fs is not None else window} 秒没声音', f'No sound for the first {fs if fs is not None else window}s',
                              '第 0 秒就要有声：一个音效、一个字，或者音乐的重拍', 'Start sound at 0s: an effect, a word, or a beat'))
        for g0_, g1_ in au.get('gaps', []):
            if g0_ >= window:
                continue
            flags.append(flag('F5c', g0_, min(window, g1_), 'medium', '声音', f'{g0_:.1f}–{g1_:.1f} 秒低于 -45 dBFS',
                              f'{g0_:.1f}–{g1_:.1f} 秒声音断了 {g1_ - g0_:.1f} 秒', f'{g0_:.1f}–{g1_:.1f}s: sound drops out for {g1_ - g0_:.1f}s',
                              '这段补底乐或音效，别让声音空着', 'Fill the gap with music or an effect'))
        Ms = [x['M'] for x in au.get('momentary', []) if 0.4 <= x['t'] <= window]
        if Ms:
            Ms.sort()
            med = Ms[len(Ms) // 2]
            m['audio']['median_M'] = med
            if med < -30:
                flags.append(flag('F5d', 0, window, 'medium', '响度', f'中位 {med:.0f} LUFS',
                                  f'前 6 秒声音太小，瞬时响度中位 {med:.0f} LUFS', f'The first 6s are quiet: median momentary loudness {med:.0f} LUFS',
                                  '整条响度拉到 -14 LUFS 左右', 'Normalize the whole video to about -14 LUFS'))

    # ---- 片尾（看整条，不进前 6 秒的逐秒风险）----
    tl = m.get('tail') or {}
    dur = m['info']['duration']
    if tl.get('dead_tail_s') is not None and tl['dead_tail_s'] > 3.0:
        last = dur - tl['dead_tail_s']
        flags.append(flag('E1', last, dur, 'medium', '片尾', f'拖 {tl["dead_tail_s"]:.1f} 秒',
                          f'最后一次换字或大变化在 {last:.1f} 秒，之后又拖了 {tl["dead_tail_s"]:.1f} 秒才结束（全长 {dur:.1f} 秒）',
                          f'The last caption change or big change is at {last:.1f}s; the video then runs {tl["dead_tail_s"]:.1f}s more (total {dur:.1f}s)',
                          '最后一句说完 3 秒内结束', 'End within 3 seconds of the last line', kind='check'))
    md = tl.get('mid') or {}
    if md.get('longest_still_s', 0) > 4.0:
        flags.append(flag('E3', md['from'], md['to'], 'medium', '中段', f'{md["from"]:.1f}-{md["to"]:.1f}s',
                          f'{md["from"]:.1f} 到 {md["to"]:.1f} 秒有 {md["longest_still_s"]:.1f} 秒没有大变化（画面变化都不到 2%）',
                          f'From {md["from"]:.1f}s to {md["to"]:.1f}s nothing big changes for {md["longest_still_s"]:.1f}s (every change under 2%)',
                          '这一段剪到 2 秒以内，或者加一个推近、一句新字幕', 'Trim it under 2s, or add a push-in or a new caption', kind='check'))
    if 'cta' in tl:
        if not tl['cta']:
            flags.append(flag('E2', max(0, dur - 6), dur, 'medium', '片尾去向', '最后 6 秒没有去向',
                              '最后 6 秒没有告诉想要的人去哪（link in bio、网址、关注、评论区）',
                              'The last 6 seconds never say where to go (link in bio, a URL, follow, comment)',
                              '片尾卡写一句去向，比如「link in bio, free preview of unit 1」', 'Add one line on the end card, e.g. "link in bio, free preview of unit 1"', kind='check'))
        else:
            c = tl['cta'][-1]
            if platforms and platforms[0] == 'shorts' and re.search(r'\bbio\b', c['text'], re.I):
                flags.append(flag('E4', c['t'], dur, 'medium', '片尾去向', f'「{c["text"][:30]}」',
                                  f'片尾写「{c["text"][:30]}」，YouTube 频道没有 bio 这个位置，看的人找不到（推断，发前在手机上点一下频道页核一下）',
                                  f'The end card says "{c["text"][:30]}", but a YouTube channel has no "bio" (inferred; check the channel page on a phone before posting)',
                                  'Shorts 版改成「link on my channel」或「链接在频道主页」', 'For Shorts, say "link on my channel"', kind='check'))
            pos.append({'t0': c['t'], 't1': c['t'] + 0.5, 'zh': f'片尾有去向：「{c["text"][:30]}」（{c["pt"]:.0f}pt）', 'en': f'End card says where to go: "{c["text"][:30]}" ({c["pt"]:.0f}pt)', 'end': True})
    # ---- 受众宽窄：前 3 秒的大字里有没有只有一小群人懂的词 ----
    jar = jargon([l for f in frames if f['t'] < 3 for l in f['lines'] if l['pt'] >= 13])
    m['jargon'] = jar
    if len(jar) >= 2:
        flags.append(flag('A1', 0, 3, 'medium', '受众', '、'.join(jar[:5]),
                          f'前 3 秒的大字里有 {len(jar)} 个专业词（{"、".join(jar[:5])}），不学这个的人会觉得和自己无关',
                          f'The first 3 seconds show {len(jar)} specialist terms ({", ".join(jar[:5])}); anyone outside the subject feels it is not for them',
                          '开头换成大多数人都碰到的处境，专业词放到 3 秒以后', 'Open on a situation most viewers share; move the terms after 3s', kind='check'))

    # ---- 好的地方 ----
    if face0 >= 0.01:
        pos.append({'t0': 0, 't1': 0.5, 'zh': f'0 秒就有人脸（占画面 {face0 * 100:.1f}%）', 'en': f'A face from 0s ({face0 * 100:.1f}% of the frame)'})
    if bins and bins[0]['tag'] in ('big', 'cut'):
        pos.append({'t0': 0, 't1': 0.5, 'zh': '一开始就在动', 'en': 'Motion from the first frame'})
    if hook and words(hook) <= 10 and hook_pt >= 18:
        pos.append({'t0': 0, 't1': 1.0, 'zh': f'第一句大字短（{words(hook)} 个词，{hook_pt}pt），手机上一眼能读', 'en': f'Short first line ({words(hook)} words, {hook_pt}pt) reads at a glance'})
    if au.get('first_sound_t') is not None and au['first_sound_t'] <= 0.1:
        pos.append({'t0': 0, 't1': 0.5, 'zh': '第 0 秒就有声', 'en': 'Sound from 0s'})
    cuts3 = [c for c in m['cuts'] if c <= 3]
    if cuts3:
        pos.append({'t0': cuts3[0], 't1': cuts3[0] + 0.5, 'zh': f'{cuts3[0]:.1f} 秒第一次剪切', 'en': f'First cut at {cuts3[0]:.1f}s'})
    for t, txt in ev:
        if t <= 3.0:
            pos.append({'t0': t, 't1': t + 0.5, 'zh': f'{t:.1f} 秒换字幕「{txt[:20]}」', 'en': f'Caption changes at {t:.1f}s ("{txt[:20]}")'})
            break

    # ---- 汇总到每 0.5 秒、每秒 ----
    nb = int(window / 0.5)
    bin_lv = []
    for i in range(nb):
        a, b_ = i * 0.5, (i + 1) * 0.5
        fs_ = [f for f in flags if f['t0'] < b_ and f['t1'] > a and f['kind'] == 'risk']
        bin_lv.append(max([LV[f['level']] for f in fs_], default=0))
    prio = ['F3a', 'F6a', 'F3b', 'F1', 'F2', 'F4', 'F8', 'F3c', 'F3d', 'F6c', 'F6b', 'F7b', 'F7a', 'F7e', 'F4b', 'F4c', 'F7c', 'F7d', 'F5a', 'F5b', 'F5c', 'F5d']
    seconds = []
    for k in range(int(window)):
        fs_ = [f for f in flags if f['t0'] < k + 1 and f['t1'] > k and f['kind'] == 'risk']
        fs_.sort(key=lambda f: (-LV[f['level']], prio.index(f['id']) if f['id'] in prio else 99))
        lv = fs_[0]['level'] if fs_ else 'low'
        ps = [p for p in pos if p['t0'] < k + 1 and p['t1'] > k and not p.get('end')]
        seconds.append({'t': k, 'level': lv, 'flags': fs_, 'pos': ps,
                        'tags': [b['tag'] for b in bins if k <= b['t0'] < k + 1]})
    highs = [s for s in seconds if s['level'] == 'high']
    meds = [s for s in seconds if s['level'] == 'medium']
    if any(s['t'] < 3 for s in highs) or len(highs) >= 3:
        verdict = 'recut'
    elif highs or len(meds) >= 2:
        verdict = 'fix'
    else:
        verdict = 'post'
    score = 100
    for i, lv in enumerate(bin_lv):
        w = 1.5 if i < 6 else 1.0
        score -= w * (8 if lv == 2 else 3 if lv == 1 else 0)
    score = max(0, round(score))
    return {'flags': flags, 'pos': pos, 'bin_levels': bin_lv, 'seconds': seconds, 'verdict': verdict, 'score': score,
            'hook_text': hook, 'hook_pt': hook_pt, 'first_new_t': first_new, 'text_events': ev, 'spans': spans,
            'bins': bins}


_DICT = None
COMMON_ACR = {'AI', 'OK', 'TV', 'PDF', 'FAQ', 'ID', 'URL', 'APP', 'USA', 'UK', 'CEO', 'LOL', 'OMG', 'DM', 'POV', 'FYI', 'ASAP', 'GPA', 'A', 'I', 'AM', 'PM'}


BRANDS = {'finalsprint', 'tiktok', 'youtube', 'instagram', 'iphone', 'chatgpt', 'openai', 'halfrain'}


def jargon(lines):
    """粗筛专业词，只看 18pt 以上的大字（观众真会读的）：词中间有大写（DLList、HashMap）、O(1) 这类式子、3 个字母以上的生僻缩写。
    OCR 会把词粘在一起，所以不拿字典查。语义上窄不窄由看图的人补。"""
    out = []
    for l in lines:
        if l.get('pt', 0) < 18:
            continue
        for tk in re.findall(r"[A-Za-z][A-Za-z0-9+#]*(?:\([^)]{0,6}\))?", l['text']):
            core = re.sub(r'\(.*', '', tk)
            if core.lower() in BRANDS:
                continue
            bad = bool(re.search(r'[a-z][A-Z]|[A-Z]{2,}[a-z]', core)) or ('(' in tk and len(core) <= 3) or \
                (core.isupper() and len(core) >= 3 and core not in COMMON_ACR)
            if bad and tk not in out:
                out.append(tk)
    return out


def bench_metrics(m, ev=None):
    """和爆款对比用的前 3 秒几项数。"""
    per = m['per_frame']
    fps = 30
    first_act = next((p for p in per[1:] if p['chg'] >= 0.02 or abs(p['dx']) + abs(p['dy']) > 3), None)
    f0 = m['frames'][0]
    g = hook_group(f0)
    first_txt_frame = next((f for f in m['frames'] if hook_group(f)), None)
    hook = group_text(hook_group(first_txt_frame)) if first_txt_frame else ''
    bins3 = [b for b in m['bins'] if b['t0'] < 3]
    asr = m.get('asr') or {}
    return {
        'first_action_frame': first_act['i'] if first_act else None,
        'first_action_t': first_act['t'] if first_act else None,
        'first_text_t': first_txt_frame['t'] if first_txt_frame else None,
        'first_caption_words': words(hook) if hook else 0,
        'first_caption': hook[:60],
        'first_cut_t': m['cuts'][0] if m['cuts'] else None,
        'changes_in_3s': sum(1 for b in bins3 if tag_of(b) in ('big', 'cut')),
        'frozen_s_in_3s': 0.5 * sum(1 for b in bins3 if tag_of(b) == 'still'),
        'first_sound_t': m['audio'].get('first_sound_t'),
        'first_word_t': asr.get('first_word_t'),
        'face_at_0': max([fc['area'] for fc in f0['faces']], default=0) >= 0.01,
    }
