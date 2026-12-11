"""hook-check 测量层：只出数，不下判断。全部在本机跑，不跑大模型。

出：画面变化（每帧和每 0.5 秒）、剪切、整屏平移、黑场、响度曲线、出声和断声、
    OCR 每行（文字、手机上字高、对比度）、人脸、人体、动物、显著区域、平台遮挡命中、主页格子裁切。
坐标统一换到手机屏幕坐标 1080x1920（9:16 铺满宽度，非 9:16 的按宽度适配、上下居中）。
"""
import difflib, json, math, os, re, subprocess, sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
VB = ROOT / 'bin' / 'visionbatch'
MASKS = json.load(open(ROOT / 'masks.json'))
SCREEN_W, SCREEN_H = 1080, 1920
PHONE_PT = 390 / 1080          # 1080 宽的画面放在 390pt 宽的手机上，1 像素 = 0.361pt
SMALL_FPS = 30
cv2.setNumThreads(4)


def run(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, **kw)


def probe(path):
    r = run(['ffprobe', '-v', 'error', '-show_streams', '-show_format', '-of', 'json', str(path)])
    d = json.loads(r.stdout)
    v = next(s for s in d['streams'] if s['codec_type'] == 'video')
    a = [s for s in d['streams'] if s['codec_type'] == 'audio']
    num, den = (v.get('avg_frame_rate') or v.get('r_frame_rate') or '30/1').split('/')
    fps = float(num) / float(den or 1) if float(den or 1) else 30.0
    return {'duration': float(d['format'].get('duration', 0)), 'fps': round(fps, 3),
            'coded_w': int(v['width']), 'coded_h': int(v['height']), 'has_audio': bool(a)}


def keyframes(path, out_dir, T, step=0.5):
    """每 step 秒一帧原尺寸（ffmpeg 会按旋转信息转正）。返回 [(t, png)]。"""
    out_dir.mkdir(parents=True, exist_ok=True)
    for f in out_dir.glob('k_*.png'):
        f.unlink()
    n = int(round(T / step)) + 1
    run(['nice', '-n', '10', 'ffmpeg', '-v', 'error', '-y', '-threads', '4', '-t', f'{T + 0.02:.2f}', '-i', str(path),
         '-vf', f'fps={1 / step:g}', '-frames:v', str(n), str(out_dir / 'k_%02d.png')])
    files = sorted(out_dir.glob('k_*.png'))
    return [(round(i * step, 2), str(f)) for i, f in enumerate(files)]


def small_frames(path, T, w=144, h=256):
    """前 T 秒，30fps 固定采样，缩到 144x256（加黑边保持比例），RGB。"""
    vf = (f'fps={SMALL_FPS},scale={w}:{h}:force_original_aspect_ratio=decrease,'
          f'pad={w}:{h}:(ow-iw)/2:(oh-ih)/2,format=rgb24')
    r = subprocess.run(['nice', '-n', '10', 'ffmpeg', '-v', 'error', '-threads', '4', '-t', f'{T:.2f}', '-i', str(path),
                        '-vf', vf, '-f', 'rawvideo', '-'], capture_output=True)
    a = np.frombuffer(r.stdout, np.uint8)
    n = a.size // (w * h * 3)
    return a[:n * w * h * 3].reshape(n, h, w, 3)


