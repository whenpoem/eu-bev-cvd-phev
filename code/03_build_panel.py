# -*- coding: utf-8 -*-
"""构造分析面板。

输入：data/clean/comext_long.csv、data/clean/uk_imports.csv
输出：data/clean/panel_origin.csv、data/clean/panel_dest.csv，
      output/tables/cleaning_report_eu.csv、cleaning_report_uk.csv、cleaning_checks.csv

欧盟侧四种数量方法（列后缀）：
  main    主方法：成员国记录中单车金额 >= 3000 欧元的记录之和（CN JP KR GB TR US）；MX 用 EU27_2020 合计
  raw     EU27_2020 合计，不剔除
  t5000   门槛 5000 欧元
  exbenl  剔除比利时、荷兰两个申报国后仍按 3000 欧元门槛
英国侧：main 为剔除单车金额低于 2500 英镑的月度记录，raw 不剔除；英国侧没有 t5000、exbenl 的对应方法，
这两列取与 main 相同的数值（稳健性中这两项只改变欧盟侧）。
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from analysis_utils import CLEAN, TABLES, MONTHS, phase_of  # noqa: E402

ORIGINS = ["CN", "JP", "KR", "GB", "TR", "US", "MX"]
MEMBER_ORIGINS = ["CN", "JP", "KR", "GB", "TR", "US"]
CORE = {87038010: "BEV", 87036010: "PHEV", 87034010: "HEV"}
ICE_CODES = [87032110, 87032210, 87032319, 87032410]
THR_MAIN, THR_ALT = 3000.0, 5000.0
UK_THR = 2500.0
VARIANTS = {"main": (THR_MAIN, []), "t5000": (THR_ALT, []), "exbenl": (THR_MAIN, ["BE", "NL"])}


def read(path):
    return pd.read_csv(path, keep_default_na=False, na_values=[""])


def label_pt(df):
    df = df.copy()
    df["pt"] = np.where(df["product"].isin(ICE_CODES), "ICE", df["product"].map(CORE))
    return df[df["pt"].notna()]


def full_grid(df, keys, cols):
    """补齐 origin/dest × powertrain × 月份，缺失补 0。"""
    idx = pd.MultiIndex.from_product([*[sorted(df[k].unique()) for k in keys], MONTHS], names=[*keys, "time"])
    return df.set_index([*keys, "time"])[cols].reindex(idx).fillna(0.0).reset_index()


def build_origin():
    d = read(CLEAN / "comext_long.csv")
    d = d[d["new_used"] == "new"]
    d = label_pt(d)
    d["partner"] = d["partner"].astype(str)
    eu = d[d["reporter"] == "EU27_2020"]
    mem = d[(d["reporter"] != "EU27_2020") & d["partner"].isin(MEMBER_ORIGINS)].copy()
    mem["p"] = mem["value_eur"] / mem["quantity"]
    # 成员国记录：数量缺失或不为正的记录不参与加总（门槛无法判断，也不含辆数）
    n_bad = int(((mem["quantity"].isna()) | (mem["quantity"] <= 0)).sum())
    n_val_na = int(mem["value_eur"].isna().sum())
    mem_ok = mem[(mem["quantity"] > 0)]

    pieces = []
    raw = eu[eu["partner"].isin(ORIGINS)].groupby(["partner", "pt", "time"])[["quantity", "value_eur"]].sum()
    raw.columns = ["q_raw", "v_raw"]
    pieces.append(raw)
    for name, (thr, drop_rep) in VARIANTS.items():
        m = mem_ok[(mem_ok["p"] >= thr) & (~mem_ok["reporter"].isin(drop_rep))]
        g = m.groupby(["partner", "pt", "time"])[["quantity", "value_eur"]].sum()
        g.columns = [f"q_{name}", f"v_{name}"]
        pieces.append(g)
    wide = pd.concat(pieces, axis=1).reset_index().rename(columns={"partner": "origin", "pt": "powertrain"})
    # MX 没有成员国面板：各方法都用 EU27_2020 合计
    for name in VARIANTS:
        for pre in ("q", "v"):
            col = f"{pre}_{name}"
            wide.loc[wide["origin"] == "MX", col] = wide.loc[wide["origin"] == "MX", f"{pre}_raw"]
    wide = wide[wide["origin"].isin(ORIGINS)]
    cols = [c for c in wide.columns if c[:2] in ("q_", "v_")]
    wide[cols] = wide[cols].fillna(0.0)
    # 补齐月份；对 origin × powertrain 全组合
    idx = pd.MultiIndex.from_product([ORIGINS, ["BEV", "PHEV", "HEV", "ICE"], MONTHS], names=["origin", "powertrain", "time"])
    wide = wide.set_index(["origin", "powertrain", "time"])[cols].reindex(idx).fillna(0.0).reset_index()
    wide["time"] = wide["time"].astype(str)

    # ---------- 清洗报告 ----------
    rows = []
    mem_bevs = mem_ok.copy()
    mem_bevs["phase"] = mem_bevs["time"].map(phase_of)
    for thr in (THR_MAIN, THR_ALT):
        x = mem_bevs[mem_bevs["p"] < thr]
        g = x.groupby(["partner", "pt", "phase"])["quantity"].sum().rename("removed_qty").reset_index()
        g["threshold_eur"] = thr
        rows.append(g)
    rep = pd.concat(rows)
    tot = mem_bevs.groupby(["partner", "pt", "phase"])["quantity"].sum().rename("all_qty").reset_index()
    rep = rep.merge(tot, on=["partner", "pt", "phase"], how="left")
    rep["removed_share"] = rep["removed_qty"] / rep["all_qty"]
    rep = rep.rename(columns={"partner": "origin", "pt": "powertrain"})
    rep.to_csv(TABLES / "cleaning_report_eu.csv", index=False, encoding="utf-8-sig")

    # 一致性检查：成员国加总（不剔除）是否等于 EU27_2020 合计
    chk = []
    msum = mem_ok.groupby(["partner", "pt", "time"])["quantity"].sum().rename("member_sum")
    e27 = eu[eu["partner"].isin(MEMBER_ORIGINS)].groupby(["partner", "pt", "time"])["quantity"].sum().rename("eu27")
    c = pd.concat([msum, e27], axis=1).fillna(0.0).reset_index()
    c["diff"] = c["member_sum"] - c["eu27"]
    for (o, p), g in c.groupby(["partner", "pt"]):
        chk.append({"origin": o, "powertrain": p, "eu27_total": g["eu27"].sum(), "member_sum_total": g["member_sum"].sum(),
                    "max_abs_monthly_diff": g["diff"].abs().max(),
                    "months_diff_over_1pct": int((g["diff"].abs() > 0.01 * g["eu27"].clip(lower=1)).sum())})
    chk = pd.DataFrame(chk)
    chk.to_csv(TABLES / "cleaning_checks.csv", index=False, encoding="utf-8-sig")

    # MX 单价检查
    mx = eu[(eu["partner"] == "MX") & eu["pt"].isin(["BEV", "PHEV", "HEV", "ICE"])].copy()
    mx["p"] = mx["value_eur"] / mx["quantity"]
    mxs = mx.groupby("pt")["p"].describe()
    mxs.to_csv(TABLES / "cleaning_mx_unitvalue.csv", encoding="utf-8-sig")
    info = {"member_rows_bad_qty": n_bad, "member_rows_value_na": n_val_na,
            "mx_min_unit_value": float(mx["p"].min()), "mx_max_unit_value": float(mx["p"].max())}
    return wide, info


def build_dest(po):
    eu = po[(po["origin"] == "CN") & po["powertrain"].isin(["BEV", "PHEV", "HEV"])].copy()
    eu.insert(0, "dest", "EU")
    eu = eu.drop(columns="origin")

    u = read(CLEAN / "uk_imports.csv")
    u["partner"] = u["partner"].astype(str)
    u["powertrain"] = u["cn8"].map(CORE)
    cn = u[u["partner"] == "CN"].copy()
    cn["p"] = cn["value_gbp"] / cn["quantity"]
    keep = cn[cn["p"] >= UK_THR]
    rep = []
    for pt, g in cn.groupby("powertrain"):
        rem = g[g["p"] < UK_THR]
        rep.append({"partner": "CN", "powertrain": pt, "months_with_records": len(g), "total_qty": g["quantity"].sum(),
                    "records_below_2500gbp": len(rem), "qty_below_2500gbp": rem["quantity"].sum(),
                    "min_unit_gbp": g["p"].min(), "median_unit_gbp": g["p"].median(), "max_unit_gbp": g["p"].max()})
    # 其他来源国也检查一遍，说明低价记录是否只出现在中国之外
    oth = u[(u["partner"] != "ALL") & (u["partner"] != "CN")].copy()
    oth["p"] = oth["value_gbp"] / oth["quantity"]
    for pt, g in oth.groupby("powertrain"):
        rem = g[g["p"] < UK_THR]
        rep.append({"partner": "其他来源国合计", "powertrain": pt, "months_with_records": len(g), "total_qty": g["quantity"].sum(),
                    "records_below_2500gbp": len(rem), "qty_below_2500gbp": rem["quantity"].sum(),
                    "min_unit_gbp": g["p"].min(), "median_unit_gbp": g["p"].median(), "max_unit_gbp": g["p"].max()})
    pd.DataFrame(rep).to_csv(TABLES / "cleaning_report_uk.csv", index=False, encoding="utf-8-sig")

    def agg(df, tag):
        g = df.groupby(["powertrain", "time"])[["quantity", "value_gbp"]].sum()
        g.columns = [f"q_{tag}", f"v_{tag}"]
        return g

    uk = pd.concat([agg(cn, "raw"), agg(keep, "main")], axis=1).reset_index()
    uk["time"] = uk["time"].astype(str)
    for t in ("t5000", "exbenl"):
        uk[f"q_{t}"] = uk["q_main"]
        uk[f"v_{t}"] = uk["v_main"]
    cols = [c for c in uk.columns if c[:2] in ("q_", "v_")]
    idx = pd.MultiIndex.from_product([["BEV", "PHEV", "HEV"], MONTHS], names=["powertrain", "time"])
    uk = uk.set_index(["powertrain", "time"])[cols].reindex(idx).fillna(0.0).reset_index()
    uk.insert(0, "dest", "UK")
    # ---- 其他来源国（JP KR TR US MX）→ 英国，只用纯电和插混（M4 的第四个单元） ----
    oth = u[u["partner"].isin(["JP", "KR", "TR", "US", "MX"]) & u["powertrain"].isin(["BEV", "PHEV"])].copy()
    oth["p"] = oth["value_gbp"] / oth["quantity"]
    bad = oth["quantity"].isna() | (oth["quantity"] <= 0) | oth["value_gbp"].isna() | ~np.isfinite(oth["p"])
    valid = oth[~bad]
    low = valid[valid["p"] < UK_THR]
    keep2 = valid[valid["p"] >= UK_THR]
    rep2 = []
    for (pt), g in oth.groupby("powertrain"):
        gb, gv, gl = bad[g.index], valid[valid["powertrain"] == pt], low[low["powertrain"] == pt]
        rep2.append({"partner": "JP KR TR US MX", "powertrain": pt, "records": len(g), "invalid_records(qty<=0/NA/inf unit value)": int(gb.sum()),
                     "invalid_qty": g.loc[gb, "quantity"].fillna(0).clip(lower=0).sum(), "valid_records": len(gv), "valid_qty": gv["quantity"].sum(),
                     "records_below_2500gbp": len(gl), "qty_below_2500gbp": gl["quantity"].sum(),
                     "removed_share_of_valid_qty": gl["quantity"].sum() / gv["quantity"].sum()})
    for (pt, par), g in valid.groupby(["powertrain", "partner"]):
        l = g[g["p"] < UK_THR]
        rep2.append({"partner": par, "powertrain": pt, "records": len(oth[(oth["powertrain"] == pt) & (oth["partner"] == par)]),
                     "valid_records": len(g), "valid_qty": g["quantity"].sum(), "records_below_2500gbp": len(l), "qty_below_2500gbp": l["quantity"].sum(),
                     "removed_share_of_valid_qty": l["quantity"].sum() / g["quantity"].sum()})
    pd.DataFrame(rep2).to_csv(TABLES / "cleaning_report_uk_other.csv", index=False, encoding="utf-8-sig")
    uo = pd.concat([agg(valid, "raw"), agg(keep2, "main")], axis=1).reset_index()
    uo["time"] = uo["time"].astype(str)
    for t in ("t5000", "exbenl"):
        uo[f"q_{t}"] = uo["q_main"]
        uo[f"v_{t}"] = uo["v_main"]
    idx2 = pd.MultiIndex.from_product([["BEV", "PHEV"], MONTHS], names=["powertrain", "time"])
    uo = uo.set_index(["powertrain", "time"])[cols].reindex(idx2).fillna(0.0).reset_index()
    uo.insert(0, "dest", "UK_OTH")
    out = pd.concat([eu, uk[eu.columns], uo[eu.columns]], ignore_index=True)
    return out


def main():
    TABLES.mkdir(parents=True, exist_ok=True)
    po, info = build_origin()
    po.to_csv(CLEAN / "panel_origin.csv", index=False, encoding="utf-8")
    pdst = build_dest(po)
    pdst.to_csv(CLEAN / "panel_dest.csv", index=False, encoding="utf-8")
    print("panel_origin:", po.shape, " panel_dest:", pdst.shape)
    print(info)
    # 简要核对
    z = pdst[(pdst["dest"] == "UK")].groupby("powertrain")["q_main"].apply(lambda s: int((s == 0).sum()))
    print("英国侧各动力类型数量为 0 的月数：", z.to_dict())
    z2 = po[po["origin"] != "CN"].groupby(["origin", "powertrain"])["q_main"].apply(lambda s: int((s == 0).sum()))
    print("对照来源国数量为 0 的月数：", {k: v for k, v in z2.items() if v > 0})


if __name__ == "__main__":
    main()
