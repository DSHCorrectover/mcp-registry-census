#!/bin/bash
set -uo pipefail
cd /home/z/my-project/mcp-registry-census
for b in b2 b3 b4 b5 b6 b7; do
  python3 tools/b4runner-x32.py 7200 endpoints-t22full-$b.txt t22full-$b-shard
done
python3 tools/census-t7-delta.py --t1 shards/t22full-b*-shard-part*.json --label t22-20261208 || echo DELTA_FAIL
echo CHAIN_DONE
