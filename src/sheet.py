"""给看图的人（调用工具的 agent）一张拼图：0 到 8 秒每 0.5 秒一帧，按手机信息流里一格的大小（216x384）。
帧上标时间、剪切、画面变化档位，主字框（绿：能读，黄：偏小，红：看不清）。读一次就够。"""
import json, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

import fonts


def font(sz, bold=True):
    return fonts.truetype('zh', 'b' if bold else 'm', sz)


def make_sheet(m, out, cols=8, fw=216, fh=384, until=8.0):
    frames = [f for f in m['frames'] if f['t'] <= until + 1e-6]
    rows = (len(frames) + cols - 1) // cols
    pad, top = 8, 34
    W = cols * (fw + pad) + pad
    H = rows * (fh + top + pad) + pad
    sheet = Image.new('RGB', (W, H), (18, 18, 20))
    d = ImageDraw.Draw(sheet)
    bins = {round(b['t0'], 2): b for b in m['bins']}
    for i, f in enumerate(frames):
        r, c = divmod(i, cols)
        x, y = pad + c * (fw + pad), pad + r * (fh + top + pad)
        im = Image.open(f['png']).convert('RGB')
        w, h = im.size
        s = fw / w
        ih = int(h * s)
        im = im.resize((fw, ih), Image.LANCZOS)
        cell = Image.new('RGB', (fw, fh), (0, 0, 0))
        oy = (fh - ih) // 2
        cell.paste(im, (0, oy))
        cd = ImageDraw.Draw(cell)
        k = fw / 1080
        for l in f['lines']:
            if l['pt'] < 13:
                continue
            col = (60, 220, 120) if l['pt'] >= 18 else (250, 190, 40)
            b = [v * k for v in l['sbox']]
            b[1] -= 0; b[3] -= 0
            cd.rectangle(b, outline=col, width=1)
        for fc in f['faces']:
            cd.rectangle([v * k for v in fc['sbox']], outline=(80, 160, 255), width=2)
        sheet.paste(cell, (x, y + top))
        b = bins.get(round(f['t'], 2))
        tag = ''
        if b:
            tag = '切' if b['cuts'] else ('大动' if b['span_chg'] >= 0.02 or b['pan_px'] > 40 else ('小动' if b['span_chg'] >= 0.0015 else '定住'))
        d.text((x, y + 2), f"{f['t']:.1f}s", font=font(22), fill=(255, 255, 255))
        if tag:
            colr = {'切': (255, 120, 120), '大动': (120, 220, 140), '小动': (240, 200, 90), '定住': (255, 90, 90)}[tag]
            d.text((x + 90, y + 6), f'{tag}→', font=font(16, False), fill=colr)
    sheet.save(out, quality=88)
    return out


if __name__ == '__main__':
    m = json.load(open(sys.argv[1]))
    make_sheet(m, sys.argv[2])
