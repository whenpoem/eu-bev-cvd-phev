# -*- coding: utf-8 -*-
"""下载英国海关 HMRC (uktradeinfo) OTS 表中英国进口 CN8 87038010、87036010、87034010 的月度数据。

用法：python 01c_download_hmrc.py [--force]
OTS 表按 月份 × 流向 × 商品 × 国家 × 口岸 给出 Value（英镑）、NetMass、SuppUnit（辆数），
没有口岸合计行，所以清洗时要对口岸求和。FlowTypeId：1 欧盟进口，2 欧盟出口，3 非欧盟进口，4 非欧盟出口。
英国自中国进口属于 3；这里同时下载 1 和 3（全部来源国），合计即英国进口总量。
同时保存 Commodity（编码说明）、Country（国家表）、FlowType 三张维度表。
原始 JSON 保存到 data/raw/hmrc/，已存在的页面跳过（--force 重下）。分页按 @odata.nextLink 逐页保存。
"""
import argparse
import json
import sys
import time
from datetime import date
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "hmrc"
BASE = "https://api.uktradeinfo.com"
CN8 = ["87038010", "87036010", "87034010"]
s = requests.Session()


def get(url, params=None):
    for a in range(1, 6):
        try:
            time.sleep(1.0)
            r = s.get(url, params=params, timeout=120)
            if r.status_code != 200:
                raise RuntimeError(f"HTTP {r.status_code} {r.text[:200]}")
            json.loads(r.content.decode("utf-8"))
            return r.content
        except Exception as e:  # noqa
            print(f"  失败（{a}/5）：{e}", file=sys.stderr)
            time.sleep(3 * a)
    raise SystemExit("放弃 " + url)


def save_if(path, force, fn):
    if path.exists() and not force:
        return path.read_bytes()
    raw = fn()
    path.write_bytes(raw)
    print("保存", path.name)
    return raw


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    RAW.mkdir(parents=True, exist_ok=True)
    for c in CN8:
        save_if(RAW / f"commodity_{c}.json", a.force,
                lambda c=c: get(f"{BASE}/Commodity", {"$filter": f"Cn8Code eq '{c}'"}))
    save_if(RAW / "country.json", a.force, lambda: get(f"{BASE}/Country", {"$top": "1000"}))
    save_if(RAW / "flowtype.json", a.force, lambda: get(f"{BASE}/FlowType"))
    for c in CN8:
        for y in range(2021, date.today().year + 1):
            n = 1
            url, params = f"{BASE}/OTS", {
                "$filter": f"CommodityId eq {c} and MonthId ge {y}01 and MonthId le {y}12 "
                           f"and (FlowTypeId eq 1 or FlowTypeId eq 3)"}
            while True:
                path = RAW / f"ots_{c}_{y}_p{n}.json"
                raw = save_if(path, a.force, lambda u=url, p=params: get(u, p))
                nxt = json.loads(raw.decode("utf-8")).get("@odata.nextLink")
                if not nxt:
                    break
                url, params, n = nxt, None, n + 1
    print("完成")


if __name__ == "__main__":
    main()
