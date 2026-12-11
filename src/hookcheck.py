"""hook-check 命令行。

  scan <视频或公开链接> [--out 目录] [--platforms tiktok,reels,shorts] [--account 号] [--asr auto|off] [--fresh]
       测量（本机）→ 转写（--asr auto 才跑）→ 规则 → 和对照片比 → 手机大小拼图 → 自动草稿报告
  script <脚本.txt> [--out 目录]      拍之前只有脚本时，查开头几行字
  compare <旧版目录> <新版目录>        改完一版和上一版逐项比
  render <目录> [--allow-draft]
       检查 judgment.json（lint），出 report_zh.png、report_en.png、report.md
  bench-add <视频> --id X --label-zh .. --label-en .. --stats-zh .. --stats-en ..
  calib add-run <目录> <平台> [链接] [发布时间] | calib add-real <run_id或链接> 字段=值 ... | calib report
"""
import argparse, json, os, re, subprocess, sys, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import measure, rules, sheet, judge, render, bench as benchmod, calib  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


def default_out(video):
    v = Path(video).resolve()
    return v.parent / 'hookcheck' / v.stem


def try_asr(video, out, wait):
    """转写前几秒的人声（mlx-whisper，只在 Apple 芯片 Mac 上能跑）。出错就跳过，报告里写「没转写」。
    想和别的重活排队，可以设 HOOKCHECK_ASR_PRE / HOOKCHECK_ASR_POST 两条 shell 命令，转写前后各跑一次。"""
    pre, post = os.environ.get('HOOKCHECK_ASR_PRE'), os.environ.get('HOOKCHECK_ASR_POST')
    if pre:
        r = subprocess.run(pre, shell=True, capture_output=True, text=True, timeout=wait + 15)
        if r.returncode != 0:
            return {'note': '没转写：HOOKCHECK_ASR_PRE 没通过', 'words': None}
    try:
        p = subprocess.run([sys.executable, str(ROOT / 'src/asr.py'), str(video), str(out / 'asr.json')], capture_output=True, text=True,
                           env=dict(os.environ, OMP_NUM_THREADS='4'), timeout=900)
        if p.returncode != 0:
            return {'note': '没转写：whisper 出错（只支持 Apple 芯片 Mac，要先 pip install mlx-whisper）', 'words': None, 'err': p.stderr[-400:]}
        return json.load(open(out / 'asr.json'))
    except Exception as e:
        return {'note': f'没转写：{type(e).__name__}', 'words': None}
    finally:
        if post:
            subprocess.run(post, shell=True, capture_output=True)


def compare(d1, d2):
    """改了一版以后和上一版逐项比：每秒风险、规则、关键数字。出 compare.md 放在新版目录里。"""
    d1, d2 = Path(d1), Path(d2)
    R = [json.load(open(d / 'rules.json')) for d in (d1, d2)]
    J = [json.load(open(d / 'judgment.json')) if (d / 'judgment.json').exists() else None for d in (d1, d2)]
    ab = {'low': 'L', 'medium': 'M', 'high': 'H'}
    lv = [''.join(ab[s['level']] for s in (j['seconds'] if j else r['seconds'])) for r, j in zip(R, J)]
    L = [f'# 两版对比', '', f'- 旧：{d1}', f'- 新：{d2}', '',
         f"- 判定：{R[0]['verdict']} → {R[1]['verdict']}；规则分 {R[0]['score']} → {R[1]['score']}",
         f'- 逐秒（0 到 6 秒，L 低 M 中 H 高）：{lv[0]} → {lv[1]}']
    for k in ('first_new_t',):
        L.append(f'- 第一次有新东西：{R[0][k]}s → {R[1][k]}s')
    b0, b1 = R[0].get('bench_metrics', {}), R[1].get('bench_metrics', {})
    names = {'first_action_frame': '第一个动作在第几帧', 'first_caption_words': '第一句屏幕字几个词', 'first_cut_t': '第一次剪切',
             'changes_in_3s': '前 3 秒大变化几次', 'frozen_s_in_3s': '前 3 秒定住几秒', 'first_sound_t': '第一次出声', 'face_at_0': '0 秒有人脸'}
    for k, n in names.items():
        if b0.get(k) != b1.get(k):
            L.append(f'- {n}：{b0.get(k)} → {b1.get(k)}')
    cov = [len({c['text'] for c in r['cover'] if c['tier'] != 'envelope' and (c['main'] or c['kind'] == 'face')}) for r in R]
    L.append(f'- 被平台盖住的要紧字和脸：{cov[0]} → {cov[1]}')
    f0 = {(f['id'], int(f['t0'])) for f in R[0]['flags'] if f.get('kind', 'risk') == 'risk'}
    f1 = {(f['id'], int(f['t0'])) for f in R[1]['flags'] if f.get('kind', 'risk') == 'risk'}
    gone, new = sorted(f0 - f1), sorted(f1 - f0)
    L.append('- 去掉了的风险：' + ('、'.join(f'{i}@{t}s' for i, t in gone) or '没有'))
    L.append('- 新冒出来的风险：' + ('、'.join(f'{i}@{t}s' for i, t in new) or '没有'))
    (d2 / 'compare.md').write_text('\n'.join(L), encoding='utf-8')
    print('\n'.join(L))


