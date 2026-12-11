"""hook-check 报告图（中文一张、英文一张）。

从上到下：结论和五个实测数字卡 → 实测检查（平台遮挡、手机字号、片尾、声音、和对照片比）
→ 同一把尺的时间轴（每秒一帧、画面变化、响度、屏幕大字、人声、每半秒风险）
→ 可能划走的点（只列中、高风险，按「时间、量到的、为什么会划走、怎么剪」四列排）
→ 三种重剪法 → 别动这些、受众和号 → 脚注。
"""
import difflib, json, re, textwrap
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import fonts as _fonts

INK, SUB, MUTE, LINE, PAPER, CARD = (22, 22, 26), (70, 72, 80), (130, 132, 140), (222, 219, 210), (247, 245, 239), (255, 255, 255)
COL = {'high': (214, 69, 65), 'medium': (226, 152, 46), 'low': (52, 160, 108)}
TCOL = {'high': (176, 42, 38), 'medium': (166, 98, 8), 'low': (28, 122, 78)}  # text on white, WCAG 4.5:1 or more
TAGC = {'cut': (214, 69, 65), 'big': (52, 160, 108), 'small': (226, 182, 70), 'still': (190, 190, 196)}
LVL = {'zh': {'high': '高', 'medium': '中', 'low': '低'}, 'en': {'high': 'High', 'medium': 'Med', 'low': 'Low'}}
VERD = {'zh': {'recut': '重剪开头', 'fix': '先改再发', 'post': '可以发'}, 'en': {'recut': 'Re-cut', 'fix': 'Fix first', 'post': 'Ready'}}
VCOL = {'recut': 'high', 'fix': 'medium', 'post': 'low'}
PLAT = {'tiktok': 'TikTok', 'reels': 'Reels', 'shorts': 'Shorts', 'douyin': '抖音'}
T = {
    'title': {'zh': 'hook-check  开头 6 秒实测', 'en': 'hook-check  Opening audit, 0 to 6 s'},
    'summary': {'zh': '一句话', 'en': 'In one line'},
    'checks': {'zh': '实测检查', 'en': 'Measured checks'},
    'checks_note': {'zh': '先看量得出来的：字会不会被平台界面盖住，手机上读不读得清', 'en': 'What can be measured comes first: UI overlap and phone legibility'},
    'lanes': {'zh': '时间轴', 'en': 'Timeline'},
    'lanes_note': {'zh': '每一轨同一把尺，0 到 6 秒', 'en': 'All lanes share one 0 to 6 s scale'},
    'l_frames': {'zh': '帧', 'en': 'Frames'},
    'l_motion': {'zh': '画面变化', 'en': 'Motion'}, 'l_loud': {'zh': '响度', 'en': 'Loudness'}, 'l_text': {'zh': '屏幕大字', 'en': 'Main text'},
    'l_speech': {'zh': '人声', 'en': 'Speech'}, 'l_risk': {'zh': '风险', 'en': 'Risk'},
    'drops': {'zh': '可能划走的点', 'en': 'Where viewers may swipe'},
    'drops_note': {'zh': '只列中、高风险的那几秒', 'en': 'Medium and high risk seconds only'},
    'c_time': {'zh': '时间', 'en': 'When'}, 'c_meas': {'zh': '量到的', 'en': 'Measured'}, 'c_why': {'zh': '为什么会划走', 'en': 'Why it costs viewers'},
    'c_edit': {'zh': '怎么剪', 'en': 'Edit'},
    'no_risk': {'zh': '0 到 6 秒没有中、高风险。', 'en': 'No medium or high risk between 0 and 6 s.'},
    'calm': {'zh': '低风险：', 'en': 'Low risk: '}, 'calm_tail': {'zh': '（逐秒细节在 report.md）', 'en': ' (per-second notes in report.md)'},
    'open': {'zh': '三种重剪法', 'en': 'Three re-cut recipes'},
    'open_note': {'zh': '尽量用片子里已有的镜头', 'en': 'Built from footage already in the video where possible'},
    'first': {'zh': '开场镜头', 'en': 'Opening frame'}, 'onscr': {'zh': '字卡', 'en': 'Caption card'}, 'say': {'zh': '旁白', 'en': 'Voice line'},
    'why': {'zh': '依据', 'en': 'Why it holds'},
    'keep': {'zh': '别动这些', 'en': 'Leave as is'},
    'cover': {'zh': '平台遮挡', 'en': 'Platform overlay'},
    'legib': {'zh': '手机上看得清吗（390 宽）', 'en': 'Readable on a phone (390 pt wide)'},
    'bench': {'zh': '和对照片比前 3 秒', 'en': 'First 3 s vs. your reference videos'},
    'audio': {'zh': '声音硬门槛', 'en': 'Audio gate'},
    'draft': {'zh': '自动草稿：文字还没对照画面改过', 'en': 'Auto draft: text not yet reviewed against the frames'},
}


class Fonts:
    def __init__(self, lang):
        self.lang = lang
        self.c = {}

    def __call__(self, w, sz):
        k = (w, sz)
        if k not in self.c:
            f = _fonts.truetype(self.lang, w, sz)
            if self.lang != 'zh':
                f._cjk = _fonts.truetype('zh', w, sz)   # 英文图里引用中文原字时换成同粗细的中文字体
            self.c[k] = f
        return self.c[k]

    def cjk(self, sz):
        k = ('cjk', sz)
        if k not in self.c:
            self.c[k] = _fonts.truetype('zh', 'm', sz)
        return self.c[k]


def has_cjk(s):
    return bool(re.search(r'[㐀-鿿　-〿＀-￯]', s))


def tokens(s):
    return re.findall(r'[A-Za-z0-9\'’.,:;!?%()\-–/+#@&"“”]+\s*|[㐀-鿿　-〿＀-￯]|\s+|.', s)


NO_START = set('，。、；：？！）」』》〉】,.;:?!)]}%')


