#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""spotcheck-dossier.py — Spot Check 判定卷宗生成器（管道一交付自动化关键件）

输入：判定结果 JSON（census v1 五分类 schema 或任意含 summary/results 的文件）
输出：8 页成品 PDF 判定卷宗（A4）

用法:
  python3 tools/spotcheck-dossier.py --in results/t22-delta-20261204.json \
      --client "ACME Corp" --scope "65 newly-discovered MCP endpoints" \
      --out out/dossier-ACME-20261208.pdf [--sample]

页面结构（8 页目标）:
  P1 封面（卷宗号/客户/范围/输入数据 SHA-256）
  P2 执行摘要（判定分布表+头条发现）
  P3 方法论（v1 五分类/零注入/数据锁）
  P4 发现（漂移对比+高风险类别点名）
  P5-6 端点级明细（分页表格）
  P7 证据与重放指令（SHA-256/MANIFEST/复现命令）
  P8 边界与诚实声明+商务条款锚

红线：本脚本只做呈现，不做任何判定；判定一律来自上游 JSON（零注入方法学）。
"""
import argparse, hashlib, json, datetime, os, sys, html

def esc(s):
    return html.escape(str(s), quote=True)

from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib import colors
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import (BaseDocTemplate, PageTemplate, Frame, Paragraph,
                                Spacer, Table, TableStyle, PageBreak, KeepTogether)

# ---------- fonts ----------
FONT_DIR = "/usr/share/fonts/truetype"
pdfmetrics.registerFont(TTFont("CJK", f"{FONT_DIR}/lxgw-wenkai/LXGWWenKai-Regular.ttf"))
pdfmetrics.registerFont(TTFont("CJKB", f"{FONT_DIR}/lxgw-wenkai/LXGWWenKai-Medium.ttf"))
pdfmetrics.registerFont(TTFont("MONO", f"{FONT_DIR}/chinese/SarasaMonoSC-Regular.ttf"))

INK = colors.HexColor("#1a1a2e")
ACCENT = colors.HexColor("#c0392b")
MUTE = colors.HexColor("#6b7280")
LINE = colors.HexColor("#d1d5db")
BAND = colors.HexColor("#f3f4f6")

S = {
    "h1": ParagraphStyle("h1", fontName="CJKB", fontSize=22, leading=30, textColor=INK),
    "h2": ParagraphStyle("h2", fontName="CJKB", fontSize=14, leading=20, textColor=INK, spaceBefore=14, spaceAfter=6),
    "body": ParagraphStyle("body", fontName="CJK", fontSize=9.5, leading=15, textColor=INK),
    "small": ParagraphStyle("small", fontName="CJK", fontSize=8, leading=12, textColor=MUTE),
    "mono": ParagraphStyle("mono", fontName="MONO", fontSize=7.5, leading=11, textColor=INK),
    "cover_t": ParagraphStyle("cover_t", fontName="CJKB", fontSize=26, leading=36, textColor=INK),
}

VERDICT_ZH = {
    "proper-auth-challenge": ("规范鉴权", "端点返回规范鉴权挑战，暴露面受控"),
    "exposure": ("暴露", "端点在无有效鉴权下响应工具/资源枚举——需人工复核优先级最高"),
    "no-mcp": ("非 MCP", "该路径未检测到 MCP 协议行为"),
    "blocked-403": ("阻断(403)", "请求被 403 拒绝——可能是防护或误配置"),
    "unreachable": ("不可达", "探测时端点不可达（下线/网络/地域限制）"),
    "ambiguous": ("歧义", "响应含混，需人工复核"),
}

def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()

def table_style(header=False):
    st = [("FONTNAME", (0, 0), (-1, -1), "CJK"), ("FONTSIZE", (0, 0), (-1, -1), 8.5),
          ("TEXTCOLOR", (0, 0), (-1, -1), INK), ("GRID", (0, 0), (-1, -1), 0.4, LINE),
          ("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("TOPPADDING", (0, 0), (-1, -1), 3),
          ("BOTTOMPADDING", (0, 0), (-1, -1), 3), ("LEFTPADDING", (0, 0), (-1, -1), 5)]
    if header:
        st += [("BACKGROUND", (0, 0), (-1, 0), INK), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
               ("FONTNAME", (0, 0), (-1, 0), "CJKB")]
    return TableStyle(st)

def dist_table(summary):
    rows = [["判定", "说明", "数量", "占比"]]
    total = summary.get("total") or sum(summary.get("verdicts", {}).values()) or 1
    for k, n in sorted(summary.get("verdicts", {}).items(), key=lambda kv: -kv[1]):
        zh, _ = VERDICT_ZH.get(k, (k, ""))
        rows.append([k, zh, str(n), "%.1f%%" % (100.0 * n / total)])
    rows.append(["合计", "", str(total), "100%"])
    t = Table(rows, colWidths=[42*mm, 62*mm, 18*mm, 20*mm])
    t.setStyle(table_style(True))
    return t

def detail_flow(results, max_rows=140):
    flow = []
    rows = [["#", "端点", "判定", "HTTP"]]
    for i, r in enumerate(results[:max_rows], 1):
        rows.append([str(i), Paragraph(r["url"], ParagraphStyle("u", fontName="MONO", fontSize=6.4, leading=8.5)), r.get("v1", "?"), str(r.get("status", ""))])
    t = Table(rows, colWidths=[10*mm, 104*mm, 26*mm, 12*mm], repeatRows=1)
    ts = table_style(True)
    t.setStyle(ts)
    flow.append(t)
    if len(results) > max_rows:
        flow.append(Spacer(1, 4))
        flow.append(Paragraph("（明细共 %d 条，卷宗展示前 %d 条；全量明细见随附 JSON，SHA-256 见证据页）" % (len(results), max_rows), S["small"]))
    return flow

def build(data, client, scope, out, sample=False, meta=None):
    meta = meta or {}
    now = datetime.datetime.now()
    dossier_id = data.get("dossier_id") or ("SC-%s-%s" % (now.strftime("%Y%m%d"), hashlib.sha256(out.encode()).hexdigest()[:6].upper()))
    results = data.get("results", [])
    summary = data.get("summary", {})
    evidence = data.get("evidence", {})

    story = []
    # ---- P1 cover ----
    story.append(Spacer(1, 50*mm))
    story.append(Paragraph("Agent 端点安全 Spot Check", S["cover_t"]))
    story.append(Paragraph("判定卷宗 · Verdict Dossier", ParagraphStyle("c2", fontName="CJK", fontSize=13, leading=20, textColor=MUTE)))
    story.append(Spacer(1, 12*mm))
    cov = [["卷宗号", dossier_id], ["客户", client], ["判定范围", scope],
           ["卷宗日期", now.strftime("%Y-%m-%d")],
           ["输入数据 SHA-256", Paragraph(meta.get("input_sha256") or "—", S["mono"])],
           ["方法学版本", "v1 五分类 · 零注入 · SHA-256 数据锁"]]
    t = Table(cov, colWidths=[38*mm, 104*mm])
    t.setStyle(TableStyle([("FONTNAME", (0, 0), (0, -1), "CJKB"), ("FONTNAME", (1, 0), (1, -1), "CJK"),
                           ("FONTSIZE", (0, 0), (-1, -1), 9), ("TEXTCOLOR", (0, 0), (-1, -1), INK),
                           ("LINEBELOW", (0, 0), (-1, -2), 0.4, LINE), ("TOPPADDING", (0, 0), (-1, -1), 6),
                           ("BOTTOMPADDING", (0, 0), (-1, -1), 6), ("VALIGN", (0, 0), (-1, -1), "MIDDLE")]))
    story.append(t)
    story.append(Spacer(1, 8*mm))
    story.append(Paragraph("独立判定方：Correctover — AI Agent 行为的独立可核验判定数据", S["body"]))
    story.append(Paragraph("本卷宗所有判定均产自预注册流水线，输入数据哈希锁定，第三方可在不依赖我方系统的情况下重放验证。", S["small"]))

    # ---- P2 executive summary ----
    story.append(PageBreak())
    story.append(Paragraph("1. 执行摘要", S["h1"]))
    story.append(Spacer(1, 4*mm))
    n_total = summary.get("total") or len(results)
    expo = summary.get("verdicts", {}).get("exposure", 0)
    story.append(Paragraph("本次 Spot Check 覆盖 <b>%s</b>（共 %d 个端点）。判定分布如下："
                           % (scope, n_total), S["body"]))
    story.append(Spacer(1, 3*mm))
    story.append(dist_table(summary))
    story.append(Spacer(1, 5*mm))
    headline = []
    if expo:
        headline.append("<b>暴露类端点 %d 个（%.1f%%）</b>——在无有效鉴权情况下响应了工具或资源枚举，建议逐条复核优先处置。"
                        % (expo, 100.0 * expo / max(n_total, 1)))
    blocked = summary.get("verdicts", {}).get("blocked-403", 0)
    if blocked:
        headline.append("阻断类 %d 个：403 拒绝可能来自防护，也可能来自误配置（如拒绝合法客户端），建议抽样核验。" % blocked)
    story.extend([Paragraph(h, S["body"]) for h in headline] or [Paragraph("未发现暴露类端点。", S["body"])])

    # ---- P3 methodology ----
    story.append(PageBreak())
    story.append(Paragraph("2. 方法论", S["h1"]))
    story.append(Spacer(1, 4*mm))
    for p in [
        "<b>判定流水线（V1-V4）</b>：V1 端点发现（注册表全量+增量差分）→ V2 五分类判定（proper-auth-challenge / exposure / no-mcp / blocked-403 / unreachable，预注册 schema）→ V3 漂移对比（与基线快照逐端点 diff）→ V4 证据冻结（SHA-256 数据锁+可重放指令）。",
        "<b>零注入方法学</b>：判定器不注入任何 payload、不做任何攻击性动作，仅以常规客户端请求观测响应行为。所有结论可由第三方以相同只读方式重放。",
        "<b>分子分母纪律</b>：所有比例的分子分母独立重算，不采用估算值；无判定字段的记录按废记录拒收，不入分母。",
        "<b>数据锁</b>：判定所用全部输入与产物均以 SHA-256 固定于 MANIFEST，任何事后改动都会导致校验失败——这是「判定不可被悄然改写」的机器保证。",
    ]:
        story.append(Paragraph(p, S["body"])); story.append(Spacer(1, 2.5*mm))

    # ---- P4 findings ----
    story.append(PageBreak())
    story.append(Paragraph("3. 发现与漂移", S["h1"]))
    story.append(Spacer(1, 4*mm))
    drift = data.get("drift")
    if drift:
        story.append(Paragraph("与基线（T0）同面板逐端点对比：总数 %d，判定变化 <b>%d（%.1f%%）</b>，新增 %d、下线 %d。漂移本身即结论——注册表不是静态清单，一次性扫描不构成持续安全声明。"
                               % (drift.get("endpoints_t1", 0), drift.get("changed", 0),
                                  100.0 * drift.get("changed", 0) / max(drift.get("endpoints_t1", 1), 1),
                                  drift.get("added", 0), drift.get("removed", 0)), S["body"]))
        story.append(Spacer(1, 3*mm))
    hi = [r for r in results if r.get("v1") == "exposure"][:12]
    if hi:
        story.append(Paragraph("3.1 暴露类抽样（前 %d 条）" % len(hi), S["h2"]))
        rows = [["端点", "HTTP", "说明"]]
        for r in hi:
            rows.append([Paragraph(r["url"], ParagraphStyle("u2", fontName="MONO", fontSize=6.4, leading=8.5)),
                         str(r.get("status", "")), VERDICT_ZH["exposure"][1]])
        t = Table(rows, colWidths=[98*mm, 12*mm, 42*mm])
        t.setStyle(table_style(True)); story.append(t)
    else:
        story.append(Paragraph("本次范围内无暴露类端点；仅代表探测时点状态，不构成持续保证。", S["body"]))

    # ---- P5-6 detail ----
    story.append(PageBreak())
    story.append(Paragraph("4. 端点级判定明细", S["h1"]))
    story.append(Spacer(1, 3*mm))
    story.extend(detail_flow(results))

    # ---- P7 evidence ----
    story.append(PageBreak())
    story.append(Paragraph("5. 证据与重放指令", S["h1"]))
    story.append(Spacer(1, 4*mm))
    for line in [
        "本卷宗的全部输入与产物以 SHA-256 固定。第三方重放步骤（不依赖我方系统）：",
        "① 取随附判定 JSON，核对其 SHA-256 与本页所列一致；",
        "② 用相同只读请求逐端点重放，比对五分类判定；",
        "③ 差异端点以响应头/状态码原文为准仲裁。",
    ]:
        story.append(Paragraph(line, S["body"])); story.append(Spacer(1, 2*mm))
    ev_rows = [["工件", "SHA-256"]]
    if meta.get("input_sha256"):
        ev_rows.append([Paragraph("判定输入 JSON", S["body"]), Paragraph(meta["input_sha256"], S["mono"])])
    for k, v in sorted(evidence.items()):
        ev_rows.append([Paragraph(str(k), S["body"]), Paragraph(str(v), S["mono"])])
    if len(ev_rows) > 1:
        t = Table(ev_rows, colWidths=[52*mm, 100*mm])
        t.setStyle(table_style(True)); story.append(t)

    # ---- P8 limits + commercial ----
    story.append(PageBreak())
    story.append(Paragraph("6. 边界与诚实声明", S["h1"]))
    story.append(Spacer(1, 4*mm))
    for line in [
        "本卷宗反映<b>探测时点</b>状态，不构成对任何时点之后安全状态的保证；端点行为随时可能变化。",
        "判定器仅观测公开可达行为，不触达需凭证的内部面；未验证鉴权逻辑强度，只验证「是否要求鉴权」。",
        "blocked-403 / unreachable 两类存在天然歧义（防护 vs 误配置 / 下线 vs 地域限制），如需裁定请申请人工复核件。",
        "本卷宗不包含、不推断、不披露任何漏洞利用细节；如发现可利用问题，将按协调披露流程另行处理。",
    ]:
        story.append(Paragraph("• " + line, S["body"])); story.append(Spacer(1, 2.5*mm))
    story.append(Spacer(1, 6*mm))
    story.append(Paragraph("7. 商务条款锚", S["h2"]))
    for line in [
        "结算：Payoneer（invoice 结算，3-7 个工作日到账）；交付物=本 PDF+随附判定 JSON+重放指令包。",
        "复核窗口：交付后 14 日内可对任意判定条目申请一次免费复核（重放仲裁）。",
        "后续订阅：月度差分报告+API 访问（限公司主体设立后启动）。",
    ]:
        story.append(Paragraph("• " + line, S["body"])); story.append(Spacer(1, 2.5*mm))
    story.append(Spacer(1, 8*mm))
    story.append(Paragraph("Correctover | 判定：Correctover 独立判定流水线 | 本页及全卷不含价格数字（价格仅进 1:1 成交邮件）", S["small"]))

    # ---------- page furniture ----------
    def on_page(canv, doc):
        canv.saveState()
        canv.setFont("CJKB", 7.5); canv.setFillColor(MUTE)
        canv.drawString(18*mm, 285*mm, "Correctover · Spot Check 判定卷宗 %s" % dossier_id)
        if sample:
            canv.setFont("CJKB", 34); canv.setFillColor(colors.Color(0.75, 0.75, 0.78, alpha=0.16))
            canv.rotate(24); canv.drawString(30*mm, 110*mm, "SAMPLE 演示样张"); canv.rotate(-24)
        canv.setStrokeColor(LINE); canv.setLineWidth(0.5)
        canv.line(18*mm, 14*mm, 192*mm, 14*mm)
        canv.setFont("CJK", 7.5); canv.setFillColor(MUTE)
        canv.drawString(18*mm, 9.5*mm, "独立可核验判定 · 输入数据 SHA-256 锁定 · 第三方可重放")
        canv.drawRightString(192*mm, 9.5*mm, "第 %d 页" % doc.page)
        canv.restoreState()

    doc = BaseDocTemplate(out, pagesize=A4,
                          leftMargin=18*mm, rightMargin=18*mm, topMargin=20*mm, bottomMargin=18*mm,
                          title="Spot Check Verdict Dossier %s" % dossier_id, author="Correctover")
    doc.addPageTemplates([PageTemplate(id="main", frames=[Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, id="f")], onPage=on_page)])
    doc.build(story)
    return out

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--in", dest="input", required=True)
    ap.add_argument("--client", required=True)
    ap.add_argument("--scope", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--sample", action="store_true")
    a = ap.parse_args()
    data = json.load(open(a.input))
    meta = {"input_sha256": sha256_file(a.input)}
    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    out = build(data, a.client, a.scope, a.out, sample=a.sample, meta=meta)
    print("DOSSIER_OK %s sha256=%s" % (out, sha256_file(out)))
