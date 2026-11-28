# -*- coding: utf-8 -*-
"""把 data/raw/comext/ 下的原始 JSON 解析成长表，并做异常值、一致性、缺失月份检查。

缺失值处理（重要）
  接口只返回有记录的单元格，没有返回的“报告国-伙伴-产品-月份”在这里保留为缺失（行不存在），
  不补 0。理由：Comext 中没有记录既可能是当月确实没有贸易，也可能是低于申报门槛、
  保密或尚未发布，从数据上分不清；补 0 会把后面两种情形误当成真实的零进口。
  需要面板回归时，在分析阶段对“确认无贸易”的格子再补 0，并作为稳健性检验。
  同一行里数量或金额单独缺失（例如只有金额没有辆数）也保留为 NaN，不补 0。
  下面的“缺失月份”统计把“无记录、或辆数为 0”都算作缺失/零。
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "comext"
CLEAN = ROOT / "data" / "clean"
OUT = ROOT / "output"
CLEAN.mkdir(exist_ok=True, parents=True)
OUT.mkdir(exist_ok=True, parents=True)

MEMBERS = ["AT", "BE", "BG", "CY", "CZ", "DE", "DK", "EE", "ES", "FI", "FR", "GR", "HR", "HU",
           "IE", "IT", "LT", "LU", "LV", "MT", "NL", "PL", "PT", "RO", "SE", "SI", "SK"]
CORE = {"87038010": "BEV", "87036010": "PHEV", "87034010": "HEV"}
PANEL_PARTNERS = ["CN", "JP", "KR", "GB", "TR", "US"]


def parse_file(path):
    j = json.loads(path.read_bytes().decode("utf-8"))
    dims, size = j["id"], j["size"]
    strides, acc = [], 1
    for s in reversed(size):
        strides.insert(0, acc)
        acc *= s
    inv = {d: {p: c for c, p in j["dimension"][d]["category"]["index"].items()} for d in dims}
    labels = {d: j["dimension"][d]["category"].get("label", {}) for d in ("reporter", "partner")}
    rows = []
    for k, v in j.get("value", {}).items():
        k = int(k)
        rec = {d: inv[d][(k // strides[i]) % size[i]] for i, d in enumerate(dims)}
        rec["value"] = v
        rows.append(rec)
    df = pd.DataFrame(rows)
    if df.empty:
        return df, labels
    df = df.pivot_table(index=["reporter", "partner", "product", "time"],
                        columns="indicators", values="value").reset_index()
    return df, labels


def main():
    pc = pd.read_csv(RAW / "product_codes.csv", dtype={"product": str}, encoding="utf-8-sig")
    frames, plabels, rlabels = [], {}, {}
    files = sorted((RAW / "eu27_allpartners").glob("*.json")) + sorted((RAW / "members_panel").glob("*.json"))
    for f in files:
        df, lab = parse_file(f)
        plabels.update(lab["partner"])
        rlabels.update(lab["reporter"])
        if not df.empty:
            frames.append(df)
    d = pd.concat(frames, ignore_index=True)
    for c in ("SUPPLEMENTARY_QUANTITY", "VALUE_IN_EUROS"):
        if c not in d:
            d[c] = np.nan
    d = d.rename(columns={"SUPPLEMENTARY_QUANTITY": "quantity", "VALUE_IN_EUROS": "value_eur"})
    # 剔除欧元区合计等：只保留 EU27_2020 和 27 个成员国
    n0 = len(d)
    d = d[d["reporter"].isin(["EU27_2020"] + MEMBERS)]
    print(f"剔除欧元区等合计行 {n0 - len(d)} 条")
    d = d.merge(pc[["product", "powertrain", "new_used"]], on="product", how="left")
    d = d.drop_duplicates(["reporter", "partner", "product", "time"])  # 两类文件的重叠部分
    d = d[["reporter", "partner", "product", "powertrain", "new_used", "time", "quantity", "value_eur"]]
    d = d.sort_values(["reporter", "partner", "product", "time"])
    d.to_csv(CLEAN / "comext_long.csv", index=False, encoding="utf-8")
    pd.DataFrame({"partner": list(plabels), "label": list(plabels.values())}).sort_values("partner") \
        .to_csv(CLEAN / "partner_labels.csv", index=False, encoding="utf-8")
    print("长表行数", len(d), "；时间范围", d.time.min(), d.time.max())
    # 最新月份：EU27 核心三类新车有数据的最大月份
    core_eu = d[(d.reporter == "EU27_2020") & d["product"].isin(CORE)]
    latest = core_eu[core_eu.quantity.notna()].time.max()
    print("最新可用月份（EU27 核心三类有辆数）", latest)

    # ---- 异常记录：成员国、核心三类、单价异常、辆数>100
    m = d[d.reporter.isin(MEMBERS) & d["product"].isin(CORE)].copy()
    m["unit_value"] = m.value_eur / m.quantity
    an = m[(m.quantity > 100) & ((m.unit_value < 3000) | (m.unit_value > 200000))]
    an.to_csv(OUT / "anomalies_comext.csv", index=False, encoding="utf-8")
    print("\n异常记录", len(an))
    print(an.to_string())

    # ---- EU27 与成员国加总（CN，核心三类）
    eu = d[(d.reporter == "EU27_2020") & (d.partner == "CN") & d["product"].isin(CORE)] \
        .set_index(["product", "time"])[["quantity", "value_eur"]]
    sm = m[m.partner == "CN"].groupby(["product", "time"])[["quantity", "value_eur"]].sum(min_count=1)
    cmp_ = eu.join(sm, how="outer", lsuffix="_eu27", rsuffix="_sum")
    cmp_["qty_diff_pct"] = (cmp_.quantity_sum - cmp_.quantity_eu27) / cmp_.quantity_eu27 * 100
    cmp_["val_diff_pct"] = (cmp_.value_eur_sum - cmp_.value_eur_eu27) / cmp_.value_eur_eu27 * 100
    cmp_ = cmp_.reset_index()
    cmp_.to_csv(OUT / "consistency_eu27_vs_members_cn.csv", index=False, encoding="utf-8")
    bad = cmp_[(cmp_.qty_diff_pct.abs() > 1) | (cmp_.val_diff_pct.abs() > 1) |
               (cmp_.quantity_eu27.isna() != cmp_.quantity_sum.isna())]
    bad.to_csv(OUT / "consistency_diff_over1pct.csv", index=False, encoding="utf-8")
    print("\nEU27 与成员国加总比较：共", len(cmp_), "个产品-月份，差异超过 1%（或一侧缺失）", len(bad))
    print(bad.to_string())

    # ---- 2024 年 EU27 自各来源国三类新车辆数，前 15
    # 来源国：两位字母代码，且不是欧盟成员国（EU27 作报告方时，成员国伙伴是欧盟内部贸易）
    is_ctry = d.partner.str.fullmatch(r"[A-Z]{2}") & ~d.partner.isin(MEMBERS)
    e24 = d[(d.reporter == "EU27_2020") & d["product"].isin(CORE) & d.time.str.startswith("2024") & is_ctry]
    t = e24.pivot_table(index="partner", columns="powertrain", values="quantity", aggfunc="sum").fillna(0)
    t["total"] = t.sum(axis=1)
    top = t.sort_values("total", ascending=False).head(15)
    top.insert(0, "label", [plabels.get(p, "") for p in top.index])
    top.to_csv(OUT / "top15_sources_2024.csv", encoding="utf-8")
    print("\n2024 年前 15 来源国\n", top.to_string())

    # ---- 缺失/零月份：EU27，每个来源国 × 三类新车，2021-01 至最新月份
    months = pd.period_range("2021-01", latest, freq="M").strftime("%Y-%m")
    rows = []
    cand = list(dict.fromkeys(PANEL_PARTNERS + list(top.index)))
    for p in cand:
        for prod, pt in CORE.items():
            s = core_eu[(core_eu.partner == p) & (core_eu["product"] == prod)].set_index("time")
            q = s.quantity.reindex(months)
            rows.append({"partner": p, "powertrain": pt, "months": len(months),
                         "no_record": int(q.isna().sum()), "zero": int((q == 0).sum()),
                         "missing_or_zero": int((q.isna() | (q == 0)).sum())})
    ms = pd.DataFrame(rows)
    ms.to_csv(OUT / "missing_months_eu27.csv", index=False, encoding="utf-8")
    print("\n缺失/零月份\n", ms.pivot(index="partner", columns="powertrain", values="missing_or_zero").to_string())

    # 成员国面板的缺失月份（便于后续补 0 决策）
    print("\n完成")


if __name__ == "__main__":
    main()