def motion(frames, T, bin_s=0.5):
    """逐帧变化、剪切、整屏平移、每 0.5 秒变化量。"""
    n = len(frames)
    gray = np.stack([cv2.cvtColor(f, cv2.COLOR_RGB2GRAY) for f in frames]).astype(np.int16)
    # 上下、左右的黑边（信箱模式）不算画面：整段都接近黑的行列剪掉，变化量按真画面算
    mx = gray.max(axis=0)
    rows = np.where(mx.max(axis=1) > 24)[0]
    cols = np.where(mx.max(axis=0) > 24)[0]
    r0, r1 = (int(rows[0]), int(rows[-1]) + 1) if len(rows) else (0, gray.shape[1])
    c0, c1 = (int(cols[0]), int(cols[-1]) + 1) if len(cols) else (0, gray.shape[2])
    active = {'rows': [r0, r1], 'cols': [c0, c1], 'frac': round((r1 - r0) * (c1 - c0) / (gray.shape[1] * gray.shape[2]), 3)}
    gray = gray[:, r0:r1, c0:c1]
    frames = frames[:, r0:r1, c0:c1]
    hsv_h = []
    for f in frames:
        hsv = cv2.cvtColor(f, cv2.COLOR_RGB2HSV)
        hh = cv2.calcHist([hsv], [0, 1, 2], None, [18, 4, 4], [0, 180, 0, 256, 0, 256])
        hsv_h.append(cv2.normalize(hh, hh).flatten())
    per = []
    cuts = []
    for i in range(n):
        if i == 0:
            per.append({'i': 0, 't': 0.0, 'chg': 0.0, 'hist': 0.0, 'dx': 0.0, 'dy': 0.0}); continue
        d = np.abs(gray[i] - gray[i - 1])
        chg = float((d > 18).mean())
        hist = float(cv2.compareHist(hsv_h[i - 1], hsv_h[i], cv2.HISTCMP_BHATTACHARYYA))
        (dx, dy), resp = cv2.phaseCorrelate(gray[i - 1].astype(np.float32), gray[i].astype(np.float32))
        if resp < 0.25:
            dx = dy = 0.0
        per.append({'i': i, 't': round(i / SMALL_FPS, 3), 'chg': round(chg, 4), 'hist': round(hist, 3),
                    'dx': round(float(dx), 2), 'dy': round(float(dy), 2)})
        # 剪切：大面积像素变了，颜色分布也跳了；整屏平移（滚动）不算
        shift = abs(dx) + abs(dy)
        if chg > 0.30 and hist > 0.28 and shift < 1.0:
            cuts.append(round(i / SMALL_FPS, 2))
    # 合并相邻帧的同一次剪切（溶解、闪白会连着几帧）
    merged = []
    for c in cuts:
        if not merged or c - merged[-1] > 0.2:
            merged.append(c)
    bins = []
    nb = int(math.ceil(T / bin_s - 1e-6))
    for b in range(nb):
        i0, i1 = int(round(b * bin_s * SMALL_FPS)), min(n - 1, int(round((b + 1) * bin_s * SMALL_FPS)))
        if i0 >= n:
            break
        dm = (np.abs(gray[i1] - gray[i0]) > 18) if i1 > i0 else np.zeros(gray.shape[1:], bool)
        span = float(dm.mean())
        focus = None
        if dm.any():   # 变化集中在哪：最大的一块变化区（换到手机屏幕坐标）
            k_ = cv2.dilate(dm.astype(np.uint8), np.ones((5, 5), np.uint8))
            nlab, lab, st, _ = cv2.connectedComponentsWithStats(k_, 8)
            if nlab > 1:
                j = 1 + int(np.argmax(st[1:, cv2.CC_STAT_AREA]))
                x, y_, w_, h_ = st[j, :4]
                sc = 1080 / 144   # 小图 144x256 → 手机屏幕 1080x1920
                focus = [int((x + c0) * sc), int((y_ + r0) * sc), int((x + w_ + c0) * sc), int((y_ + h_ + r0) * sc)]
        seg = per[i0 + 1:i1 + 1] or [per[i0]]
        peak = max(p['chg'] for p in seg)
        act = float(np.mean([p['chg'] for p in seg]))
        pan = float(sum(abs(p['dx']) + abs(p['dy']) for p in seg)) * (SCREEN_W / frames.shape[2])
        bc = [c for c in merged if b * bin_s <= c < (b + 1) * bin_s]
        bins.append({'t0': round(b * bin_s, 2), 't1': round((b + 1) * bin_s, 2), 'span_chg': round(span, 4),
                     'peak_chg': round(peak, 4), 'mean_chg': round(act, 4), 'pan_px': round(pan, 1), 'cuts': bc, 'focus': focus})
    luma0 = float(gray[0].mean()) if n else 0.0
    luma_05 = float(gray[min(n - 1, 15)].mean()) if n else 0.0
    return per, merged, bins, {'first_frame_luma': round(luma0, 1), 'luma_at_0_5': round(luma_05, 1), 'active': active}


