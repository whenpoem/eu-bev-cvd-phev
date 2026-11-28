# -*- coding: utf-8 -*-
"""下载欧盟统计局 Comext (DS-045409) 的乘用车进口数据，原始 JSON 原样保存。

用法：python 01_download_comext.py [--force]
  默认：data/raw/comext/ 下已存在的文件跳过；--force 则全部重新下载。

下载内容
  0. 产品编码探测：对 870321..870390 各六位子目，逐个试 00-99 的八位编码，
     接口会在返回的 product 维度里列出有效编码及其英文标签（无效编码被丢弃），
     据此生成 product_codes.csv。（SDMX 代码表接口对本数据集不可用，返回 404。）
  1. EU27_2020 自全部来源国进口：每个产品一个文件。
  2. 27 个成员国 × 伙伴 CN/JP/KR/GB/TR/US：核心三类新车 + 传统燃油新车，每个产品一个文件。
时间：2021-01 起（sinceTimePeriod），不设上限；接口会列出到当年 12 月的时间轴，
实际最新月份由清洗脚本根据有数据的月份确定。
"""
import argparse
import csv
import json
import re
import sys
import time
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "comext"
BASE = "https://ec.europa.eu/eurostat/api/comext/dissemination/statistics/1.0/data/DS-045409"
SINCE = "2021-01"
SLEEP = 1.0
RETRIES = 5

# 希腊在 Comext 中的代码是 GR（EL 返回空），已核对
MEMBERS = ["AT", "BE", "BG", "CY", "CZ", "DE", "DK", "EE", "ES", "FI", "FR", "GR", "HR", "HU",
           "IE", "IT", "LT", "LU", "LV", "MT", "NL", "PL", "PT", "RO", "SE", "SI", "SK"]
PANEL_PARTNERS = ["CN", "JP", "KR", "GB", "TR", "US"]
CORE_NEW = ["87038010", "87036010", "87034010"]
PREFIXES = ["870321", "870322", "870323", "870324", "870331", "870332", "870333",
            "870340", "870350", "870360", "870370", "870380", "870390"]

session = requests.Session()
_last = [0.0]


def get_json(params, path, force):
    """请求并把原始 JSON 字节原样写入 path；已存在且不 force 时跳过。"""
    if path.exists() and not force:
        return False
    for attempt in range(1, RETRIES + 1):
        wait = SLEEP - (time.time() - _last[0])
        if wait > 0:
            time.sleep(wait)
        try:
            r = session.get(BASE, params=params, timeout=120)
            _last[0] = time.time()
            if r.status_code != 200:
                raise RuntimeError(f"HTTP {r.status_code}: {r.text[:200]}")
            j = json.loads(r.content.decode("utf-8"))
            if "value" not in j or "dimension" not in j:
                raise RuntimeError("返回内容不是有效的 JSON-stat 数据: " + r.text[:200])
            path.write_bytes(r.content)
            return True
        except Exception as e:  # noqa
            _last[0] = time.time()
            print(f"  失败（第 {attempt}/{RETRIES} 次）：{e}", file=sys.stderr)
            time.sleep(2 * attempt)
    raise SystemExit(f"放弃：{path.name}")


def base_params():
    return [("format", "JSON"), ("lang", "EN"), ("freq", "M"), ("flow", "1"),
            ("indicators", "SUPPLEMENTARY_QUANTITY"), ("indicators", "VALUE_IN_EUROS")]


def classify(code, label):
    p6 = code[:6]
    pt = {"870321": "ICE_petrol", "870322": "ICE_petrol", "870323": "ICE_petrol",
          "870324": "ICE_petrol", "870331": "ICE_diesel", "870332": "ICE_diesel",
          "870333": "ICE_diesel", "870340": "HEV", "870350": "HEV", "870360": "PHEV",
          "870370": "PHEV", "870380": "BEV", "870390": "other"}[p6]
    first = label.split(");")[0]  # 多个历史版本时，第一个为现行版本
    first = re.sub(r"\(\d{4}-\d{4}\)$", "", first).strip()
    if re.search(r",\s*new\b", first):
        nu = "new"
    elif re.search(r",\s*used\b", first):
        nu = "used"
    else:
        nu = "unspecified"  # 柴油混动 87035000/87037000 与 8703.90 不区分新旧
    return pt, nu, first


def discover_products(force):
    d = RAW / "probe"
    d.mkdir(parents=True, exist_ok=True)
    rows = {}
    for pre in PREFIXES:
        path = d / f"probe_product_{pre}xx_EU27_2020_CN_2024-06.json"
        params = base_params()[:4] + [("indicators", "VALUE_IN_EUROS"), ("reporter", "EU27_2020"),
                                      ("partner", "CN"), ("time", "2024-06")]
        params += [("product", f"{pre}{i:02d}") for i in range(100)]
        # 去掉 base_params 里重复的 indicators
        params = [p for k, p in enumerate(params)]
        if get_json(params, path, force):
            print("探测", pre)
        j = json.loads(path.read_bytes().decode("utf-8"))
        labels = j["dimension"]["product"]["category"].get("label", {})
        for c, l in labels.items():
            rows[c] = l
    out = []
    for c in sorted(rows):
        pt, nu, lab = classify(c, rows[c])
        out.append({"product": c, "label": lab, "powertrain": pt, "new_used": nu})
    with open(RAW / "product_codes.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["product", "label", "powertrain", "new_used"])
        w.writeheader()
        w.writerows(out)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true", help="重新下载已存在的文件")
    a = ap.parse_args()
    RAW.mkdir(parents=True, exist_ok=True)

    prods = discover_products(a.force)
    allcodes = [r["product"] for r in prods]
    ice_new = [r["product"] for r in prods
               if r["powertrain"] in ("ICE_petrol", "ICE_diesel") and r["new_used"] == "new"]
    print(f"有效八位编码 {len(allcodes)} 个；传统燃油新车 {len(ice_new)} 个")

    # 1. EU27 合计，全部来源国，每个产品一个文件
    d1 = RAW / "eu27_allpartners"
    d1.mkdir(exist_ok=True)
    for c in allcodes:
        path = d1 / f"eu27_allpartners_{c}_since{SINCE}.json"
        params = base_params() + [("reporter", "EU27_2020"), ("product", c), ("sinceTimePeriod", SINCE)]
        if get_json(params, path, a.force):
            print("EU27 全部伙伴", c)

    # 2. 成员国面板
    d2 = RAW / "members_panel"
    d2.mkdir(exist_ok=True)
    for c in CORE_NEW + ice_new:
        path = d2 / f"members27_{'-'.join(PANEL_PARTNERS)}_{c}_since{SINCE}.json"
        params = base_params() + [("reporter", m) for m in MEMBERS] \
            + [("partner", p) for p in PANEL_PARTNERS] + [("product", c), ("sinceTimePeriod", SINCE)]
        if get_json(params, path, a.force):
            print("成员国面板", c)
    print("完成")


if __name__ == "__main__":
    main()