def wrap(d, s, font, width):
    lines, cur = [], ''
    for tk in tokens(s):
        if tk == '\n':
            lines.append(cur); cur = ''; continue
        trial = cur + tk
        if d.textlength(trial, font=font) <= width or not cur or (tk[:1] in NO_START and d.textlength(trial, font=font) <= width + font.size):
            cur = trial
        else:
            lines.append(cur.rstrip()); cur = tk.lstrip()
    if cur.strip():
        lines.append(cur.rstrip())
    return lines


def fit_font(font, s):
    return font._cjk if has_cjk(s) and hasattr(font, '_cjk') else font


def text_block(d, xy, s, font, width, fill, lh=1.38, max_lines=None):
    font = fit_font(font, s)
    x, y = xy
    ls = wrap(d, s, font, width)
    if max_lines and len(ls) > max_lines:
        ls = ls[:max_lines]
        while ls[-1] and d.textlength(ls[-1] + '…', font=font) > width:
            ls[-1] = ls[-1][:-1]
        ls[-1] += '…'
    step = int(font.size * lh)
    for l in ls:
        d.text((x, y), l, font=font, fill=fill)
        y += step
    return y


def measure_block(d, s, font, width, lh=1.38, max_lines=None):
    font = fit_font(font, s)
    n = len(wrap(d, s, font, width))
    if max_lines:
        n = min(n, max_lines)
    return n * int(font.size * lh)