def audio(path, T, has_audio, full_dur):
    out = {'has_audio': has_audio}
    if not has_audio:
        return out
    # 1) PCM 包络：50ms 一格的 dBFS，算第一次出声、断声
    r = subprocess.run(['ffmpeg', '-v', 'error', '-t', f'{T:.2f}', '-i', str(path), '-vn', '-ac', '1', '-ar', '16000',
                        '-f', 's16le', '-'], capture_output=True)
    pcm = np.frombuffer(r.stdout, np.int16).astype(np.float32) / 32768
    win = 800
    k = len(pcm) // win
    rms = np.sqrt(np.mean(pcm[:k * win].reshape(k, win) ** 2, axis=1) + 1e-12) if k else np.array([])
    db = 20 * np.log10(rms + 1e-9)
    env = [{'t': round(i * 0.05, 2), 'db': round(float(x), 1)} for i, x in enumerate(db)]
    loud = np.where(db > -40)[0]
    out['first_sound_t'] = round(float(loud[0]) * 0.05, 2) if len(loud) else None
    gaps = []
    if len(loud):
        quiet = db < -45
        i = int(loud[0])
        while i < len(db):
            if quiet[i]:
                j = i
                while j < len(db) and quiet[j]:
                    j += 1
                if (j - i) * 0.05 >= 0.3:
                    gaps.append([round(i * 0.05, 2), round(j * 0.05, 2)])
                i = j
            else:
                i += 1
    out['gaps'] = gaps
    out['env'] = env
    out['clicks'] = clicks(pcm)
    # 2) EBU R128 瞬时响度（400ms 窗口），每 0.1 秒一个
    r = run(['ffmpeg', '-v', 'info', '-nostats', '-t', f'{T:.2f}', '-i', str(path), '-vn', '-af', 'ebur128', '-f', 'null', '-'])
    mom = []
    for m in re.finditer(r't:\s*([\d.]+)\s+TARGET:.*?M:\s*(-?[\d.]+|-inf)\s+S:\s*(-?[\d.]+|-inf)', r.stderr):
        t, M, S = float(m.group(1)), m.group(2), m.group(3)
        mom.append({'t': round(t, 2), 'M': -120.0 if M == '-inf' else float(M), 'S': -120.0 if S == '-inf' else float(S)})
    out['momentary'] = mom
    # 3) 整条的综合响度和真峰值（发前硬门槛 -14 LUFS、峰值不过 -1）
    r = run(['ffmpeg', '-v', 'info', '-nostats', '-i', str(path), '-vn', '-af', 'ebur128=peak=true', '-f', 'null', '-'])
    I = re.findall(r'I:\s*(-?[\d.]+) LUFS', r.stderr)
    P = re.findall(r'Peak:\s*(-?[\d.]+|-inf) dBFS', r.stderr)
    out['integrated_lufs'] = float(I[-1]) if I else None
    out['true_peak_dbfs'] = (None if not P or P[-1] == '-inf' else float(P[-1]))
    return out


def clicks(pcm, sr=16000):
    """短促的高频声（按键、点击、打击乐的镲）：频谱突变的峰，且峰那一帧的重心在 2.5kHz 以上、50ms 内衰减一半。"""
    if len(pcm) < sr // 2:
        return []
    n, hop = 512, 160
    k = 1 + (len(pcm) - n) // hop
    idx = np.arange(n)[None, :] + hop * np.arange(k)[:, None]
    S = np.abs(np.fft.rfft(pcm[idx] * np.hanning(n), axis=1))
    f = np.fft.rfftfreq(n, 1 / sr)
    band = (f >= 2000) & (f <= 7000)
    L = np.log1p(100 * S[:, band])
    flux = np.maximum(0, np.diff(L, axis=0)).sum(axis=1)
    flux = np.concatenate([[0], flux])
    thr = np.median(flux) + 3 * (np.median(np.abs(flux - np.median(flux))) + 1e-6) * 1.4826
    cen = (S * f).sum(axis=1) / (S.sum(axis=1) + 1e-9)
    e = (S ** 2).sum(axis=1)
    out, last = [], -1e9
    for i in range(1, k - 6):
        if flux[i] > thr and flux[i] >= flux[i - 1] and flux[i] >= flux[i + 1] and (i - last) * hop / sr >= 0.06:
            if cen[i] > 2500 and e[i + 5] < 0.5 * e[i]:
                out.append(round(i * hop / sr, 3)); last = i
    return out