def fetch_url(url):
    """公开链接（YouTube、TikTok 等 yt-dlp 能下的）先下到本机再查。只下载，不上传，不登录。"""
    dl = ROOT / 'runs' / '_dl'
    dl.mkdir(parents=True, exist_ok=True)
    r = subprocess.run(['yt-dlp', '-q', '--no-playlist', '-f', 'bv*[height<=1920]+ba/b', '--merge-output-format', 'mp4',
                        '-o', str(dl / '%(extractor)s_%(id)s.%(ext)s'), '--print', 'after_move:filepath', url], capture_output=True, text=True, timeout=300)
    p = [l for l in r.stdout.splitlines() if l.strip()]
    if r.returncode != 0 or not p:
        sys.exit(f'DOWNLOAD_FAIL {url}\n{r.stderr[-300:]}\n私密、要登录的链接（IG 多半要）请先把文件存到本机再 scan 文件。')
    return p[-1]


def scan(a):
    t0 = time.time()
    if re.match(r'https?://', a.video):
        a.video = fetch_url(a.video)
    video = Path(a.video).resolve()
    out = Path(a.out).resolve() if a.out else default_out(video)
    out.mkdir(parents=True, exist_ok=True)
    mj = out / 'measure.json'
    if a.fresh or not mj.exists() or mj.stat().st_mtime < video.stat().st_mtime:
        m = measure.measure(video, out)
    else:
        m = json.load(open(mj))
    if a.asr == 'auto':
        if (out / 'asr.json').exists() and not a.fresh:
            m['asr'] = json.load(open(out / 'asr.json'))
        elif m['audio'].get('has_audio'):
            m['asr'] = try_asr(video, out, a.asr_wait)
    elif a.asr == 'off':
        m['asr'] = {'note': '没转写（--asr off）', 'words': None}
    if m.get('asr') and m['asr'].get('words') is None:
        m['asr'] = {**m['asr'], 'speech_spans': None}
    plats = tuple(a.platforms.split(','))
    r = rules.evaluate(m, window=a.window, platforms=plats)
    r['window'] = a.window
    r['platforms'] = list(plats)
    r['cover'] = m['cover']
    r['bench_metrics'] = rules.bench_metrics(m)
    r['jargon'] = m.get('jargon', [])
    if a.account:
        ap_ = ROOT / 'accounts.json'
        if not ap_.exists():
            sys.exit('NO_ACCOUNTS_FILE 先把 accounts.example.json 复制成 accounts.json，写上你的号和观众')
        acc = json.load(open(ap_))['accounts'].get(a.account)
        if not acc:
            sys.exit(f'NO_ACCOUNT {a.account}，可选：' + ', '.join(json.load(open(ap_))['accounts']))
        r['account'] = {'id': a.account, **acc}
    json.dump(m, open(mj, 'w'), ensure_ascii=False, indent=1)
    json.dump(r, open(out / 'rules.json', 'w'), ensure_ascii=False, indent=1)
    benches = [b for b in benchmod.load() if Path(b.get('video', '')).resolve() != video]
    cmp_ = benchmod.compare(r['bench_metrics'], benches)
    if cmp_:
        json.dump(cmp_, open(out / 'bench_cmp.json', 'w'), ensure_ascii=False, indent=1)
    sheet.make_sheet(m, out / 'sheet_phone.jpg')
    d = judge.draft(m, r)
    json.dump(d, open(out / 'judgment.draft.json', 'w'), ensure_ascii=False, indent=1)
    judge.judge_md(m, r, out)
    jp = out / 'judgment.json'
    use = d
    if jp.exists() and not a.fresh:
        jj = json.load(open(jp))
        errs = judge.lint(jj, r)
        if errs:
            print('LINT_FAIL judgment.json 先不用，报告出草稿：' + '；'.join(errs[:3]))
        else:
            use = jj
            use['draft'] = False
    for lang in ('zh', 'en'):
        render.render(out, lang, use, use.get('draft', False))
    judge.report_md(m, r, use, out, cmp_)
    dt = time.time() - t0
    lv = {'low': 'L', 'medium': 'M', 'high': 'H'}
    print(f"OUT {out}")
    print(f"VERDICT {r['verdict']} score={r['score']} per_second={''.join(lv[s['level']] for s in r['seconds'])} first_new={r['first_new_t']}s cuts={m['cuts'][:3]} secs={dt:.0f}")
    for s in r['seconds']:
        if s['flags']:
            print(f"  {s['t']}s {s['level']}: {s['flags'][0]['zh']}")
    cov = sorted({(c['text'][:24], c['platform']) for c in r['cover'] if c['tier'] != 'envelope' and c['main']})
    print(f"COVER_MAIN {len(cov)} {cov[:4]}")
    asr = m.get('asr') or {}
    print(f"ASR {'words=' + str(len(asr['words'])) if asr.get('words') is not None else asr.get('note', '没跑')}")
    print(f"NEXT 读 {out}/judge.md，看一次 {out}/sheet_phone.jpg，把 judgment.draft.json 改好存成 judgment.json，再跑 render")


