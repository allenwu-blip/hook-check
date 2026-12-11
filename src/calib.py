"""用真实留存数据校准：calibration.csv 一条片子一行。

发出去时记「工具当时怎么判」（add-run），过 24 小时从后台记「真实数据」（add-real），
report 算：留存曲线掉得最多的那一秒，工具有没有标中、高；规则分和 3 秒留存、滑走率是不是一个方向；哪条规则准、哪条不准。
样本少于 10 条只列数，不下结论。
"""
import csv, json, math, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CSV = ROOT / 'calibration.csv'
COLS = ['run_id', 'video', 'platform', 'url', 'posted_at', 'tool_version', 'verdict', 'rule_score', 'levels_0to5', 'flags_by_second',
        'first_new_t', 'hook_words', 'hook_pt', 'small_lines_0', 'frozen_s_3', 'changes_3', 'first_sound_t', 'first_word_t', 'cover_main_n',
        'judge_levels_0to5', 'ref_levels_0to5',
        'read_at', 'hours_after', 'views', 'avg_watch_s', 'avg_watch_pct', 'retention_3s_pct', 'swipe_away_pct', 'completion_pct',
        'biggest_drop_s', 'retention_curve', 'likes', 'comments', 'shares', 'saves', 'follows', 'data_source', 'notes']
VERSION = '0.1'


def rows():
    if not CSV.exists():
        return []
    return list(csv.DictReader(open(CSV, encoding='utf-8')))


def write(rs):
    with open(CSV, 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=COLS)
        w.writeheader()
        for r in rs:
            w.writerow({k: r.get(k, '') for k in COLS})


def add_run(run_dir, platform, url='', posted=''):
    run_dir = Path(run_dir)
    m = json.load(open(run_dir / 'measure.json'))
    r = json.load(open(run_dir / 'rules.json'))
    bm = r.get('bench_metrics', {})
    j = json.load(open(run_dir / 'judgment.json')) if (run_dir / 'judgment.json').exists() else None
    ab = {'low': 'L', 'medium': 'M', 'high': 'H'}
    row = {'run_id': f"{run_dir.name}_{platform}", 'video': m['video'], 'platform': platform, 'url': url, 'posted_at': posted,
           'tool_version': VERSION, 'verdict': r['verdict'], 'rule_score': r['score'],
           'levels_0to5': ''.join(ab[s['level']] for s in r['seconds']),
           'flags_by_second': '|'.join('+'.join(f['id'] for f in s['flags']) for s in r['seconds']),
           'first_new_t': r['first_new_t'], 'hook_words': bm.get('first_caption_words'), 'hook_pt': r['hook_pt'],
           'small_lines_0': m['frames'][0]['n_small'], 'frozen_s_3': bm.get('frozen_s_in_3s'), 'changes_3': bm.get('changes_in_3s'),
           'first_sound_t': bm.get('first_sound_t'), 'first_word_t': bm.get('first_word_t'),
           'cover_main_n': len({c['text'] for c in r['cover'] if c['tier'] != 'envelope' and c['main'] and c['platform'] == platform}),
           'judge_levels_0to5': ''.join(ab[s['level']] for s in j['seconds']) if j else ''}
    rs = [x for x in rows() if x['run_id'] != row['run_id']]
    rs.append(row)
    write(rs)
    print('ADDED', row['run_id'])


def add_real(key, **kw):
    rs = rows()
    hit = [x for x in rs if x['run_id'] == key or (x['url'] and x['url'] == key)]
    if not hit:
        print('NOT_FOUND', key); return
    for x in hit:
        for k, v in kw.items():
            if k in COLS and v is not None:
                x[k] = v
    write(rs)
    print('UPDATED', [x['run_id'] for x in hit])


def spearman(a, b):
    n = len(a)
    if n < 3:
        return None
    ra = {v: i for i, v in enumerate(sorted(range(n), key=lambda i: a[i]))}
    rb = {v: i for i, v in enumerate(sorted(range(n), key=lambda i: b[i]))}
    d2 = sum((ra[i] - rb[i]) ** 2 for i in range(n))
    return 1 - 6 * d2 / (n * (n * n - 1))