def pill(d, xy, label, color, font, pad=(12, 5), fg=(255, 255, 255)):
    x, y = xy
    w = d.textlength(label, font=font)
    h = font.size + 2 * pad[1] + 4
    d.rounded_rectangle([x, y, x + w + 2 * pad[0], y + h], radius=h // 2, fill=color)
    d.text((x + pad[0], y + pad[1]), label, font=font, fill=fg)
    return x + w + 2 * pad[0], y + h


def frame_thumb(png, w, h):
    im = Image.open(png).convert('RGB')
    s = w / im.width
    ih = int(im.height * s)
    im = im.resize((w, ih), Image.LANCZOS)
    cell = Image.new('RGB', (w, h), (0, 0, 0))
    cell.paste(im, (0, (h - ih) // 2))
    return cell


def get(o, k, lang, default=''):
    v = o.get(f'{k}_{lang}')
    if v is None and lang == 'en':
        v = o.get(f'{k}_zh')
    return v if v is not None else default



ACC = (61, 111, 216)
LEVEL_TXT = {'zh': {'wide': '宽', 'medium': '中', 'narrow': '窄', 'good': '对得上', 'partial': '一半', 'poor': '对不上', 'unknown': '没判'},
             'en': {'wide': 'Wide', 'medium': 'Medium', 'narrow': 'Narrow', 'good': 'Good fit', 'partial': 'Partial', 'poor': 'Poor fit', 'unknown': 'Not judged'}}
LEVEL_COL = {'wide': COL['low'], 'medium': COL['medium'], 'narrow': COL['high'], 'good': COL['low'], 'partial': COL['medium'], 'poor': COL['high'], 'unknown': MUTE}


def card(d, box, fill=CARD, outline=LINE, r=16):
    d.rounded_rectangle(box, radius=r, fill=fill, outline=outline, width=2)


def section(d, fn, lang, y, M, IW, title, note=None):
    d.text((M, y), title, font=fn('b', 32), fill=INK)
    if note:
        d.text((M + IW - d.textlength(note, font=fn('r', 17)), y + 14), note, font=fn('r', 17), fill=MUTE)
    return y + 58


def stat_tiles(d, fn, lang, m, r, M, y, IW):
    bins6 = [b for b in r['bins'] if b['t0'] < r.get('window', 6)]
    run_, best = 0, 0
    for b in bins6:
        run_ = run_ + 0.5 if b['tag'] in ('still', 'small') else 0
        best = max(best, run_)
    fnew = r.get('first_new_t')
    cov = len({c['text'] for c in r['cover'] if c['tier'] != 'envelope' and (c['main'] or c['kind'] == 'face')})
    f0 = m['frames'][0]
    cut = m['cuts'][0] if m['cuts'] else None
    zh = lang == 'zh'
    tiles = [
        (f'{fnew:.1f}s' if fnew is not None else ('没有' if zh else 'none'), '第一次有新东西' if zh else 'First new thing',
         COL['low'] if fnew is not None and fnew <= 1.0 else COL['medium'] if fnew is not None and fnew <= 3 else COL['high']),
        (f'{best:.1f}s', '最长看着没动' if zh else 'Longest static stretch', COL['low'] if best < 1.5 else COL['medium'] if best < 3 else COL['high']),
        (f'{cut:.1f}s' if cut is not None else ('没有' if zh else 'none'), '第一次剪切' if zh else 'First cut',
         COL['low'] if cut is not None and cut <= 2 else COL['medium'] if cut is not None and cut <= 4 else COL['high']),
        (f'{cov}', '被平台盖住的要紧字' if zh else 'Key items under platform UI', COL['low'] if cov == 0 else COL['high']),
        (f'{f0["n_small"]}', '首帧读不出的小字行数' if zh else 'Unreadable lines in frame 1', COL['low'] if f0['n_small'] < 8 else COL['medium'] if f0['n_small'] < 20 else COL['high']),
    ]
    n = len(tiles)
    gap = 16
    tw = (IW - gap * (n - 1)) / n
    for i, (val, lab, c) in enumerate(tiles):
        x = M + i * (tw + gap)
        card(d, [x, y, x + tw, y + 112], r=14)
        d.rounded_rectangle([x, y, x + 8, y + 112], radius=4, fill=c)
        d.text((x + 26, y + 14), val, font=fn('h', 44), fill=c)
        text_block(d, (x + 26, y + 70), lab, fn('m', 18), tw - 40, SUB, max_lines=2, lh=1.2)
    return y + 112 + 26


def ff(fn, lang, w, sz, s):
    """英文图里要引用中文原字时，换成同大小的中文字体。"""
    return fn.cjk(sz) if lang != 'zh' and has_cjk(s) else fn(w, sz)


def render(run_dir, lang, judgment, draft):
    run_dir = Path(run_dir)
    m = json.load(open(run_dir / 'measure.json'))
    r = json.load(open(run_dir / 'rules.json'))
    bench = json.load(open(run_dir / 'bench_cmp.json')) if (run_dir / 'bench_cmp.json').exists() else None
    fn = Fonts(lang)
    W, M = 1440, 56
    IW = W - 2 * M
    window = int(r.get('window', 6))
    zh = lang == 'zh'
    canvas = Image.new('RGB', (W, 12000), PAPER)
    d = ImageDraw.Draw(canvas)

    # ---------- 头：文件、平台、实测结论 ----------
    d.rectangle([0, 0, W, 214], fill=(17, 18, 20))
    d.text((M, 30), T['title'][lang], font=fn('b', 20), fill=(140, 170, 235))
    name = m['name']
    nf = fn('h', 46) if not has_cjk(name) or zh else fn.cjk(46)
    while d.textlength(name, font=nf) > IW - 360:
        name = name[:-2]
    d.text((M, 62), name if name == m['name'] else name + '…', font=nf, fill=(255, 255, 255))
    plats = ' / '.join(PLAT[p] for p in r.get('platforms', []))
    info = m['info']
    acc = r.get('account')
    sub = f"{plats}  ·  {info['duration']:.1f}s  ·  {info['w']}x{info['h']}" + (f"  ·  {acc['handle']}" if acc else '')
    d.text((M, 136), sub, font=fn('r', 22), fill=(176, 179, 188))
    ver = judgment['verdict']['level']
    vl = VERD[lang][ver]
    vf = fn('h', 40)
    vw = d.textlength(vl, font=vf) + 64
    vc = COL[VCOL[ver]]
    d.rounded_rectangle([W - M - vw, 40, W - M, 40 + 84], radius=18, fill=vc)
    d.text((W - M - vw + 32, 54), vl, font=vf, fill=(255, 255, 255))
    sc = (f"规则分 {r['score']}/100，未校准" if zh else f"rule score {r['score']}/100, uncalibrated")
    d.text((W - M - d.textlength(sc, font=fn('r', 17)), 144), sc, font=fn('r', 17), fill=(150, 152, 160))
    y = 240
    y = stat_tiles(d, fn, lang, m, r, M, y, IW)
    if draft:
        d.rounded_rectangle([M, y, M + IW, y + 46], radius=10, fill=(255, 236, 200))
        d.text((M + 18, y + 10), T['draft'][lang], font=fn('m', 20), fill=(150, 90, 10))
        y += 64
    d.text((M, y), T['summary'][lang], font=fn('m', 18), fill=MUTE)
    y += 32
    line = get(judgment['verdict'], 'line', lang)
    y = text_block(d, (M, y), line, ff(fn, lang, 'b', 32, line), IW, INK, lh=1.32) + 30

    # ---------- 实测检查放最前：平台遮挡、手机字号、片尾、声音、对照片 ----------
    y = section(d, fn, lang, y, M, IW, T['checks'][lang], T['checks_note'][lang])
    y = draw_checks(canvas, d, fn, lang, m, r, bench, M, y, IW)
    y += 10

    # ---------- 时间轴：帧、画面变化、响度、屏幕大字、人声、风险，同一把尺 ----------
    lane_l = M + 170
    lane_r = M + IW - 28

    def lane_x(t):
        return lane_l + (lane_r - lane_l) * t / window
    slot = (lane_r - lane_l) / window
    tw = int(slot * 0.62)
    th = int(tw * 16 / 9)
    card_h = 70 + (th + 30) + 76 + 68 + 52 + 44 + 56 + 40
    y = section(d, fn, lang, y, M, IW, T['lanes'][lang], T['lanes_note'][lang])
    card(d, [M, y, M + IW, y + card_h])
    yy = y + 24
    lanes_y0 = yy
    # 帧：每秒一张，放在那一秒的格子中间
    d.text((M + 24, yy + th / 2 - 12), T['l_frames'][lang], font=fn('m', 19), fill=SUB)
    frames = {round(f['t'], 2): f for f in m['frames']}
    for i in range(window):
        f = frames.get(float(i))
        if not f:
            continue
        x = int(lane_x(i) + (slot - tw) / 2)
        im = frame_thumb(f['png'], tw, th)
        mask = Image.new('L', (tw, th), 0)
        ImageDraw.Draw(mask).rounded_rectangle([0, 0, tw - 1, th - 1], radius=8, fill=255)
        canvas.paste(im, (x, yy), mask)
        d.text((x + 8, yy + th - 26), f'{i}s', font=fn('b', 16), fill=(255, 255, 255), stroke_width=2, stroke_fill=(0, 0, 0))
    for c in m['cuts']:
        if c <= window:
            d.polygon([(lane_x(c) - 8, yy + th + 6), (lane_x(c) + 8, yy + th + 6), (lane_x(c), yy + th - 6)], fill=INK)
    yy += th + 30
    import math
    d.text((M + 24, yy + 10), T['l_motion'][lang], font=fn('m', 19), fill=SUB)
    for b in r['bins']:
        if b['t0'] >= window:
            break
        v = max(b['span_chg'], 0.0005)
        hgt = max(4, min(46, 46 * (math.log10(v) + 3.3) / 3.3))
        d.rounded_rectangle([lane_x(b['t0']) + 3, yy + 48 - hgt, lane_x(b['t1']) - 3, yy + 48], radius=3, fill=TAGC[b['tag']])
        if b['span_chg'] >= 0.0015:
            pct = f"{b['span_chg'] * 100:.1f}%" if b['span_chg'] < 0.1 else f"{b['span_chg'] * 100:.0f}%"
            d.text((lane_x(b['t0']) + 6, yy + 51), pct, font=fn('r', 14), fill=MUTE)
    yy += 76
    d.text((M + 24, yy + 10), T['l_loud'][lang], font=fn('m', 19), fill=SUB)
    mom = [x for x in m['audio'].get('momentary', []) if x['t'] <= window]
    if mom:
        top, bot = 0, -60
        ly = lambda v: yy + 4 + 46 * (top - max(bot, min(top, v))) / (top - bot)
        for xx in range(int(lane_l), int(lane_r), 10):
            d.line([(xx, ly(-14)), (xx + 5, ly(-14))], fill=(190, 190, 196), width=1)
        d.text((lane_r - 64, ly(-14) - 19), '-14 LUFS', font=fn('r', 13), fill=MUTE)
        for g0, g1 in m['audio'].get('gaps', []):
            if g0 < window:
                d.rectangle([lane_x(g0), yy + 4, lane_x(min(window, g1)), yy + 50], fill=(250, 222, 218))
        pts = [(lane_x(max(0, x['t'] - 0.2)), ly(x['M'])) for x in mom]
        if len(pts) > 1:
            d.line(pts, fill=ACC, width=3, joint='curve')
        for c in m['audio'].get('clicks', []):
            if c < window:
                d.line([(lane_x(c), yy + 44), (lane_x(c), yy + 54)], fill=INK, width=2)
    else:
        d.text((lane_l, yy + 12), '没有音轨' if zh else 'no audio track', font=fn('m', 18), fill=TCOL['high'])
    yy += 68
    d.text((M + 24, yy + 8), T['l_text'][lang], font=fn('m', 19), fill=SUB)
    for s in r['spans']:
        if not s['text'] or s['t0'] >= window:
            continue
        a, b = lane_x(s['t0']), lane_x(min(window, s['t1']))
        d.rounded_rectangle([a + 2, yy + 4, b - 2, yy + 38], radius=8, fill=(233, 238, 248), outline=(196, 206, 228))
        fnt = fn.cjk(16) if has_cjk(s['text']) else fn('r', 16)
        txt = s['text']
        while txt and d.textlength(txt + '…', font=fnt) > b - a - 18:
            txt = txt[:-1]
        txt = txt if txt == s['text'] else txt + '…'
        d.text((a + 10, yy + 11), txt, font=fnt, fill=INK)
    yy += 52
    d.text((M + 24, yy + 6), T['l_speech'][lang], font=fn('m', 19), fill=SUB)
    asr = m.get('asr')
    if asr and asr.get('words'):
        for w in asr['words']:
            if w['t0'] >= window:
                break
            a, b = lane_x(w['t0']), lane_x(min(window, w['t1']))
            d.rounded_rectangle([a, yy + 8, max(a + 3, b), yy + 32], radius=3, fill=(206, 230, 216))
        for sgm in asr['segments']:
            if sgm['t0'] < window:
                fnt = fn.cjk(16) if has_cjk(sgm['text']) else fn('r', 16)
                txt = sgm['text']
                maxw = lane_x(min(window, max(sgm['t1'], sgm['t0'] + 1.5))) - lane_x(sgm['t0'])
                while txt and d.textlength(txt, font=fnt) > maxw:
                    txt = txt[:-2]
                d.text((lane_x(sgm['t0']) + 4, yy + 10), txt, font=fnt, fill=INK)
    else:
        if asr and asr.get('words') == []:
            msg = '转写过：前 8 秒没有可信的人声（音乐、音效）' if zh else 'Transcribed: no reliable speech in the first 8 s (music, effects)'
        else:
            msg = '没转写（--asr off），人声这一轨空着' if zh else 'Not transcribed (--asr off); speech lane left empty'
        ck = [c for c in m['audio'].get('clicks', []) if c < window]
        if ck:
            msg += (f'，短促高频声 {len(ck)} 下（响度轨上的小竖线，像按键）' if zh else f'; {len(ck)} short high clicks (ticks on the loudness lane, keyboard-like)')
        d.text((lane_l, yy + 9), msg, font=fn('r', 17), fill=MUTE)
    yy += 44
    # 风险：每半秒一格，和上面同一把尺
    d.text((M + 24, yy + 6), T['l_risk'][lang], font=fn('m', 19), fill=SUB)
    for i, lv in enumerate(r['bin_levels']):
        if i * 0.5 >= window:
            break
        c = COL[['low', 'medium', 'high'][lv]]
        d.rounded_rectangle([lane_x(i * 0.5) + 2, yy + 8, lane_x((i + 1) * 0.5) - 2, yy + 30], radius=5, fill=c)
    yy += 56
    for t in range(window + 1):
        d.line([(lane_x(t), lanes_y0), (lane_x(t), yy - 10)], fill=(232, 229, 222), width=1)
        d.text((lane_x(t) - 8, yy - 6), f'{t}s', font=fn('r', 14), fill=MUTE)
    y = y + card_h + 34

    # ---------- 可能划走的点：只列中、高风险，按表格排 ----------
    risky = [s for s in judgment['seconds'] if s['level'] != 'low']
    calm = [s for s in judgment['seconds'] if s['level'] == 'low']
    y = section(d, fn, lang, y, M, IW, T['drops'][lang], T['drops_note'][lang])
    cw = [140, 430, 420, IW - 140 - 430 - 420]
    cx = [M]
    for w_ in cw[:-1]:
        cx.append(cx[-1] + w_)
    d.rounded_rectangle([M, y, M + IW, y + 46], radius=10, fill=(30, 32, 38))
    for k, lab in enumerate((T['c_time'][lang], T['c_meas'][lang], T['c_why'][lang], T['c_edit'][lang])):
        d.text((cx[k] + 18, y + 11), lab, font=fn('b', 19), fill=(232, 234, 240))
    y += 54
    if not risky:
        y = text_block(d, (M + 18, y + 6), T['no_risk'][lang], fn('m', 22), IW - 36, (36, 120, 82)) + 16
    for s in risky:
        lv = s['level']
        meas = get(s, 'screen', lang)
        heard = get(s, 'heard', lang)
        meas_full = meas + ((('  声音：' if zh else '  Audio: ') + heard) if heard else '')
        why = get(s, 'reason', lang)
        fx = get(s, 'fix', lang)
        pad = 18
        hs = [
            measure_block(d, meas_full, ff(fn, lang, 'r', 21, meas_full), cw[1] - 2 * pad, lh=1.38),
            measure_block(d, why, ff(fn, lang, 'b', 22, why), cw[2] - 2 * pad, lh=1.36),
            measure_block(d, fx, ff(fn, lang, 'm', 21, fx), cw[3] - 2 * pad, lh=1.38),
        ]
        h = max(max(hs) + 2 * pad, 96)
        card(d, [M, y, M + IW, y + h], r=12)
        d.rounded_rectangle([M, y, M + 7, y + h], radius=3, fill=COL[lv])
        pill(d, (cx[0] + pad, y + pad - 2), f"{s['t']}-{s['t'] + 1}s", COL[lv], fn('b', 20))
        d.text((cx[0] + pad + 2, y + pad + 40), LVL[lang][lv] + ('风险' if zh else ' risk'), font=fn('m', 17), fill=TCOL[lv])
        for k in (1, 2, 3):
            d.line([(cx[k], y + 12), (cx[k], y + h - 12)], fill=LINE, width=1)
        text_block(d, (cx[1] + pad, y + pad), meas_full, ff(fn, lang, 'r', 21, meas_full), cw[1] - 2 * pad, SUB, lh=1.38)
        text_block(d, (cx[2] + pad, y + pad), why, ff(fn, lang, 'b', 22, why), cw[2] - 2 * pad, TCOL[lv], lh=1.36)
        text_block(d, (cx[3] + pad, y + pad), fx, ff(fn, lang, 'm', 21, fx), cw[3] - 2 * pad, INK, lh=1.38)
        y += h + 10
    if calm:
        lab = T['calm'][lang] + ('、' if zh else ', ').join(f"{s['t']}-{s['t'] + 1}s" for s in calm) + T['calm_tail'][lang]
        y = text_block(d, (M + 4, y + 8), lab, fn('r', 19), IW, MUTE, lh=1.4) + 6
    y += 26

    # ---------- 三种重剪法 ----------
    y = section(d, fn, lang, y, M, IW, T['open'][lang], T['open_note'][lang])
    cg = 20
    cwid = (IW - 2 * cg) // 3
    pad = 24
    hs = []
    order = (('first_shot', T['first'][lang]), ('on_screen', T['onscr'][lang]), ('say', T['say'][lang]), ('why', T['why'][lang]))
    for o in judgment['openings']:
        h = pad + 52
        for key, _ in order:
            v = get(o, key, lang)
            if not v:
                continue
            if key == 'on_screen':
                h += 30 + measure_block(d, v, ff(fn, lang, 'b', 27, v), cwid - 2 * pad - 32, lh=1.3) + 34
            else:
                h += 30 + measure_block(d, v, ff(fn, lang, 'r', 22, v), cwid - 2 * pad, lh=1.42) + 14
        hs.append(h + pad)
    ch = max(hs) if hs else 0
    tcol = [ACC, (130, 82, 200), (200, 110, 40)]
    for i, o in enumerate(judgment['openings']):
        x = M + i * (cwid + cg)
        card(d, [x, y, x + cwid, y + ch])
        pill(d, (x + pad, y + pad - 4), f"{chr(65 + i)}  {get(o, 'type', lang)}", tcol[i % 3], fn('b', 22))
        yy = y + pad + 52
        for key, labt in order:
            v = get(o, key, lang)
            if not v:
                continue
            d.text((x + pad, yy), labt, font=fn('m', 17), fill=MUTE)
            yy += 30
            if key == 'on_screen':
                bh = measure_block(d, v, ff(fn, lang, 'b', 27, v), cwid - 2 * pad - 32, lh=1.3) + 22
                d.rounded_rectangle([x + pad, yy, x + cwid - pad, yy + bh], radius=10, fill=(24, 24, 28))
                text_block(d, (x + pad + 16, yy + 10), v, ff(fn, lang, 'b', 27, v), cwid - 2 * pad - 32, (255, 255, 255), lh=1.3)
                yy += bh + 12
            else:
                yy = text_block(d, (x + pad, yy), v, ff(fn, lang, 'r', 22, v), cwid - 2 * pad, SUB if key == 'why' else INK, lh=1.42) + 14
    y += ch + 34

    # ---------- 别动这些 + 受众和号 ----------
    keep = judgment.get('keep') or []
    aud = judgment.get('audience') or {}
    fit = judgment.get('fit') or {}
    half = (IW - 20) // 2
    kh = 70 + sum(measure_block(d, '✓  ' + (k.get(lang) or k.get('zh', '')), fn('r', 21), half - 48, lh=1.4) + 8 for k in keep[:4])
    ah = 70
    for o in (aud, fit):
        if o:
            ah += 40 + measure_block(d, o.get(lang) or o.get('zh', ''), fn('r', 20), half - 48, lh=1.42) + 12
    jar = r.get('jargon', [])
    if jar:
        ah += 34
    bh_ = max(kh, ah) + 10
    card(d, [M, y, M + half, y + bh_])
    d.text((M + 24, y + 20), T['keep'][lang], font=fn('b', 26), fill=INK)
    yy = y + 70
    for k in keep[:4]:
        yy = text_block(d, (M + 24, yy), '✓  ' + (k.get(lang) or k.get('zh', '')), fn('r', 21), half - 48, (36, 120, 82), lh=1.4) + 8
    x2 = M + half + 20
    card(d, [x2, y, x2 + half, y + bh_])
    d.text((x2 + 24, y + 20), '受众和号' if zh else 'Audience and account', font=fn('b', 26), fill=INK)
    yy = y + 70
    for o, labt in ((aud, '这个开头招谁' if zh else 'Who the opening is for'), (fit, '和要发的号对不对得上' if zh else 'Fit with the account')):
        if not o:
            continue
        lvk = o.get('level', 'unknown')
        d.text((x2 + 24, yy), labt, font=fn('m', 18), fill=MUTE)
        pill(d, (x2 + 24 + d.textlength(labt, font=fn('m', 18)) + 12, yy - 3), LEVEL_TXT[lang].get(lvk, lvk), LEVEL_COL.get(lvk, MUTE), fn('b', 16), pad=(10, 3))
        yy += 40
        yy = text_block(d, (x2 + 24, yy), o.get(lang) or o.get('zh', ''), fn('r', 20), half - 48, INK, lh=1.42) + 12
    if jar:
        d.text((x2 + 24, yy), ('前 3 秒的专业词：' if zh else 'Specialist terms in the first 3 s: ') + ', '.join(jar[:6]), font=fn('r', 18), fill=MUTE)
    y += bh_ + 34

    # ---------- 脚注 ----------
    y += 10
    d.line([(M, y), (M + IW, y)], fill=LINE, width=2)
    y += 18
    foot = ('全部在本机测量：Apple Vision 认字和人脸，ffmpeg EBU R128 响度，OpenCV 画面变化，whisper 转写（--asr auto 才跑）。视频不出这台电脑。'
            '风险等级是照画面和声音判的，不预测播放量和留存百分比。规则分没校准，只用来排先后，发出去以后用 calib 记真实留存来校准。'
            '界面遮挡区：抖音实测，TikTok 顶栏和右列实测、底部估的，Reels、Shorts 是估的。绿虚线是平台官方公布的广告安全区。'
            if zh else
            'Measured on this machine: Apple Vision text and faces, ffmpeg EBU R128 loudness, OpenCV motion, whisper speech (only with --asr auto). '
            'The video never leaves the machine. Risk levels read what is on screen and in the audio; they do not predict views or retention percentages. '
            'The rule score is uncalibrated and only ranks problems; log real retention with calib after posting to calibrate it. '
            'UI overlay zones: Douyin measured; TikTok top bar and right rail measured, bottom estimated; Reels and Shorts estimated. Dashed green is the official ads safe zone of each platform.')
    y = text_block(d, (M, y), foot, fn('r', 17), IW, MUTE, lh=1.5) + M
    out = canvas.crop((0, 0, W, y))
    p = run_dir / f'report_{lang}.png'
    out.save(p, optimize=True)
    return p


def phone_overlay(m, r, plat, frame, w):
    masks = json.load(open(Path(__file__).resolve().parent.parent / 'masks.json'))['platforms'][plat]
    h = int(w * 16 / 9)
    im = frame_thumb(frame['png'], w, h).convert('RGBA')
    k = w / 1080
    L = Image.new('RGBA', im.size, (0, 0, 0, 0))
    dd = ImageDraw.Draw(L)
    for z in masks['zones']:
        x0, y0, x1, y1 = [v * k for v in z['rect']]
        dd.rectangle([x0, y0, x1, y1], fill=(20, 20, 24, 150) if z['kind'] == 'measured' else (20, 20, 24, 110))
    hits = [c for c in r['cover'] if c['platform'] == plat and c['tier'] != 'envelope' and c['t0'] <= frame['t'] < c['t1'] + 1e-6]
    for c in hits:
        x0, y0, x1, y1 = [v * k for v in c['sbox']]
        dd.rectangle([x0 - 2, y0 - 2, x1 + 2, y1 + 2], outline=(255, 70, 60, 255), width=3)
    env = masks.get('envelope')
    if env:
        x0, y0, x1, y1 = [v * k for v in env['safe_box']]
        for i in range(int(x0), int(x1), 8):
            dd.line([(i, y0), (min(i + 4, x1), y0)], fill=(120, 220, 160, 230), width=1)
            dd.line([(i, y1), (min(i + 4, x1), y1)], fill=(120, 220, 160, 230), width=1)
        for j in range(int(y0), int(y1), 8):
            dd.line([(x0, j), (x0, min(j + 4, y1))], fill=(120, 220, 160, 230), width=1)
            dd.line([(x1, j), (x1, min(j + 4, y1))], fill=(120, 220, 160, 230), width=1)
        for cut in env.get('cuts', []):
            cx0, cy0, cx1, cy1 = [v * k for v in cut]
            for i in range(int(cx0), int(cx1), 8):
                dd.line([(i, cy0), (min(i + 4, cx1), cy0)], fill=(120, 220, 160, 230), width=1)
            for j in range(int(cy0), int(cy1), 8):
                dd.line([(cx0, j), (cx0, min(j + 4, cy1))], fill=(120, 220, 160, 230), width=1)
    im.alpha_composite(L)
    return im.convert('RGB'), hits




def draw_checks(canvas, d, fn, lang, m, r, bench, M, y, IW):
    window = int(r.get('window', 6))
    zh = lang == 'zh'
    # ---- 平台遮挡 ----
    plats = r.get('platforms', ['tiktok', 'reels', 'shorts'])
    cand = [f for f in m['frames'] if f['t'] < window]

    def nhit(f):
        return sum(1 for c in r['cover'] if c['tier'] != 'envelope' and (c['main'] or c['kind'] == 'face') and c['t0'] <= f['t'] < c['t1'] + 1e-6)
    worst = max(cand, key=lambda f: (nhit(f), -f['t'])) if cand else m['frames'][0]
    pw = 214
    ph = int(pw * 16 / 9)
    items = {}
    for c in r['cover']:
        if c['tier'] == 'envelope' or c['t0'] >= window:
            continue
        items.setdefault((c['text'], c['kind']), []).append(c)
    mains = [(k, cs) for k, cs in items.items() if any(c['main'] for c in cs) or k[1] == 'face']
    secs = [(k, cs) for k, cs in items.items() if not (any(c['main'] for c in cs) or k[1] == 'face')]
    listx = M + 24 + len(plats) * (pw + 16) + 14
    lw = M + IW - 24 - listx
    # 先量右边清单多高
    lines = []
    if not mains:
        lines.append(('要紧的字和脸：0 处被盖住。' if zh else 'Key text and faces: none covered.', fn('m', 21), (36, 120, 82)))
    for (txt, kind), cs in mains[:6]:
        meas = any(c['tier'] == 'measured' for c in cs)
        colr = TCOL['high'] if meas or kind == 'face' else TCOL['medium']
        what = ('人脸' if zh else 'face') if kind == 'face' else (f'「{txt[:26]}」' if zh else f'"{txt[:26]}"')
        ps = ('、' if zh else ', ').join(PLAT[c['platform']] for c in cs)
        zone = cs[0]['zone_zh'] if zh else cs[0]['zone_en']
        t0 = min(c['t0'] for c in cs)
        tag = '' if meas else ('（估）' if zh else ' (est.)')
        line = f"{t0:.1f}s {what}：{ps}，{zone}{tag}" if zh else f"{t0:.1f}s {what}: {ps}, {zone}{tag}"
        lines.append((line, fn('m', 19) if not (not zh and has_cjk(line)) else fn.cjk(19), colr))
    if secs:
        ex = ('、' if zh else ', ').join((f'「{k[0][:14]}」' if zh else f'"{k[0][:14]}"') for k, _ in secs[:3])
        msg = (f'次要的字 {len(secs)} 处会被盖住（不是最大的字，也不是正在变的地方），比如 {ex}' if zh
               else f'{len(secs)} secondary text items would be covered (not the main text, not where the action is), e.g. {ex}')
        lines.append((msg, fn('r', 18) if zh or not has_cjk(msg) else fn.cjk(18), MUTE))
    env_out = {c['text'] for c in r['cover'] if c['tier'] == 'envelope' and c['main']}
    if env_out:
        lines.append(((f'另有 {len(env_out)} 处大字在官方安全区（广告版）外，自然帖不一定被盖（提醒）' if zh
                       else f'{len(env_out)} more main-text items sit outside the official (ads) safe zone; organic posts may still be fine'), fn('r', 18), MUTE))
    lh_total = sum(measure_block(d, t, f_, lw, lh=1.4, max_lines=3) + 8 for t, f_, _ in lines)
    head = 92
    h = head + max(ph + 40, lh_total) + 24
    card(d, [M, y, M + IW, y + h])
    d.text((M + 24, y + 20), T['cover'][lang], font=fn('b', 26), fill=INK)
    sub = (f"{worst['t']:.1f} 秒这一帧。深色是平台界面，红框是被盖住的要紧字或脸，绿虚线是该平台官方公布的安全区（广告版）" if zh
           else f"Frame at {worst['t']:.1f}s. Dark = platform UI, red = covered key text or face, dashed green = the platform's official (ads) safe zone")
    d.text((M + 24, y + 58), sub, font=fn('r', 17), fill=MUTE)
    x = M + 24
    for p in plats:
        im, _ = phone_overlay(m, r, p, worst, pw)
        mask = Image.new('L', im.size, 0)
        ImageDraw.Draw(mask).rounded_rectangle([0, 0, im.width - 1, im.height - 1], radius=14, fill=255)
        canvas.paste(im, (x, y + head), mask)
        lab = PLAT[p] + {'douyin': ('（实测）' if zh else ' (measured)'), 'tiktok': ('（底部估）' if zh else ' (bottom est.)')}.get(p, ('（估）' if zh else ' (est.)'))
        d.text((x, y + head + ph + 8), lab, font=fn('m', 18), fill=SUB)
        x += pw + 16
    yy = y + head
    for t, f_, c in lines:
        yy = text_block(d, (listx, yy), t, f_, lw, c, lh=1.4, max_lines=3) + 8
    y += h + 22

    # ---- 手机字号和对比度 ----
    seen, rows = set(), []
    for f in m['frames']:
        if f['t'] >= window:
            break
        for l in sorted(f['lines'], key=lambda l: -l['pt']):
            if l['pt'] < 13:
                continue
            k = re.sub(r'\W+', '', l['text'].lower())[:24]
            if k in seen or any(difflib.SequenceMatcher(None, k, q).ratio() > 0.75 or (len(k) >= 4 and (k in q or q in k)) for q in seen):
                continue
            seen.add(k)
            rows.append((f['t'], l))
    rows.sort(key=lambda x: -x[1]['pt'])
    rows = rows[:7]
    f0 = m['frames'][0]
    tip = (f"首帧还有 {f0['n_small']} 行小于 13pt 的小字，手机上读不出，只当背景。字高 = 1080 宽画面放到 390pt 宽手机上的字框高：18pt 以上一眼能读，13 到 18 要凑近，13 以下看不清。对比度照 WCAG：大字 3:1 起，4.5:1 稳。"
           if zh else
           f"Frame 1 also has {f0['n_small']} lines under 13pt: unreadable on a phone, background only. Height = text box on a 1080-wide frame scaled to a 390pt-wide phone: 18pt+ reads at a glance, 13–18 needs a closer look, under 13 is unreadable. Contrast per WCAG: 3:1 minimum for large text, 4.5:1 safe.")
    h = 76 + 34 + 34 * len(rows) + measure_block(d, tip, fn('r', 17), IW - 48, lh=1.45) + 30
    card(d, [M, y, M + IW, y + h])
    d.text((M + 24, y + 20), T['legib'][lang], font=fn('b', 26), fill=INK)
    yy = y + 76
    hdr = ['秒', '屏幕上的字', '手机字高', '对比度', '判定'] if zh else ['s', 'Text', 'Height', 'Contrast', 'Verdict']
    cx = [M + 24, M + 94, M + 800, M + 950, M + 1100]
    for i, hh in enumerate(hdr):
        d.text((cx[i], yy), hh, font=fn('m', 18), fill=MUTE)
    yy += 34
    for t, l in rows:
        pt, ct = l['pt'], l['contrast']
        if pt >= 18 and (ct or 9) >= 4.5:
            v, c = ('一眼能读', TCOL['low']) if zh else ('glanceable', TCOL['low'])
        elif pt < 13 or (ct and ct < 2):
            v, c = ('看不清', TCOL['high']) if zh else ('unreadable', TCOL['high'])
        else:
            v, c = (('偏小' if pt < 18 else '对比度不够'), TCOL['medium']) if zh else (('small' if pt < 18 else 'low contrast'), TCOL['medium'])
        txt = l['text']
        fnt = fn('r', 19) if not has_cjk(txt) else fn.cjk(19)
        while d.textlength(txt, font=fnt) > 680:
            txt = txt[:-2]
        d.line([(M + 24, yy - 6), (M + IW - 24, yy - 6)], fill=(238, 235, 228), width=1)
        d.text((cx[0], yy), f'{t:.1f}', font=fn('r', 19), fill=SUB)
        d.text((cx[1], yy), txt, font=fnt, fill=INK)
        d.text((cx[2], yy), f'{pt:.0f} pt', font=fn('m', 19), fill=INK)
        d.text((cx[3], yy), f'{ct:.1f}:1' if ct else '—', font=fn('m', 19), fill=INK)
        d.text((cx[4], yy), v, font=fn('b', 19), fill=c)
        yy += 34
    text_block(d, (M + 24, yy + 8), tip, fn('r', 17), IW - 48, MUTE, lh=1.45)
    y += h + 22

    # ---- 片尾 + 声音 ----
    tl = m.get('tail') or {}
    au = m['audio']
    half = (IW - 20) // 2
    tl_lines = []
    if tl.get('end'):
        dead = tl.get('dead_tail_s')
        last = (tl['end'] - dead) if dead is not None else None
        c = TCOL['low'] if dead is not None and dead <= 3 else TCOL['medium']
        tl_lines.append(((f"全长 {tl['end']:.1f} 秒，最后一次换字或大变化在 {last:.1f} 秒，之后拖 {dead:.1f} 秒" if zh
                          else f"{tl['end']:.1f}s long; last caption or big change at {last:.1f}s, then {dead:.1f}s more") if dead is not None
                         else ('片尾 6 秒没有变化' if zh else 'No change in the last 6 s'), fn('m', 20), c))
        md = tl.get('mid') or {}
        if md:
            c2 = TCOL['low'] if md['longest_still_s'] <= 4 else TCOL['medium']
            tl_lines.append(((f"6 秒以后最长一段没大变化：{md['from']:.1f} 到 {md['to']:.1f} 秒，共 {md['longest_still_s']:.1f} 秒" if zh
                              else f"Longest stretch with no big change after 6s: {md['from']:.1f}-{md['to']:.1f}s ({md['longest_still_s']:.1f}s)"), fn('r', 19), c2))
        if tl.get('cta'):
            cc = tl['cta'][-1]
            tl_lines.append(((f"片尾有去向：「{cc['text'][:40]}」（{cc['pt']:.0f}pt）" if zh else f"End card says where to go: \"{cc['text'][:40]}\" ({cc['pt']:.0f}pt)"), fn('r', 19), TCOL['low']))
        else:
            tl_lines.append(('最后 6 秒没有告诉想要的人去哪' if zh else 'The last 6 s never say where to go', fn('r', 19), TCOL['medium']))
    else:
        tl_lines.append(('片子短于 8 秒，不单看片尾' if zh else 'Under 8 s; no separate ending check', fn('r', 19), MUTE))
    for f in r['flags']:
        if f['id'] == 'E4':
            tl_lines.append((f[lang] if lang in f else f['zh'], fn('m', 19), TCOL['medium']))
    au_lines = []
    if au.get('has_audio'):
        I, P = au.get('integrated_lufs'), au.get('true_peak_dbfs')
        okI = I is not None and -16 <= I <= -12
        okP = P is not None and P <= -1.0
        au_lines.append(((f"整条综合响度 {I:.1f} LUFS（要 -14 左右）" if zh else f"Integrated loudness {I:.1f} LUFS (target about -14)") if I is not None else '—', fn('m', 20), TCOL['low'] if okI else TCOL['medium']))
        au_lines.append(((f"真峰值 {P:.1f} dBFS（不过 -1）" if zh else f"True peak {P:.1f} dBFS (max -1)") if P is not None else '—', fn('m', 20), TCOL['low'] if okP else TCOL['medium']))
        fs = au.get('first_sound_t')
        au_lines.append(((f"第 {fs:.2f} 秒出声" if zh else f"Sound starts at {fs:.2f}s") if fs is not None else ('前 8 秒没出声' if zh else 'No sound in the first 8 s'), fn('r', 19), TCOL['low'] if fs is not None and fs <= 0.3 else TCOL['medium']))
    else:
        au_lines.append(('没有音轨' if zh else 'No audio track', fn('m', 20), TCOL['high']))
    hh = 76 + max(sum(measure_block(d, t, f_, half - 48, lh=1.42) + 10 for t, f_, _ in tl_lines), sum(measure_block(d, t, f_, half - 48, lh=1.42) + 10 for t, f_, _ in au_lines)) + 14
    for i, (title, ls) in enumerate((('片尾' if zh else 'Ending', tl_lines), (T['audio'][lang], au_lines))):
        x = M + i * (half + 20)
        card(d, [x, y, x + half, y + hh])
        d.text((x + 24, y + 20), title, font=fn('b', 26), fill=INK)
        yy = y + 76
        for t, f_, c in ls:
            yy = text_block(d, (x + 24, yy), t, f_, half - 48, c, lh=1.42) + 10
    y += hh + 22

    # ---- 和爆款比 ----
    if bench:
        rows = bench['rows']
        note = bench['note_' + lang]
        h = 76 + 34 + 36 * len(rows) + measure_block(d, note, fn('r', 17), IW - 48, lh=1.45) + 30
        card(d, [M, y, M + IW, y + h])
        d.text((M + 24, y + 20), T['bench'][lang], font=fn('b', 26), fill=INK)
        yy = y + 76
        cols = bench['columns']
        hdrs = [('项' if zh else 'Item')] + [c['label_' + lang] if ('label_' + lang) in c else c['label_zh'] for c in cols]
        cx = [M + 24, M + 470] + [M + 470 + 280 * (i + 1) for i in range(len(cols) - 1)]
        for i, hd in enumerate(hdrs):
            fnt = fn('m', 18) if not (not zh and has_cjk(hd)) else fn.cjk(18)
            d.text((cx[i], yy), hd, font=fnt, fill=MUTE)
        yy += 34
        for row in rows:
            d.line([(M + 24, yy - 6), (M + IW - 24, yy - 6)], fill=(238, 235, 228), width=1)
            d.text((cx[0], yy), row['label_' + lang], font=fn('r', 19), fill=INK)
            for i, v in enumerate(row['values'] if zh else row['values_en']):
                behind = (i == 0 and row.get('behind'))
                d.text((cx[i + 1], yy), str(v), font=fn('b' if i == 0 else 'r', 19), fill=TCOL['high'] if behind else (INK if i == 0 else SUB))
                if behind:
                    pill(d, (cx[i + 1] + d.textlength(str(v), font=fn('b', 19)) + 10, yy - 1), '落后' if zh else 'behind', COL['high'], fn('b', 14), pad=(8, 2))
            yy += 36
        text_block(d, (M + 24, yy + 6), note, fn('r', 17), IW - 48, MUTE, lh=1.45)
        y += h + 22
    return y
