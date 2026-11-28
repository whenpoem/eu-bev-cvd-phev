# -*- coding: utf-8 -*-
"""整理 Comtrade 中国出口（月度、年度、镜像进口）（HMRC 英国进口由 02c_clean_hmrc.py 处理）。

输出
  data/clean/china_exports_by_dest.csv   中国申报的月度出口（partner_code, partner_iso3, partner_name,
                                         hs6, powertrain, time, qty, qty_unit, value_usd）
  data/clean/china_exports_annual.csv    同上列，年度（time 为 YYYY），含 2025 年
  data/clean/mirror_imports_from_china.csv  对照市场自己申报的“自中国进口”月度（reporter_* 列）
缺失值：只保留接口返回的行，不补 0；qty 为空或为 0 的原样保留（qty_unit 标明单位，5 表示“辆”）。
"""
import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
CT = ROOT / "data" / "raw" / "comtrade"
CLEAN = ROOT / "data" / "clean"
CLEAN.mkdir(parents=True, exist_ok=True)
PT = {"870380": "BEV", "870360": "PHEV", "870370": "PHEV", "870340": "HEV", "870350": "HEV",
      "870321": "ICE_petrol", "870322": "ICE_petrol", "870323": "ICE_petrol", "870324": "ICE_petrol",
      "870331": "ICE_diesel", "870332": "ICE_diesel", "870333": "ICE_diesel"}


def load_ref():
    j = json.loads((CT / "ref" / "partnerAreas.json").read_bytes().decode("utf-8"))["results"]
    return {r["PartnerCode"]: (r["PartnerCodeIsoAlpha3"], r["PartnerDesc"]) for r in j}


def read_dir(sub):
    rows = []
    for f in sorted((CT / sub).glob("*.json")):
        j = json.loads(f.read_bytes().decode("utf-8"))
        rows += j.get("data", [])
    return pd.DataFrame(rows)


def tidy(df, ref, who):
    out = pd.DataFrame({
        f"{who}_code": df[f"{who}Code"],
        f"{who}_iso3": df[f"{who}Code"].map(lambda c: ref.get(c, ("", ""))[0]),
        f"{who}_name": df[f"{who}Code"].map(lambda c: ref.get(c, ("", ""))[1]),
        "hs6": df["cmdCode"].astype(str),
        "time": df["period"].astype(str),
        "qty": df["qty"], "qty_unit": df["qtyUnitCode"], "value_usd": df["primaryValue"]})
    out["powertrain"] = out.hs6.map(PT)
    out["time"] = out.time.map(lambda t: f"{t[:4]}-{t[4:]}" if len(t) == 6 else t)
    cols = [f"{who}_code", f"{who}_iso3", f"{who}_name", "hs6", "powertrain", "time", "qty", "qty_unit", "value_usd"]
    # 全部为 customsCode C00、motCode 0、partner2Code 0 的汇总行，已核对
    return out[cols].drop_duplicates().sort_values([f"{who}_code", "hs6", "time"])


def main():
    ref = load_ref()
    for sub, who, name in [("china_export_M", "partner", "china_exports_by_dest.csv"),
                           ("china_export_A", "partner", "china_exports_annual.csv"),
                           ("mirror_M", "reporter", "mirror_imports_from_china.csv")]:
        df = read_dir(sub)
        if df.empty:
            print(name, "无数据，跳过")
            continue
        if sub != "mirror_M":
            df = df.rename(columns={})
        t = tidy(df, ref, who)
        if sub == "mirror_M":
            t = t.rename(columns={"value_usd": "value_usd_cif"})
        t.to_csv(CLEAN / name, index=False, encoding="utf-8")
        print(name, len(t), t.time.min(), t.time.max())


if __name__ == "__main__":
    main()
