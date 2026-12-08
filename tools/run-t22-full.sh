#!/bin/bash
# T+22 全量判定（2026-12-04）：endpoints-T22 清单 → 五分类判定 shards
# CI-HARDENING 铁律：set -euo pipefail + 产物断言；零注入方法学不变
set -euo pipefail
cd "$(dirname "$0")/.."
EP=endpoints-T22-20261204.txt
test -s "$EP" || { echo "NO ENDPOINT LIST"; exit 1; }
mkdir -p shards
python3 tools/b4runner.py 14400 "$EP" "t22-shard-01" 2>&1 | tee /tmp/t22-run.log
N=$(ls shards/t22-shard-01-part*.json 2>/dev/null | wc -l)
test "$N" -gt 0 || { echo "NO ARTIFACTS"; exit 1; }
echo "ARTIFACT_ASSERT=PASS parts=$N"
