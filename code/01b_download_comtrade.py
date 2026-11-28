# -*- coding: utf-8 -*-
"""下载 UN Comtrade 公共预览接口（免密钥）的中国出口数据，原始 JSON 原样保存到 data/raw/comtrade/。

用法：python 01b_download_comtrade.py [--force]
接口限制（2026-11 实测）
  - 预览接口一次请求只能传一个 period（多个返回 400），cmdCode 和 reporterCode 可以逗号分隔多个值。
  - 一次最多返回 500 行；返回 500 行说明被截断，脚本会自动改为按单个 cmdCode 拆分请求。
  - 频率限制很严（连续快速请求返回 429），脚本每次请求间隔 3 秒，遇 429 等待后重试。
  - 预览接口不返回国家名称（partnerDesc 为空），名称取自 reference/partnerAreas.json。
  - 中国的月度分国别数据只到 2024-12，2025 年起只有年度数据（见汇报）。
下载内容
  1. china_export_M：中国（156）出口，月度，2021-01 起到当前月前一个月，全部伙伴国，
     分两组：xev = 870380/870360/870340/870350/870370；ice = 汽油 870321-24 和柴油 870331-33。
     没有数据的月份也保存空返回，以便重复运行时跳过。
  2. china_export_A：同上，年度，2021 至当前年。
  3. mirror_M：镜像数据——20 多个对照候选市场自己报告的“自中国进口”月度数据（partnerCode=156），
     只含 xev 五个编码，用于补 2025 年以后中国自己没有月度数据的缺口。
"""
import argparse
import json
import sys
import time
from datetime import date
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "comtrade"
URL = "https://comtradeapi.un.org/public/v1/preview/C/{freq}/HS"
GROUPS = {"xev": ["870380", "870360", "870340", "870350", "870370"],
          "ice": ["870321", "870322", "870323", "870324", "870331", "870332", "870333"]}
MIRROR_REPORTERS = [826, 36, 376, 554, 764, 392, 410, 484, 76, 792, 643, 124, 842, 784, 682, 152,
                    608, 458, 360, 710, 702, 818, 170, 604, 858, 704, 699, 579, 757, 504, 414,
                    634, 512, 48, 400, 32]
# 追加的镜像进口国（冰岛、哥斯达黎加），文件名带 xev2，与上面一组分开保存，便于已下载文件继续跳过
MIRROR_EXTRA = [352, 188]
SLEEP, RETRIES = 3.0, 8
_last = [0.0]
s = requests.Session()


def call(freq, params):
    for attempt in range(1, RETRIES + 1):
        w = SLEEP - (time.time() - _last[0])
        if w > 0:
            time.sleep(w)
        try:
            r = s.get(URL.format(freq=freq), params=params, timeout=90)
            _last[0] = time.time()
            if r.status_code == 429:
                time.sleep(5 * attempt)
                continue
            if r.status_code == 403 and "quota" in r.text.lower():
                # 调用量配额用尽：按提示的剩余时间等待后继续，不计入重试次数
                import re
                m = re.search(r"(\d+):(\d+):(\d+)", r.text)
                wait_s = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + int(m.group(3)) + 10 if m else 900
                print(f"  配额用尽，等待 {wait_s} 秒", flush=True)
                time.sleep(wait_s)
                continue
            if r.status_code != 200:
                raise RuntimeError(f"HTTP {r.status_code} {r.text[:200]}")
            j = json.loads(r.content.decode("utf-8"))
            if "data" not in j:
                raise RuntimeError("无 data 字段: " + r.text[:200])
            return r.content, j
        except Exception as e:  # noqa
            _last[0] = time.time()
            print(f"  失败（{attempt}/{RETRIES}）：{e}", file=sys.stderr)
            time.sleep(3 * attempt)
    raise SystemExit("放弃: " + str(params))


def fetch(freq, params, path, force):
    """取一个文件；如果被 500 行上限截断，按单个商品码拆分。"""
    if path.exists() and not force:
        return
    raw, j = call(freq, params)
    if len(j["data"]) >= 500 and "," in str(params["cmdCode"]):
        print("  触及 500 行上限，按商品码拆分", path.name)
        for c in str(params["cmdCode"]).split(","):
            p2 = dict(params, cmdCode=c)
            raw2, j2 = call(freq, p2)
            assert len(j2["data"]) < 500, "单个商品码仍被截断: " + path.name + c
            path.with_name(path.stem + f"_{c}.json").write_bytes(raw2)
        path.write_bytes(json.dumps({"split": True}).encode("utf-8"))  # 占位，表示已拆分
        return
    assert len(j["data"]) < 500, "被截断: " + path.name
    path.write_bytes(raw)
    print("保存", path.name, len(j["data"]))


def months():
    t = date.today()
    y, m = 2021, 1
    while (y, m) < (t.year, t.month):
        yield f"{y}{m:02d}"
        m += 1
        if m == 13:
            y, m = y + 1, 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    for sub in ("china_export_M", "china_export_A", "mirror_M", "ref"):
        (RAW / sub).mkdir(parents=True, exist_ok=True)
    ref = RAW / "ref" / "partnerAreas.json"
    if a.force or not ref.exists():
        ref.write_bytes(requests.get("https://comtradeapi.un.org/files/v1/app/reference/partnerAreas.json",
                                     timeout=60).content)
    for per in months():
        for g, codes in GROUPS.items():
            fetch("M", dict(reporterCode=156, flowCode="X", period=per, cmdCode=",".join(codes)),
                  RAW / "china_export_M" / f"china_export_M_{per}_{g}.json", a.force)
    for yr in range(2021, date.today().year + 1):
        for g, codes in GROUPS.items():
            fetch("A", dict(reporterCode=156, flowCode="X", period=str(yr), cmdCode=",".join(codes)),
                  RAW / "china_export_A" / f"china_export_A_{yr}_{g}.json", a.force)
    rep = ",".join(map(str, MIRROR_REPORTERS))
    for per in months():
        fetch("M", dict(reporterCode=rep, flowCode="M", partnerCode=156, period=per,
                        cmdCode=",".join(GROUPS["xev"])),
              RAW / "mirror_M" / f"mirror_M_{per}_xev.json", a.force)
    rep2 = ",".join(map(str, MIRROR_EXTRA))
    for per in months():
        fetch("M", dict(reporterCode=rep2, flowCode="M", partnerCode=156, period=per,
                        cmdCode=",".join(GROUPS["xev"])),
              RAW / "mirror_M" / f"mirror_M_{per}_xev2.json", a.force)
    print("完成")


if __name__ == "__main__":
    main()