def do_render(a):
    out = Path(a.dir).resolve()
    m = json.load(open(out / 'measure.json'))
    r = json.load(open(out / 'rules.json'))
    jp = out / 'judgment.json'
    if not jp.exists():
        if not a.allow_draft:
            print('NO_JUDGMENT 还没有 judgment.json；要出草稿加 --allow-draft'); sys.exit(2)
        j = json.load(open(out / 'judgment.draft.json'))
    else:
        j = json.load(open(jp))
        errs = judge.lint(j, r)
        if errs:
            print('LINT_FAIL')
            for e in errs:
                print('  -', e)
            sys.exit(3)
        j['draft'] = False
    cmp_ = json.load(open(out / 'bench_cmp.json')) if (out / 'bench_cmp.json').exists() else None
    ps = [render.render(out, lang, j, j.get('draft', False)) for lang in ('zh', 'en')]
    judge.report_md(m, r, j, out, cmp_)
    print('LINT_OK' if jp.exists() else 'DRAFT')
    for p in ps:
        print('REPORT', p)
    print('REPORT', out / 'report.md')


def bench_add(a):
    video = Path(a.video).resolve()
    out = ROOT / 'runs' / f'bench_{a.id}'
    m = measure.measure(video, out)
    asr_p = out / 'asr.json'
    if asr_p.exists():
        m['asr'] = json.load(open(asr_p))
    met = rules.bench_metrics(m)
    b = {'id': a.id, 'video': str(video), 'label_zh': a.label_zh, 'label_en': a.label_en, 'stats_zh': a.stats_zh, 'stats_en': a.stats_en,
         'metrics': met, 'measured': time.strftime('%Y-%m-%d %H:%M')}
    (ROOT / 'bench').mkdir(exist_ok=True)
    json.dump(b, open(ROOT / 'bench' / f'{a.id}.json', 'w'), ensure_ascii=False, indent=1)
    print('BENCH', a.id, json.dumps(met, ensure_ascii=False))


def main():
    ap = argparse.ArgumentParser(prog='hookcheck')
    sp = ap.add_subparsers(dest='cmd', required=True)
    s = sp.add_parser('scan'); s.add_argument('video'); s.add_argument('--out'); s.add_argument('--platforms', default='tiktok,reels,shorts')
    s.add_argument('--asr', default='off', choices=['auto', 'off']); s.add_argument('--asr-wait', type=int, default=60)  # 转写默认 off；auto 要 Apple 芯片 Mac 和 mlx-whisper
    s.add_argument('--window', type=float, default=6.0); s.add_argument('--fresh', action='store_true')
    s.add_argument('--account', help='accounts.json 里的号，比如 tiktok_main')
    s = sp.add_parser('compare'); s.add_argument('old'); s.add_argument('new')
    s = sp.add_parser('script'); s.add_argument('file'); s.add_argument('--out')
    s = sp.add_parser('render'); s.add_argument('dir'); s.add_argument('--allow-draft', action='store_true')
    s = sp.add_parser('bench-add'); s.add_argument('video'); s.add_argument('--id', required=True)
    s.add_argument('--label-zh', required=True); s.add_argument('--label-en', required=True)
    s.add_argument('--stats-zh', default=''); s.add_argument('--stats-en', default='')
    s = sp.add_parser('calib'); s.add_argument('rest', nargs=argparse.REMAINDER)
    a = ap.parse_args()
    if a.cmd == 'scan':
        a.window = int(a.window)
        scan(a)
    elif a.cmd == 'render':
        do_render(a)
    elif a.cmd == 'bench-add':
        bench_add(a)
    elif a.cmd == 'compare':
        compare(a.old, a.new)
    elif a.cmd == 'script':
        import script_check
        p, fl = script_check.check(a.file, a.out)
        print('SCRIPT_CHECK', p)
        for f in fl:
            print(' ', f)
        print('NEXT 读 script_check.md，照「看的人接着写」写三个开头；拍完再 scan 成片')
    elif a.cmd == 'calib':
        sys.argv = ['calib.py'] + a.rest
        cmd = a.rest[0]
        if cmd == 'add-run':
            calib.add_run(*a.rest[1:])
        elif cmd == 'add-real':
            calib.add_real(a.rest[1], **dict(x.split('=', 1) for x in a.rest[2:]))
        else:
            calib.report()


if __name__ == '__main__':
    main()
