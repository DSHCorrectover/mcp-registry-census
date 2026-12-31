# mcp-registry-census — MCP 官方 Registry 全量安全普查 T0 快照（确权 v1.0）

<p align="center"><img src="assets/social-preview.png" alt="Correctover — independently verifiable verdict data for AI agent actions" width="720"></p>

## The gap this repository addresses

Your existing MCP / agent control plane already handles authentication and policy. What is still missing: **proof that a specific tool call stayed within the authorization that was actually granted**, and that a third party can re-verify that decision offline without trusting any console. This repository provides one concrete, reproducible piece of that evidence layer.

→ [**First-customer pilot — request via issue**](https://github.com/DSHCorrectover/correctover-scan/issues/new?template=pilot-request.yml) · [Pilot spec](https://github.com/DSHCorrectover/agent-audit/blob/main/PILOT.md) · [Engagement details](https://dshcorrectover.github.io/correctover-recovery-admission/services.html)



> Notes, vectors, and replay scripts for our upstream verification work are collected at [correctover-api.pages.dev/battlefield](https://correctover-api.pages.dev/battlefield)

**Correctover = AI Reliability** | 确权主体：王桂桂（Guigui Wang）| T0: 2026-11-24

官方 MCP registry（registry.modelcontextprotocol.io）声明 20,000 server 中实际探得 **6,923 可达端点**，八批次全量普查：

| 指标 | 值 | Wilson 95% CI |
|---|---|---|
| 匿名可握手/可达 | **36.5%**（1,313/3,602） | [34.9%, 38.0%] |
| 声明漂移（非MCP却声明MCP）/可达 | **12.9%**（465/3,602） | [11.9%, 14.0%] |
| 认证健全/可达 | 50.6% | — |
| blocked-403 / unreachable | 1,289 / 1,936 | 单列不入分母 |

**分层**：前段托管 35.0% ｜ 自部署 21.8% ｜ 后段 **44.6%**（最新批 b8 单批 **60.2%**——新增供给安全基线更低）
**T+7 差分**：2026-12-01 复测（本仓为 T0 基线；后段修复>前段=生态自修正，持平=修复跟不上新增）

## 引用

**DOI: [10.5281/zenodo.24496532](https://doi.org/10.5281/zenodo.24496532)**（Zenodo, CC0）· Wang, Guigui (2026). *MCP Registry Security Census T0 (2026-11-24): 6,923 endpoints, full-coverage exposure survey.*

## 可复现（Reproduce）

```bash
# 1. 环境自检（CI 同款）：数据锁 + 汇总重算对账
python3 tools/verify.py

# 2. 全量 T0 汇总重算（独立重算分子分母，不信任何中间 summary）
python3 tools/merge-t0.py

# 3. 趋势图重绘
python3 tools/trend-charts.py
```

探针实现：`tools/census_probe_py.py`（V1 首触分类 / V2 Session-Id 主体绑定 / V4 RFC 9728 元数据位；403 域名级≥80% 判 platform-firewall）。

## 目录

- `data/` 六批完整卷宗（b2-b7 各 n=1000）+ b1 150 样本 legacy 版
- `shards-b8/` b8 逐片原始数据（n=423）
- `results/` T0 汇总 + 趋势图 + 方法学 README-census-v1.0.md
- `tools/` 探针 + runner + 合并/对账/绘图脚本

## 口径

- b1 为 500 样本版历史已验收口径（34.57%/漂移 10.86%），legacy 150 版在 data/，完整归档补齐前 metadata 标注
- 分批计数经独立脚本七重对账（含 Wilson 双实现一致、分批和=6923）
- License：数据 CC0-1.0，代码 MIT

## T22 weekly snapshot — 2026-12-04 (T0+10d)

Weekly census update per the 2026-11-24 government registration commitment (update cycle: weekly).

- `results/t22-fund-static-20261204.json` + `fund-static-full-20261204.jsonl`: full static sweep of 1,193 MCP packages (npm/PyPI), 791 with funding-capability fingerprints, 729 of those with auth-secret references. Full per-package detail preserved; zero estimation.
- `results/t22-delta-20261204.json` + `endpoints-T22-20261204.txt` + `shards/t22-shard-01-part*.json`: endpoint delta of 65 newly-discovered MCP endpoints, all judged with the unchanged v1 five-class schema (66 rows incl. one retry), zero-injection methodology unchanged.
- `tools/run-t22-full.sh`, `tools/pilot-t22-static.py`, `tools/fund-static-full.py`: reproducible pipeline for the above (CI-HARDENING compliant: `set -euo pipefail`, artifact assertions).

Honest status note: the T+7 (2026-12-01) full endpoint re-judgment diff was planned but not completed (tool `census-t7-delta.py` exists; artifacts were not produced). The full 6,423-endpoint re-judgment is scheduled in the next weekly window; this T22 snapshot does not claim full-universe re-coverage.

All new artifacts are SHA-256 pinned in `MANIFEST.sha256`. `verify.py` ALL PASS.

## T22 full endpoint re-judgment — 2026-12-08 (T0+14d)

Full-universe delta completed today (closes the honest gap noted above):
- 6,423 endpoints (b2-b8, endpoint-level; b1 aggregate exception per methodology) re-judged with the unchanged v1 five-class schema, zero-injection methodology unchanged.
- `results/delta-t22-20261208.json` + `results/verdicts-t0-t22-20261208.jsonl`: 1,398 verdict changes vs T0 (21.8% over 14 days); added=0, removed=0 (same-universe panel).
- Shards: `shards/t22full-b{2..8}-shard-part*.json` (257 parts, 25 endpoints each), reproducible via `tools/b4runner-x32.py` (32-thread b4runner variant) and `tools/t22full-chain.sh`.
- All artifacts SHA-256 pinned in MANIFEST.sha256; verify.py ALL PASS.

## T1 protocol-migration slice — 2026-12-16 (2026-07-28 baseline)

First migration slice against the **2026-07-28 final spec** (SEP-2575/2567/2243): 600 endpoints sampled from the 6,417-endpoint pool (fixed seed 20261216, sample file published), three benign read-only probes per endpoint, no injection.

- Five new dimensions: legacy-handshake availability, stateless compatibility, SEP-2243 header/body-mismatch rejection, `server/discover` support, extension adoption (Tasks/MCP Apps).
- Headline slices: legacy-handshake ok 119/600 (19.8%); 2026-07-28 stateless compatible 53/600 (8.8%); both 52; neither 480 (80%).
- **SEP-2243 finding**: among the 53 new-capable endpoints, 67 rows replayed with mismatched header/body accepted the request vs 4 correctly rejecting — a directly observable spec-compliance gap.
- Artifacts: `t1-summary.json` (SHA-256 cd363c57…, see `t1-SHA256.txt`), `shards-t1/` per-shard raws, `tools/census_probe_t1.py`. DOI-pinned snapshot: **10.5281/zenodo.25270487** (CC-BY-4.0, companion to T0 DOI 10.5281/zenodo.24496532).
- All artifacts SHA-256 pinned in `MANIFEST.sha256`.

**Compliance-measurement note (not vulnerability disclosure)**: the SEP-2243 mismatch-acceptance observation is a spec-conformance measurement of publicly reachable endpoints, reported in aggregate; no attack path, no exploit, no CVE. Endpoint-level rows are published under the same T0 exposure-surface precedent (zero-auth funding-tool census). Operators who wish a re-check or removal of their endpoint from future batches may contact wangguigui@correctover.com — good-faith corrections are welcomed and documented.

Honest boundary: 600/6,417 = 9.4% slice (published sample, fixed seed) — a migration snapshot, not a full-universe re-judgment.

## T2 independent replication slice — seed 20261217

Second independent 600-endpoint slice (43/600 overlap with T1), identical method. **Replicates the T1 finding**: SEP-2243 mismatch accepted by 73 of 77 new-capable endpoints (T1: 67/71); migration slices stable (legacy 21.0%, stateless 9.0%). DOI: **10.5281/zenodo.25273314**. Summary SHA-256 00697c3f…, all artifacts in `MANIFEST.sha256`.

## New-listings window audit — 2026-12-14 window (published 2026-12-17)

Supplementary time-series track ("new active surface vs legacy surface"), folded into the 2026-12-21 weekly update as scheduled material: full population of registry rows with `updated_since=2026-12-14` (100 rows via cursor pagination; 54 unique remote HTTP endpoints after dedup — zero sampling, zero omission; the wider 12-07 window measured only 56, so the recent active surface is itself small). Method: one benign `initialize` per endpoint, zero injection; probe script public at mcp-session-audit@76c9162.

- Full-population verdicts (n=54): anonymous handshake success 19 (35.2%) | auth required 32 (59.3%) | `Mcp-Session-Id` returned 5 (9.3%) | timeout/connection error 3 (5.6%).
- Honest boundaries: 401 here = "auth layer present" (compliance-side), a different dimension from the T0 census "17.1% no-auth-layer" exposure metric — not to be conflated; `updated_since` covers update activity (incl. version bumps), not only new listings; batch1 (10 endpoints) raw rows were overwritten by a later batch — its 7 OK / 0 SID / 3 auth counts survive from the run's stdout summary only (archive discipline: run-id'd raw dumps before overwrite, fixed since); endpoint state drifts (probed 2026-12-17 16:2x CST).
- Artifacts: `windows/newlistings-20261214/` (urls.txt anchor list, batch2/batch3 raw rows, 判读 record). Panel-independent: this track does not alter the fixed 6,423-endpoint T0 panel (added=removed=0 discipline).

## T22 full endpoint re-judgment — 2026-12-21 (T0+27d, weekly)

Third consecutive weekly full-universe re-judgment (registration 202611240000004, update cycle: weekly):

- 6,423 endpoints (b2-b8) re-probed, unchanged v1 five-class schema, zero-injection methodology (one benign initialize per endpoint); 257 shards re-probed in parallel batch runners, panel fixed → added=0, removed=0.
- Delta vs T0 = **1,572 verdict changes (24.5% over 27 days)**. Weekly series: 12-08 1,398/14d (21.8%) → 12-14 1,445/20d (22.5%) → 12-21 1,572/27d (24.5%).
- Reach face: unreachable 1,936 → 1,134 (dominant transition unreachable→blocked-403, n=877); exposure 1,173 → 1,217, anon rate 36.7% → **37.8%** (Wilson 95% CI [36.2%, 39.5%]); drift (no-mcp) rate 13.2% → **12.7%**.
- Artifacts: `results/delta-t22-20261221.json` + `results/verdicts-t0-t22-20261221.jsonl`; prior weekly verdict files stay frozen (time-series per-week snapshots); data-lock re-pinned via `tools/manifest-rebuild-1221.py` (single latest pin per file).

---

**Want an independent verdict on your agent's actions?** [Open an Audit Request](https://github.com/DSHCorrectover/agent-audit-hub/issues/new?template=audit-request.yml) or a [Data Request](https://github.com/DSHCorrectover/agent-audit-hub/issues/new?template=data-request.yml) — offline-replayable evidence packs, no opinions. First-time audit requests are free while the registry is in beta.

## Commercial licensing

This repo carries the weekly-updated public snapshot. Exclusive snapshot licenses, the full 42,163-server survey supply, the 229,827-vector ECR verdict library, and DOI-anchored divergence baselines (Ed25511/PQC) are available under commercial terms: [Buy Sheet](https://correctover.pages.dev/buy-sheet).
