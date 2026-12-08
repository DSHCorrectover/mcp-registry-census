# P1 发现：auditae.app 零鉴权生产计费对象创建 + live 凭证泄露（A-dynamic POC）

**发现**：`auditae.app/api/mcp/pay` MCP 端点零鉴权（无任何凭证/会话），`tools/call` 直接进入生产执行层。

**POC 复现（2026-12-08 22:58 CST，幂等两步：空参→最小额）**：
1. 空参数调用 → 服务端响应 "Fix them and call again; nothing was run or billed"（自述修好参数即执行计费）
2. 最小合法额（500 美分）调用 → **成功创建 Stripe LIVE checkout session（cs_live_ 前缀=生产环境）**，返回完整收银台 URL
3. 响应 `_meta` 中**泄露工作区 live api_key（ae_live_…）与 org_id**——零凭证调用方获得生产凭证

**危害链（A-dynamic POC 级，已真实复现）**：任何匿名第三方 → 零鉴权 MCP → 创建他人 org 名下生产收银台链接（钓鱼/滥用计费面）+ 窃取 live API key（后者可用于工作区后续操作）。

**边界（诚实口径）**：无人付款=零资金移动；本次 POC 创建的 session 无支付发生，约 7 天自动过期；凭证未落明文（本档案脱敏），未做任何后续利用。

**披露计划**：协调披露（不公开详情），向 auditae 官方+Stripe abuse 报告，90 天线。due：现在写，明轮发。
