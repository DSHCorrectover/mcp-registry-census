#!/usr/bin/env python3
# census probe T1 (2026-07-28 baseline)：双探针 + 5 新维度
# 方法学：每端点良性只读探测（tools/list 无注入），12s 超时，零写操作
# 维度：A1 旧握手可用性 / A2 新式无握手兼容 / B SEP-2243 header-body 不一致拒否
#       / C server/discover 支持 / D 旧式 initialize 响应内扩展采用
# 分片前台跑防504；判定 verified-only（status==200 且可解析才算支持）
import json, sys, time, concurrent.futures as cf, urllib.request, urllib.error

UA_H = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream"}
NEW_H = {"MCP-Protocol-Version": "2026-07-28", "Mcp-Method": "tools/list", "Mcp-Name": "tools_list", **UA_H}
OLD_INIT = {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-11-25", "capabilities": {}, "clientInfo": {"name": "mcp-session-audit", "version": "0.3"}}}
META = {"_meta": {"io.modelcontextprotocol/clientInfo": {"name": "mcp-session-audit", "version": "0.3"}}}

def post(url, body, headers):
    req = urllib.request.Request(url, method="POST", data=json.dumps(body).encode(), headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=8) as res:
            return res.status, res.read(65536).decode("utf-8", "replace"), dict(res.headers)
    except urllib.error.HTTPError as e:
        return e.code, (e.read(4096) if hasattr(e, 'read') else b'').decode("utf-8", "replace"), dict(e.headers or {})
    except Exception as e:
        return 0, "ERR:" + type(e).__name__, {}

def jparse(body):
    try:
        return json.loads(body.split('\ndata:')[0] if body.startswith('event:') else body)
    except Exception:
        return None

def probe(url):
    r = {"url": url, "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    # A1: 旧式 initialize（2025-11-25 握手）
    st, body, h = post(url, OLD_INIT, UA_H)
    j = jparse(body)
    r["a1_legacy_init"] = "ok" if (st == 200 and j and (j.get("result") or {}).get("serverInfo")) else (f"http-{st}" if st else body[:20])
    # D: 旧式响应内的扩展采用
    caps = ((j or {}).get("result") or {}).get("capabilities") or {}
    r["d_extensions"] = sorted(caps.get("extensions", {}).keys()) if isinstance(caps.get("extensions"), dict) else []
    r["d_tasks_legacy"] = "tasks" in caps
    # A2: 新式无握手 tools/list（SEP-2567/2243 形态）
    st2, body2, _ = post(url, {**{"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}}, **META}, NEW_H)
    j2 = jparse(body2)
    r["a2_stateless"] = "ok" if (st2 == 200 and j2 and ("result" in j2)) else (f"http-{st2}" if st2 else body2[:20])
    r["v_new_exposure"] = ("exposure" if (st2 == 200 and "result" in (j2 or {})) else "not-new-compatible") if st2 else "unreachable"
    # B: SEP-2243 合规（header 与 body 不一致应拒）
    bad_h = {**UA_H, "MCP-Protocol-Version": "2026-07-28", "Mcp-Method": "resources/list", "Mcp-Name": "resources_list"}
    st3, _, _ = post(url, {**{"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}}, **META}, bad_h)
    r["b_sep2243"] = ("reject-mismatch" if 400 <= st3 < 500 else ("accept-mismatch" if st3 == 200 else f"http-{st3}")) if st2 == 200 else "n/a"
    # C: server/discover（SEP-2575）
    st4, body4, _ = post(url, {"jsonrpc": "2.0", "id": 1, "method": "server/discover", "params": {}}, NEW_H)
    j4 = jparse(body4)
    r["c_discover"] = "ok" if (st4 == 200 and j4 and "result" in j4) else (f"http-{st4}" if st4 else "err")
    return r

def main():
    import os
    os.makedirs("shards-t1", exist_ok=True)
    urls = open(sys.argv[2]).read().split()
    per = int(sys.argv[3]) if len(sys.argv) > 3 else 50
    shards = [urls[i:i+per] for i in range(0, len(urls), per)]
    allout = []
    with cf.ThreadPoolExecutor(16) as ex:
        for si, chunk in enumerate(shards, 1):
            out = []
            for r in ex.map(probe, chunk):
                out.append(r); allout.append(r)
            json.dump({"shard": si, "baseline": "2026-07-28", "results": out}, open(f"shards-t1/shard-{si:03d}.json", "w"), ensure_ascii=False, indent=1)
            print(f"shard {si} n={len(out)} done", flush=True)
    from collections import Counter
    agg = {k: dict(Counter(("ok" if r[k]=="ok" else "not-ok") if k=="a1_legacy_init" else r[k] for r in allout)) for k in ("a1_legacy_init","a2_stateless","b_sep2243","c_discover")}
    json.dump({"baseline":"2026-07-28","n":len(allout),"agg":agg,"results":allout}, open("t1-summary.json","w"), ensure_ascii=False, indent=1)
    print("ALL DONE", json.dumps({"n": len(allout), "agg": agg})[:500], flush=True)
    payload = json.dumps({"shard": shard, "baseline": "2026-07-28", "method": "benign read-only triple probe (legacy init / stateless tools-list / header-mismatch / discover); no injection", "results": out}, ensure_ascii=False, indent=1)
    open(f"shards-t1/shard-{shard:03d}.json", "w").write(payload)
    agg = {}
    for r in out:
        for k in ("a1_legacy_init", "a2_stateless", "b_sep2243", "c_discover"):
            v = r[k] if k != "a1_legacy_init" else ("ok" if r[k] == "ok" else "not-ok")
            agg.setdefault(k, {}).setdefault(v, 0)
            agg[k][v] += 1
    print(json.dumps({"shard": shard, "n": len(out), "agg": agg})[:600])

if __name__ == "__main__":
    main()
