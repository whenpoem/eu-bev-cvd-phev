# -*- coding: utf-8 -*-
"""整理 HMRC 英国进口数据，输出 data/clean/uk_imports.csv。

列：partner（国家二位码，ALL 为全部来源国合计）、cn8、time（YYYY-MM）、quantity（辆）、value_gbp。
对口岸和流向（1 欧盟进口、3 非欧盟进口）求和。只保留接口返回的行，不补 0。
"""
import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
HM = ROOT / "data" / "raw" / "hmrc"
CLEAN = ROOT / "data" / "clean"
CLEAN.mkdir(parents=True, exist_ok=True)

cty = {r["CountryId"]: r["CountryCodeAlpha"] or str(r["CountryId"]) for r in
       json.loads((HM / "country.json").read_bytes().decode("utf-8"))["value"]}
rows = []
for f in sorted(HM.glob("ots_*.json")):
    rows += json.loads(f.read_bytes().decode("utf-8"))["value"]
d = pd.DataFrame(rows)
d["partner"] = d.CountryId.map(cty).fillna(d.CountryId.astype(str))
d["time"] = d.MonthId.astype(str).str[:4] + "-" + d.MonthId.astype(str).str[4:]
d["cn8"] = d.CommodityId.astype(str)
g = d.groupby(["partner", "cn8", "time"], as_index=False)[["SuppUnit", "Value"]].sum(min_count=1)
a = d.groupby(["cn8", "time"], as_index=False)[["SuppUnit", "Value"]].sum(min_count=1)
a["partner"] = "ALL"
out = pd.concat([g, a]).rename(columns={"SuppUnit": "quantity", "Value": "value_gbp"})
out = out[["partner", "cn8", "time", "quantity", "value_gbp"]].sort_values(["partner", "cn8", "time"])
out.to_csv(CLEAN / "uk_imports.csv", index=False, encoding="utf-8")
print("uk_imports.csv", len(out), out.time.min(), out.time.max())

