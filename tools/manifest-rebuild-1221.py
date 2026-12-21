#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""manifest-rebuild-1221.py — 12-21 周更数据锁重建（单钉纪律：每文件恰一行现行 hash）
用法:
  python3 manifest-rebuild-1221.py --stage1   # 增补提交前：README + delta 工具修复 + windows/newlistings 新钉
  python3 manifest-rebuild-1221.py --stage2   # 周更提交前：257 分片原位更新 + verdicts 新钉（delta 钉由 delta 脚本自追）
stage2 要求 results/verdicts-t0-t22-20261221.jsonl 已存在（delta 已跑）。
"""
import hashlib, sys, os, glob
os.chdir('/home/z/my-project/mcp-registry-census')

def sha(p):
    return hashlib.sha256(open(p, 'rb').read()).hexdigest()

STAGE = sys.argv[1] if len(sys.argv) > 1 else ''
if STAGE == '--stage1':
    REFRESH = ['README.md']  # 注：census-t7-delta.py 历史上未入钉，维持先例不新钉
    APPEND = [
        'windows/newlistings-20261214/urls.txt',
        'windows/newlistings-20261214/probe-results.json',
        'windows/newlistings-20261214/results-batch3.json',
        'windows/newlistings-20261214/判读-20261217.md',
    ]
elif STAGE == '--stage2':
    REFRESH = ['README.md']
    for i in range(2, 9):
        REFRESH += sorted(glob.glob(f'shards/t22full-b{i}-shard-part*.json'))
    APPEND = ['results/verdicts-t0-t22-20261221.jsonl']
else:
    print('USAGE: --stage1 | --stage2'); sys.exit(1)
assert len(REFRESH) == (1 if STAGE == '--stage1' else 258), f'REFRESH count {len(REFRESH)}'

lines = [l.rstrip('\n') for l in open('MANIFEST.sha256') if l.strip()]
pins = {}
for idx, l in enumerate(lines):
    h, f = l.split(maxsplit=1)
    f = f.strip()
    if f in pins:
        print(f'DUP_PRE {f}'); sys.exit(1)
    pins[f] = (idx, h)

changed = 0
for p in REFRESH:
    if not os.path.exists(p):
        print(f'MISSING {p}'); sys.exit(1)
    if p not in pins:
        print(f'NOT_PINNED_YET {p}'); sys.exit(1)
    idx, old = pins[p]
    new = sha(p)
    if new != old:
        lines[idx] = f'{new}  {p}'
        changed += 1

added = 0
for p in APPEND:
    if not os.path.exists(p):
        print(f'MISSING {p}'); sys.exit(1)
    if p in pins:
        idx, old = pins[p]
        lines[idx] = f'{sha(p)}  {p}'
        continue
    lines.append(f'{sha(p)}  {p}')
    added += 1

with open('MANIFEST.sha256', 'w') as f:
    f.write('\n'.join(lines) + '\n')

seen = {}
for l in lines:
    h, fp = l.split(maxsplit=1)
    fp = fp.strip()
    if fp in seen:
        print(f'DUP_POST {fp}'); sys.exit(1)
    seen[fp] = h
print(f'STAGE_OK {STAGE} total={len(lines)} changed_inplace={changed} appended={added}')