def to_screen(box, w, h):
    """原画坐标 → 手机屏幕坐标（1080x1920，按宽度适配，上下居中）。"""
    s = SCREEN_W / w
    yoff = (SCREEN_H - h * s) / 2
    x0, y0, x1, y1 = box
    return [round(x0 * s), round(y0 * s + yoff), round(x1 * s), round(y1 * s + yoff)]


def rel_lum(rgb):
    c = rgb.astype(np.float32) / 255
    c = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    return 0.2126 * c[..., 0] + 0.7152 * c[..., 1] + 0.0722 * c[..., 2]


def text_contrast(img, box):
    """框里用 Otsu 分两团：少的一团当字，多的一团当底，按 WCAG 公式算对比度。"""
    x0, y0, x1, y1 = box
    H, W = img.shape[:2]
    x0, y0, x1, y1 = max(0, x0 - 2), max(0, y0 - 2), min(W, x1 + 2), min(H, y1 + 2)
    crop = img[y0:y1, x0:x1]
    if crop.size < 30:
        return None
    g = cv2.cvtColor(crop, cv2.COLOR_RGB2GRAY)
    _, m = cv2.threshold(g, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    m = m > 0
    if m.mean() > 0.5:
        m = ~m
    if m.sum() < 5 or (~m).sum() < 5:
        return None
    L = rel_lum(crop)
    lt, lb = float(np.median(L[m])), float(np.median(L[~m]))
    hi, lo = max(lt, lb), min(lt, lb)
    return round((hi + 0.05) / (lo + 0.05), 2)


def words_of(s):
    cjk = len(re.findall(r'[\u3400-\u9fff]', s))
    lat = len(re.findall(r'[A-Za-z0-9]+(?:[\'’][A-Za-z]+)?', s))
    return cjk + lat, cjk, lat


def overlap_frac(a, b):
    x0, y0 = max(a[0], b[0]), max(a[1], b[1])
    x1, y1 = min(a[2], b[2]), min(a[3], b[3])
    if x1 <= x0 or y1 <= y0:
        return 0.0
    return (x1 - x0) * (y1 - y0) / max(1, (a[2] - a[0]) * (a[3] - a[1]))


def mask_hits(box, kind):
    """kind: text / face。对每个平台，返回压到的界面区（core = 实测或估的真界面；envelope = 保守安全框外）。"""
    hits = []
    for pid, p in MASKS['platforms'].items():
        best = None
        for z in p['zones']:
            f = overlap_frac(box, z['rect'])
            if f >= (0.2 if kind == 'text' else 0.25) and (best is None or f > best[1]):
                best = (z, f)
        ex = p.get('envelope')
        off_out = None
        if ex:
            inside = overlap_frac(box, ex['safe_box']) - sum(overlap_frac(box, c) for c in ex.get('cuts', []))
            off_out = inside < 0.8
        if best:
            z, f = best
            hits.append({'platform': pid, 'zone': z['id'], 'zh': z['zh'], 'en': z['en'], 'tier': z['kind'], 'frac': round(f, 2), 'official_out': off_out})
        elif off_out:
            hits.append({'platform': pid, 'zone': 'envelope', 'zh': '官方安全区（广告版）外', 'en': 'outside the official (ads) safe zone',
                         'tier': 'envelope', 'frac': round(1 - inside, 2), 'official_out': True})
    return hits


def vision(kfs):
    r = run([str(VB)] + [p for _, p in kfs], timeout=300)
    res = {}
    for line in r.stdout.splitlines():
        try:
            d = json.loads(line)
        except Exception:
            continue
        res[d['path']] = d
    return res


CTA = re.compile(r'(link in bio|in bio|free|try it|try|sign up|follow|subscribe|comment|save this|preview|\.com|\.app|\.io|\.ai|link|关注|链接|评论区|主页|私信|免费|试试|点击|收藏|下载)', re.I)


def tail(video, dur, out_dir, span=6.0):
    """片尾：最后一次大变化、最后一次换字是在结束前几秒，片尾有没有告诉人去哪。"""
    if dur < 8:
        return None
    t_start = max(0.0, dur - span)
    td = out_dir / 'tail'
    td.mkdir(exist_ok=True)
    for f in td.glob('*.png'):
        f.unlink()
    pts = [round(t_start + i * 0.5, 2) for i in range(int(span / 0.5)) if t_start + i * 0.5 < dur - 0.05] + [round(dur - 0.1, 2)]
    paths = []
    for i, t in enumerate(pts):
        p = td / f't_{i:02d}.png'
        run(['ffmpeg', '-v', 'error', '-y', '-ss', f'{t:.2f}', '-i', str(video), '-frames:v', '1', str(p)])
        if p.exists():
            paths.append((t, str(p)))
    vis = vision(paths)
    sm = subprocess.run(['nice', '-n', '10', 'ffmpeg', '-v', 'error', '-threads', '4', '-ss', f'{t_start:.2f}', '-i', str(video),
                         '-vf', f'fps={SMALL_FPS},scale=144:256:force_original_aspect_ratio=decrease,pad=144:256:(ow-iw)/2:(oh-ih)/2,format=gray',
                         '-f', 'rawvideo', '-'], capture_output=True).stdout
    g = np.frombuffer(sm, np.uint8)
    n = g.size // (144 * 256)
    g = g[:n * 144 * 256].reshape(n, 256, 144).astype(np.int16)
    big = [round(t_start + i / SMALL_FPS, 2) for i in range(1, n) if float((np.abs(g[i] - g[i - 1]) > 18).mean()) >= 0.02]
    frames, prev, last_txt_t, cta = [], None, None, []
    for t, p in paths:
        d = vis.get(p, {})
        im = Image.open(p)
        w, h = im.size
        lines = []
        for o in d.get('ocr', []):
            if o['conf'] < 0.3:
                continue
            sb = to_screen(o['box'], w, h)
            pt = round((sb[3] - sb[1]) * PHONE_PT, 1)
            lines.append({'text': o['text'], 'pt': pt})
            if CTA.search(o['text']) and pt >= 11:
                cta.append({'t': t, 'text': o['text'], 'pt': pt})
        big_txt = ' '.join(l['text'] for l in sorted(lines, key=lambda l: -l['pt'])[:3])
        if prev is not None and difflib.SequenceMatcher(None, re.sub(r'\W+', '', big_txt.lower()), re.sub(r'\W+', '', prev.lower())).ratio() < 0.8:
            last_txt_t = t   # OCR 每帧会抖几个字，相似度 0.8 以下才算换了字
        prev = big_txt
        frames.append({'t': t, 'png': p, 'big_text': big_txt[:120]})
    last_big = big[-1] if big else None
    last_evt = max([x for x in (last_big, last_txt_t) if x is not None], default=None)
    # 中段：6 秒以后到结尾，最长一段没有大变化（≥2%）的是哪里。看「兑现以后拖不拖」
    mid = None
    if dur <= 120:
        fps = 10
        sm2 = subprocess.run(['nice', '-n', '10', 'ffmpeg', '-v', 'error', '-threads', '4', '-ss', '6', '-i', str(video),
                              '-vf', f'fps={fps},scale=144:256:force_original_aspect_ratio=decrease,pad=144:256:(ow-iw)/2:(oh-ih)/2,format=gray',
                              '-f', 'rawvideo', '-'], capture_output=True).stdout
        g2 = np.frombuffer(sm2, np.uint8)
        n2 = g2.size // (144 * 256)
        if n2 > 2:
            g2 = g2[:n2 * 144 * 256].reshape(n2, 256, 144).astype(np.int16)
            ev = [6.0] + [round(6.0 + i / fps, 2) for i in range(1, n2) if float((np.abs(g2[i] - g2[i - 1]) > 18).mean()) >= 0.02] + [dur]
            gaps = [(ev[i + 1] - ev[i], ev[i], ev[i + 1]) for i in range(len(ev) - 1)]
            L, a, b = max(gaps)
            mid = {'longest_still_s': round(L, 2), 'from': a, 'to': b}
    return {'start': t_start, 'end': dur, 'last_big_change_t': last_big, 'last_text_change_t': last_txt_t,
            'dead_tail_s': round(dur - last_evt, 2) if last_evt is not None else None, 'cta': cta, 'frames': frames, 'mid': mid}


def measure(video, out_dir, T=8.0):
    video = Path(video).resolve()
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    info = probe(video)
    T = min(T, info['duration'])
    kfs = keyframes(video, out_dir / 'frames', T)
    sm = small_frames(video, T)
    per, cuts, bins, lum = motion(sm, T)
    au = audio(video, T, info['has_audio'], info['duration'])
    vis = vision(kfs)
    frames = []
    for t, p in kfs:
        d = vis.get(p, {})
        img = np.asarray(Image.open(p).convert('RGB'))
        h, w = img.shape[:2]
        info['w'], info['h'] = w, h
        lines = []
        for o in d.get('ocr', []):
            txt = o['text'].strip()
            nw, cjk, lat = words_of(txt)
            if o['conf'] < 0.3 or nw == 0:
                continue
            sb = to_screen(o['box'], w, h)
            pt = round((sb[3] - sb[1]) * PHONE_PT, 1)
            lines.append({'text': txt, 'conf': round(o['conf'], 2), 'box': o['box'], 'sbox': sb, 'pt': pt,
                          'words': nw, 'contrast': text_contrast(img, o['box']),
                          'hits': mask_hits(sb, 'text') if pt >= 11 else []})
        faces = []
        for o in d.get('faces', []):
            if o['conf'] < 0.5:
                continue
            sb = to_screen(o['box'], w, h)
            area = (sb[2] - sb[0]) * (sb[3] - sb[1]) / (SCREEN_W * SCREEN_H)
            faces.append({'box': o['box'], 'sbox': sb, 'area': round(area, 4), 'conf': round(o['conf'], 2),
                          'hits': mask_hits(sb, 'face')})
        humans = [{'sbox': to_screen(o['box'], w, h), 'conf': round(o['conf'], 2)} for o in d.get('humans', []) if o['conf'] >= 0.5]
        animals = [{'sbox': to_screen(o['box'], w, h), 'label': o['label'], 'conf': round(o['conf'], 2)} for o in d.get('animals', []) if o['conf'] >= 0.5]
        sal = [{'sbox': to_screen(o['box'], w, h)} for o in d.get('salient', [])]
        big = [l for l in lines if l['pt'] >= 13]
        frames.append({'t': t, 'png': p, 'lines': lines, 'faces': faces, 'humans': humans, 'animals': animals, 'salient': sal,
                       'n_lines': len(lines), 'n_small': sum(1 for l in lines if l['pt'] < 13),
                       'big_words': sum(l['words'] for l in big), 'luma': round(float(img.mean()), 1)})
    m = {'video': str(video), 'name': video.name, 'info': info, 'window': T, 'cuts': cuts, 'bins': bins,
         'per_frame': per, 'luma': lum, 'audio': au, 'frames': frames}
    m['grid'] = grid_crop(frames[0]) if frames else None
    try:
        m['tail'] = tail(video, info['duration'], out_dir)
    except Exception as e:   # 片尾只是加项，出错不挡前 6 秒
        m['tail'] = {'error': str(e)[:200]}
    json.dump(m, open(out_dir / 'measure.json', 'w'), ensure_ascii=False, indent=1)
    return m


def grid_crop(f0):
    """主页格子按 3:4 取中间（1080x1920 里 y 240-1680）。首帧的大字有没有被切。"""
    y0, y1 = 240, 1680
    cut = []
    for l in f0['lines']:
        if l['pt'] < 13:
            continue
        b = l['sbox']
        inside = overlap_frac(b, [0, y0, SCREEN_W, y1])
        if inside < 0.9:
            cut.append({'text': l['text'], 'inside': round(inside, 2)})
    return {'crop': [0, y0, SCREEN_W, y1], 'cut_lines': cut}


if __name__ == '__main__':
    v, o = sys.argv[1], sys.argv[2]
    m = measure(v, o, float(sys.argv[3]) if len(sys.argv) > 3 else 8.0)
    print(json.dumps({'cuts': m['cuts'], 'first_sound': m['audio'].get('first_sound_t'),
                      'n_frames': len(m['frames'])}, ensure_ascii=False))