def report():
    rs = rows()
    real = [x for x in rs if x.get('views') or x.get('retention_3s_pct') or x.get('swipe_away_pct') or x.get('biggest_drop_s')]
    print(f'一共 {len(rs)} 条，有真实数据的 {len(real)} 条')
    # 1) 掉得最多的那一秒，工具标中没有
    drops = [x for x in real if x.get('biggest_drop_s') not in ('', None)]
    hit = 0
    by_rule = {}
    for x in drops:
        s = int(float(x['biggest_drop_s']))
        lv = x['levels_0to5'][s] if s < len(x['levels_0to5']) else 'L'
        ok = lv in 'MH'
        hit += ok
        fl = x['flags_by_second'].split('|')
        for fid in (fl[s].split('+') if s < len(fl) and fl[s] else []):
            by_rule.setdefault(fid, [0, 0])
            by_rule[fid][0] += 1
        for k, f in enumerate(fl):
            for fid in (f.split('+') if f else []):
                by_rule.setdefault(fid, [0, 0])
                by_rule[fid][1] += 1
        print(f"  {x['run_id']}: 真实掉人最多在 {x['biggest_drop_s']}s，工具那一秒判 {lv}，{'标中' if ok else '没标中'}")
    if drops:
        print(f'掉人那一秒标中 {hit}/{len(drops)}')
        print('各规则：在「真掉人那一秒」出现几次 / 一共出现几秒')
        for fid, (a, b) in sorted(by_rule.items(), key=lambda kv: -kv[1][0]):
            print(f'  {fid}: {a}/{b}')
    # 2) 规则分和 3 秒留存、滑走率
    for metric, sign in (('retention_3s_pct', 1), ('swipe_away_pct', -1), ('avg_watch_pct', 1)):
        pairs = [(float(x['rule_score']), float(x[metric])) for x in real if x.get(metric) not in ('', None)]
        rho = spearman([a for a, _ in pairs], [b for _, b in pairs]) if len(pairs) >= 3 else None
        if pairs:
            print(f'规则分 vs {metric}: n={len(pairs)}' + (f', Spearman {rho:+.2f}（期望 {"正" if sign > 0 else "负"}）' if rho is not None else '，太少不算'))
    # 3) 逐秒留存曲线：工具和对照（另一位剪辑、另一个工具，写在 ref_levels_0to5）判得不一样的那几秒，看真掉了多少
    for x in real:
        cv = [float(v) for v in str(x.get('retention_curve') or '').replace('，', ',').split(',') if v.strip()]
        if len(cv) < 3:
            continue
        drops = [round(cv[k] - cv[k + 1], 1) for k in range(min(6, len(cv) - 1))]
        print(f"  {x['run_id']} 每秒掉的百分点 0-6s：{drops}")
        ours = x.get('judge_levels_0to5') or x['levels_0to5']
        ht = x.get('ref_levels_0to5') or ''
        print(f"    播放 {x.get('views') or '没记'}，读数时间 {x.get('read_at') or '没记'}")
        for k, d in enumerate(drops):
            if k < len(ours) and k < len(ht) and ours[k] != ht[k]:
                nb = [drops[i] for i in (k - 1, k + 1) if 0 <= i < len(drops)]
                ref = round(sum(nb) / len(nb), 1) if nb else None
                print(f"    {k}-{k + 1}s：工具 {ours[k]}，对照 {ht[k]}，这一秒掉 {d} 个百分点，前后两秒平均掉 {ref}（只列数，不到 10 条不判谁对）")
    if len(real) < 10:
        print('样本不到 10 条：只列数，不下哪条准不准的结论。')


if __name__ == '__main__':
    cmd = sys.argv[1]
    if cmd == 'add-run':
        a = sys.argv[2:]
        add_run(a[0], a[1], a[2] if len(a) > 2 else '', a[3] if len(a) > 3 else '')
    elif cmd == 'add-real':
        key = sys.argv[2]
        kv = dict(x.split('=', 1) for x in sys.argv[3:])
        add_real(key, **kv)
    elif cmd == 'report':
        report()
