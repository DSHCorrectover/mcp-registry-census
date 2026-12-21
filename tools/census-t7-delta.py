#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""census-t7-delta.py — MCP 官方注册表普查 T+7 差分判定（2026-12-01 跑）
口径：与 merge-t0.py 同源——v1 五分类（proper-auth-challenge/exposure/no-mcp/blocked-403/unreachable）；
b1=500 样本历史口径仅聚合、无端点明细 → 端点级 diff 覆盖 b2-b8（6423 端点），b1 单独标注不计入 diff 分母。
用法:
  干跑自检:  python3 census-t7-delta.py --selftest          # T1:=T0 重放，期望零 diff
  正式判定:  python3 census-t7-delta.py --t1 <T1明细.json...> [--label t1-20261201]
输入 schema 与 T0 批文件一致: {"results":[{"url","v1","status",...}]}
输出: results/delta-<label>.json + results/verdicts-t0-<label>.jsonl + MANIFEST 追加
红线：分子分母独立重算；无 v1 字段的记录=废记录拒收；零估算。
"""
import json, glob, math, os, sys, hashlib, datetime

os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # 仓库根
VALID = {'proper-auth-challenge', 'exposure', 'no-mcp', 'blocked-403', 'unreachable', 'ambiguous'}  # ambiguous: T0 实存 1 条（mcp.frankki.app），同 blocked-403/unreachable 不入 reach 分母

def wilson(k, n, z=1.96):
    if n == 0: return [0, 0]
    p = k / n; d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [round(c - h, 4), round(c + h, 4)]

def load_t0():
    eps = {}
    n = 0
    for b in range(2, 8):
        f = [x for x in glob.glob(f'data/census-batch{b}-20261124.json') if '.sha256' not in x]
        for r in json.load(open(f[0]))['results']:
            u = r.get('url')
            if not u: raise SystemExit(f'FAIL b{b}: 无 url 记录')
            if u in eps: raise SystemExit(f'FAIL b{b}: 重复 url {u}')
            eps[u] = r['v1']; n += 1
    for f in sorted(glob.glob('shards-b8/b8-shard-01-part*.json')):
        for r in json.load(open(f))['results']:
            u = r.get('url')
            if not u or u in eps: raise SystemExit(f'FAIL b8: url 缺失/重复 {u}')
            eps[u] = r['v1']; n += 1
    assert n == 6423, f'T0 端点级总数 {n} != 6423 (b2-b8)'
    bad = [u for u, v in eps.items() if v not in VALID]
    assert not bad, f'T0 非法 v1: {bad[:3]}'
    return eps

def load_t1(paths):
    eps = {}
    for p in paths:
        if not os.path.exists(p):
            raise SystemExit(f'FAIL {p}: 文件不存在（干净拒收，不裸 traceback）')
        for r in json.load(open(p))['results']:
            u = r.get('url'); v = r.get('v1')
            if not u: raise SystemExit(f'FAIL {p}: 无 url 记录')
            if u in eps: raise SystemExit(f'FAIL {p}: 重复 url {u}')
            if v not in VALID: raise SystemExit(f'FAIL {p}: 非法 v1 {v!r} @ {u}（无证据指针=废记录，拒收）')
            eps[u] = v
    return eps

def diff(t0, t1):
    keys = set(t0) | set(t1)
    trans = {}
    added, removed = [], []
    for u in keys:
        a, b = t0.get(u), t1.get(u)
        if a is None: added.append(u); continue
        if b is None: removed.append(u); continue
        if a != b:
            trans[(a, b)] = trans.get((a, b), 0) + 1
    c1 = {}
    for v in t1.values(): c1[v] = c1.get(v, 0) + 1
    c0 = {}
    for v in t0.values(): c0[v] = c0.get(v, 0) + 1
    reach1 = c1.get('proper-auth-challenge', 0) + c1.get('exposure', 0) + c1.get('no-mcp', 0)
    reach0 = c0.get('proper-auth-challenge', 0) + c0.get('exposure', 0) + c0.get('no-mcp', 0)
    return {
        'endpoints_t0': len(t0), 'endpoints_t1': len(t1),
        'added': len(added), 'removed': len(removed),
        'changed': sum(trans.values()),
        'transitions': [{'from': a, 'to': b, 'n': n} for (a, b), n in sorted(trans.items(), key=lambda x: -x[1])],
        't0_counts': c0, 't1_counts': c1,
        't0_anon_rate': round(c0.get('exposure', 0) / reach0, 4) if reach0 else None,
        't1_anon_rate': round(c1.get('exposure', 0) / reach1, 4) if reach1 else None,
        't1_anon_wilson': wilson(c1.get('exposure', 0), reach1),
        't0_drift_rate': round(c0.get('no-mcp', 0) / reach0, 4) if reach0 else None,
        't1_drift_rate': round(c1.get('no-mcp', 0) / reach1, 4) if reach1 else None,
        't1_drift_wilson': wilson(c1.get('no-mcp', 0), reach1),
        'scope_note': '端点级 diff 覆盖 b2-b8 共 6423 端点；b1（500 样本历史口径，仅聚合）不在 diff 分母',
    }

def write_out(t0, t1, d, label):
    now = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')
    main = {'title': 'MCP 官方注册表安全暴露面普查 T0→T+7 差分判定', 'generated_utc': now,
            'label': label, 'method': '独立重算（census-t7-delta.py），v1 五分类与 merge-t0.py 同源，b1 聚合例外', **d}
    out = f'results/delta-{label}.json'
    json.dump(main, open(out, 'w'), ensure_ascii=False, indent=1)
    vl = f'results/verdicts-t0-{label}.jsonl'
    with open(vl, 'w') as f:
        for u in sorted(set(t0) | set(t1)):
            rec = {'url': u, 't0_v1': t0.get(u), 't1_v1': t1.get(u),
                   'verdict': 'unchanged' if t0.get(u) == t1.get(u) and u in t0 and u in t1
                              else ('added' if u not in t0 else 'removed' if u not in t1 else 'changed'),
                   'ts_utc': now, 'evidence': 'census-t7-delta.py 重放链 + T0 批文件 sha256 见 MANIFEST'}
            f.write(json.dumps(rec, ensure_ascii=False) + '\n')
    h = hashlib.sha256(open(out, 'rb').read()).hexdigest()
    with open('MANIFEST.sha256', 'a') as m:
        m.write(f'{h}  {out}\n')
    print(f'WROTE {out} + {vl} (manifest +{h[:12]}…)')
    print(json.dumps({k: d[k] for k in ('endpoints_t0', 'endpoints_t1', 'added', 'removed', 'changed')}, ensure_ascii=False))

if __name__ == '__main__':
    t0 = load_t0()
    if '--selftest' in sys.argv:
        # 干跑：以 T0 批文件当 T1 重放 → 期望零 diff（added=removed=changed=0）
        t1files = [x for x in glob.glob('data/census-batch*-20261124.json') if '.sha256' not in x and '150sample' not in x]
        t1files += sorted(glob.glob('shards-b8/b8-shard-01-part*.json'))
        t1 = load_t1(t1files)
        d = diff(t0, t1)
        assert d['added'] == 0 and d['removed'] == 0 and d['changed'] == 0, f'SELFTEST FAIL: {d["added"]}/{d["removed"]}/{d["changed"]}'
        assert d['endpoints_t0'] == 6423 == d['endpoints_t1']
        print('SELFTEST PASS: 零 diff，端点级 6423/6423，管道无自我注入')
    else:
        if '--t1' not in sys.argv:
            raise SystemExit('FAIL: 需要 --t1 <T1明细.json...>（干净拒收，不裸 traceback）')
        argv = sys.argv[1:]
        # 修 2026-12-14 参数序坑：--label 曾被吞进 --t1 路径列表致干净拒收（OPEN-ITEMS #18）
        # 现行规则：--t1 只收其后的非 -- 开头 token；--label 允许出现在任意位置。
        i = argv.index('--t1')
        t1paths = []
        for tok in argv[i + 1:]:
            if tok.startswith('--'):
                break
            t1paths.append(tok)
        label = 't1'
        for j, tok in enumerate(argv):
            if tok == '--label' and j + 1 < len(argv):
                label = argv[j + 1]
        if not t1paths:
            raise SystemExit('FAIL: --t1 后无明细文件（干净拒收，不裸 traceback）')
        t1 = load_t1(t1paths)
        write_out(t0, t1, diff(t0, t1), label)
