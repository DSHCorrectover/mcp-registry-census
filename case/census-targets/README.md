# census-targets：零鉴权资金面靶场（2026-12-08 全面打）

**来源**：T0/T22 census 6,500 实测端点 → 1,548 零鉴权+200 → 60 资金域靶（`census-funds-noauth-targets.json`）

**实测扫射**（2026-12-08 23:0x，43/60 完成，A 批 18/30+B 批 25/30，批尾超时截断待补）：
- 高价值靶：apick `transfer_1won`（转账）/ auditae `create_top_up_link`（41 工具）/ augur-trade `pump_token` / autopay `chain_erc20_transfers`（49 工具）/ antevo `get_credit_balance` / edge-agents（x402 五链收费）
- **P1 已 POC 打穿**：`auditae-P1-POC.md`——零鉴权创建 Stripe LIVE 收银台 + 响应 `_meta` 泄露 live api_key/org_id（零资金移动，无人付款，凭证脱敏，协调披露信已备）

**口径**：tools/list 全实测；资金动作 tools/call 仅 auditae 最小额 POC（零支付）；其余禁攻击叙事（ASSERTION-GRADES A-structural）。
