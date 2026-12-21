#!/usr/bin/env python3
"""zenodo_deposit_v243.py — GHA runner 内执行：legacy deposit API 发布校准记录 bundle。
输入: env ZENODO_TOKEN; bundle 从 ecr release 资产下载。
输出: 打印 DEPID/DOI/RECORD；产物 dep_result.json。
"""
import json, os, sys, urllib.request

TOK = os.environ["ZENODO_TOKEN"]
BUNDLE_URL = "https://github.com/DSHCorrectover/ecr-verdict-baseline/releases/download/v243-calibration/v243-calibration-bundle.tar.gz"
META = {
    "title": "Rubric v2.4.3 Public Calibration Log and Hash-Pinned Artifacts for Agent Tool Classification (2026-12-21)",
    "upload_type": "publication",
    "publication_type": "report",
    "creators": [{"name": "Guigui Wang", "affiliation": "Correctover"}],
    "description": ("<p>Public calibration record for classification rubric v2.4.3 (canonical SHA-256 "
                    "d0c2d6d7..., 88 lines): protocol, acceptance results including not-passed agreement "
                    "statistics at the signed comparison basis (temperature 1, seed 20261220, bootstrap 2000; "
                    "verdict alpha 0.6074 CI [0.5351,0.6822]; families alpha 0.5779 CI [0.5090,0.6472] - "
                    "below the 0.70 probe line, reported as-is), a 48/48 structural verification of the "
                    "SEND-ALLOW design, and the retirement of a mis-grouped blacklist category (all 8 gold "
                    "labels correct). Bundle: calibration log, canonical rubric, gold label set "
                    "gold-v3.4.jsonl (43dd419d..., 2158 rows), acceptance criteria rev2 (2d79e3c2...), "
                    "amendment provenance notes (179f86bb...).</p>"),
    "access_right": "open",
    "license": "cc-by-4.0",
    "related_identifiers": [
        {"identifier": "10.5281/zenodo.21405255", "relation": "isSupplementTo", "scheme": "doi"},
        {"identifier": "https://github.com/DSHCorrectover/ecr-verdict-baseline", "relation": "isSupplementTo"},
    ],
}

def hdr(ct=None):
    h = {"Authorization": "Bearer " + TOK, "User-Agent": "Correctover-Audit/1.0 (+https://correctover.com)"}
    if ct: h["Content-Type"] = ct
    return h

def call(method, url, data=None, ct=None):
    req = urllib.request.Request(url, data=data, headers=hdr(ct), method=method)
    with urllib.request.urlopen(req, timeout=120) as r:
        return r.status, json.loads(r.read())

st, dep = call("POST", "https://zenodo.org/api/deposit/depositions",
               json.dumps({"metadata": META}).encode(), "application/json")
assert st == 201, dep
print("DEPID=", dep["id"])
print("BUCKET=", dep["links"]["bucket"])

urllib.request.urlretrieve(BUNDLE_URL, "bundle.tar.gz")
import hashlib
sha = hashlib.sha256(open("bundle.tar.gz", "rb").read()).hexdigest()
print("local sha256=", sha[:16])

st, up = call("PUT", dep["links"]["bucket"] + "/v243-calibration-bundle.tar.gz",
              open("bundle.tar.gz", "rb").read(), "application/octet-stream")
assert st == 201, up
print("remote checksum=", up.get("checksum"), "size=", up.get("filesize"))

st, pub = call("POST", f"https://zenodo.org/api/deposit/depositions/{dep['id']}/actions/publish")
assert st in (201, 202), pub
print("DOI=", pub.get("doi"))
print("RECORD=", pub.get("links", {}).get("record_html"))
json.dump({"doi": pub.get("doi"), "record": pub.get("links", {}).get("record_html"),
           "local_sha256": sha, "deposition": dep["id"]}, open("dep_result.json", "w"))
print("DONE")
