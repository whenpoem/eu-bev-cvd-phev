# -*- coding: utf-8 -*-
"""目的地扩展：英国与欧盟共用欧洲车型，若中国车企因欧盟关税调整了整个欧洲的产品线，英国对照会吸收这部分效应。
这里用非欧洲、未征税市场检验中国插混占比是否同时上升。

输入：data/clean/china_exports_annual.csv（中国自报年度分国别出口）、
      data/clean/mirror_imports_from_china.csv（各进口国自报的自中国进口，月度，HS6，含二手车）、
      以及主分析的面板（欧盟 Comext 主方法、英国 HMRC）。
缺失月份处理：某国某月 BEV 与 PHEV 都没有有效记录，视为该月未申报（不补 0），该月占比缺失；只缺其中一类时该类补 0。
有效记录指数量单位为“辆”（qty_unit=5）且数量大于 0；单位缺失（qty_unit=-1）或数量为 0 的行视为数量缺失。
合并对照在某国未申报的月份，把该国从当月合并中剔除（组成随月份略有变化）。
非欧洲对照市场的入选标准共三条：2024 年月均 BEV+PHEV 不少于 300 辆；45 个月中至少 40 个月有申报；
中国插混确实进入该市场，即中国自报年度出口数据（与年度表同一来源）中 2024 年插混占比不低于 1%。
标准误：时间序列回归默认为保守版 AR(1)（见 analysis_utils.ts_reg）。"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import matplotlib.ticker as mtk

from analysis_utils import (AXIS, CLEAN, COL, INK, INK2, MAIN_START, MONTHS, MUTED, NAVY, TABLES, add_phases, bundle,  # noqa: E402
                            date_axis, label_ends, load_panels, new_fig, phase_of, phase_terms, save_fig, setup_mpl, stars,
                            fmt, ts_reg, tidy, PHASE_CN, unit_label)

plt = setup_mpl()

EU27 = ["AUT", "BEL", "BGR", "HRV", "CYP", "CZE", "DNK", "EST", "FIN", "FRA", "DEU", "GRC", "HUN", "IRL", "ITA", "LVA", "LTU", "LUX", "MLT",
        "NLD", "POL", "PRT", "ROU", "SVK", "SVN", "ESP", "SWE"]
ANNUAL = [("欧盟（27 国合计）", "EU"), ("英国", "GBR"), ("瑞士", "CHE"), ("澳大利亚", "AUS"), ("新西兰", "NZL"), ("以色列", "ISR"), ("阿联酋", "ARE"),
          ("沙特", "SAU"), ("菲律宾", "PHL"), ("马来西亚", "MYS"), ("智利", "CHL"), ("南非", "ZAF"), ("墨西哥", "MEX"), ("巴西", "BRA"),
          ("土耳其", "TUR"), ("全球", "W00"), ("全球除欧盟", "XEU")]
NOTE = {"EU": "反补贴税（仅纯电），2024-07 临时、2024-10-30 终裁", "GBR": "未征税；2025-07 起购车补贴事实上排除中国产纯电",
        "MEX": "政策影响：2026 年起对中国车加税", "BRA": "政策影响：按动力类型分档征税", "TUR": "政策影响：按动力类型分档征税"}
NAME_CN = {"CHE": "瑞士", "AUS": "澳大利亚", "NZL": "新西兰", "ISR": "以色列", "PHL": "菲律宾", "MYS": "马来西亚", "CHL": "智利", "ZAF": "南非",
           "SAU": "沙特", "GBR": "英国", "JPN": "日本"}
CANDIDATES_EUR = ["CHE"]
CANDIDATES_NE = ["AUS", "NZL", "ISR", "PHL", "MYS", "CHL", "ZAF", "SAU", "JPN"]
POLICY_EXCLUDED = ["MEX", "BRA", "TUR", "CAN", "USA", "RUS", "THA", "IDN", "IND", "KOR", "NOR"]
MIN_MEAN24, MIN_OBS = 300, 40  # 2024 年月均 BEV+PHEV；2023-01 至 2026-09 共 45 个月中至少有申报的月数
MIN_PHEV_SHARE24 = 0.01  # 中国自报 2024 年对该市场出口的插混占比下限（“中国插混确实进入该市场”）
NUM_CN = {1: "一", 2: "二", 3: "三", 4: "四", 5: "五", 6: "六", 7: "七", 8: "八"}


# ------------------------------------------------------------------ 年度表
def annual_table():
    a = pd.read_csv(CLEAN / "china_exports_annual.csv", keep_default_na=False, na_values=[""])
    a = a[a["powertrain"].isin(["BEV", "PHEV"]) & (a["qty_unit"] == 5)]
    w = a.pivot_table(index=["partner_iso3", "time"], columns="powertrain", values="qty", aggfunc="sum").fillna(0.0)
    years = list(range(2021, 2026))

    def get(iso):
        if iso == "EU":
            g = w.loc[w.index.get_level_values(0).isin(EU27)].groupby(level=1).sum()
        elif iso == "XEU":
            g = w.loc["W00"] - w.loc[w.index.get_level_values(0).isin(EU27)].groupby(level=1).sum().reindex(years).fillna(0)
        else:
            g = w.loc[iso] if iso in w.index.get_level_values(0) else pd.DataFrame(0.0, index=years, columns=["BEV", "PHEV"])
        return g.reindex(years).fillna(0.0)

    rows = []
    for name, iso in ANNUAL:
        g = get(iso)
        for y in years:
            bev, ph = float(g.loc[y, "BEV"]), float(g.loc[y, "PHEV"])
            rows.append({"目的地": name, "iso": iso, "年份": y, "BEV": bev, "PHEV": ph, "BEV+PHEV": bev + ph,
                         "插混占比": ph / (bev + ph) if bev + ph > 0 else np.nan, "说明": NOTE.get(iso, "")})
    df = pd.DataFrame(rows)
    df.to_csv(TABLES / "ext_annual_share.csv", index=False, encoding="utf-8-sig")
    f0 = lambda v: f"{v:,.0f}".replace(",", r"{,}")  # noqa: E731
    lines = [r"\begin{tabular}{lccccccrl}", r"\toprule",
             r"目的地 & \multicolumn{5}{c}{插混占比 $s$} & \multicolumn{2}{c}{BEV+PHEV 辆数} & 说明 \\", r"\cmidrule(lr){2-6}\cmidrule(lr){7-8}",
             r" & 2021 & 2022 & 2023 & 2024 & 2025 & 2024 & 2025 & \\", r"\midrule"]
    for name, iso in ANNUAL:
        g = df[df["iso"] == iso].set_index("年份")
        sh = [("--" if pd.isna(g.loc[y, "插混占比"]) else f"{g.loc[y, '插混占比']:.3f}") for y in range(2021, 2026)]
        lines.append(f"{name} & " + " & ".join(sh) + f" & {f0(g.loc[2024, 'BEV+PHEV'])} & {f0(g.loc[2025, 'BEV+PHEV'])} & {NOTE.get(iso, '')} \\\\")
        if iso in ("EU", "GBR", "ARE", "CHL", "TUR") and False:
            lines.append(r"\midrule")
    lines += [r"\bottomrule", r"\end{tabular}"]
    (TABLES / "ext_annual_share.tex").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return df


def china_phev_share(year=2024):
    """中国自报年度出口（与表 5 同一来源）中各目的地的插混占比 PHEV/(BEV+PHEV)，只用数量单位为“辆”的记录。"""
    a = pd.read_csv(CLEAN / "china_exports_annual.csv", keep_default_na=False, na_values=[""])
    a = a[a["powertrain"].isin(["BEV", "PHEV"]) & (a["qty_unit"] == 5) & (a["time"] == year)]
    w = a.pivot_table(index="partner_iso3", columns="powertrain", values="qty", aggfunc="sum").fillna(0.0)
    den = w["BEV"] + w["PHEV"]
    return (w["PHEV"] / den).where(den > 0)


# ------------------------------------------------------------------ 镜像面板
def load_mirror():
    m = pd.read_csv(CLEAN / "mirror_imports_from_china.csv", keep_default_na=False, na_values=[""])
    m = m[m["powertrain"].isin(["BEV", "PHEV"]) & (m["qty_unit"] == 5) & (m["qty"] > 0)]
    w = m.pivot_table(index=["reporter_iso3", "time"], columns="powertrain", values="qty", aggfunc="sum")
    return w


def unit_table(w, iso):
    """返回 月份 × (BEV, PHEV)，两类都缺失的月份整行为 NaN，只缺一类补 0。"""
    if iso not in w.index.get_level_values(0):
        return pd.DataFrame(np.nan, index=MONTHS, columns=["BEV", "PHEV"])
    g = w.loc[iso].reindex(MONTHS)
    for c in ("BEV", "PHEV"):
        if c not in g.columns:
            g[c] = np.nan
    both_na = g[["BEV", "PHEV"]].isna().all(axis=1)
    g = g[["BEV", "PHEV"]].fillna(0.0)
    g[both_na] = np.nan
    return g


def share(df):
    den = df["BEV"] + df["PHEV"]
    return (df["PHEV"] / den).where(den > 0)


def pool(tables):
    """逐月把各国加总，未申报（整行 NaN）的国家当月剔除；全部未申报则为 NaN。"""
    s = sum(t.fillna(0.0) for t in tables)
    anyrep = sum((~t.isna().all(axis=1)).astype(int) for t in tables)
    return s.where(anyrep > 0), anyrep



def TEXN(nm):
    return nm.replace("s_EU", "$s_{EU}$").replace("s_NE", "$s_{NE}$").replace("s_ALL", "$s_{ALL}$").replace("−", "$-$")


EXTRA_UNTAXED = ["MYS", "NOR", "KOR", "THA", "IDN", "IND"]  # 不对中国汽车加征关税，但因中国插混几乎不进入（MYS）或自身政策、插混占比很低而未纳入基准对照
MIRROR_MIN_UNIT_BEV = 3500.0  # 美元，镜像数据纯电单车金额下限


def pooled_coefs(tabs, countries, s_eu):
    pool_, _n = pool([tabs[i] for i in countries])
    y = s_eu - share(pool_)
    res, _i = ts_reg(y, "split")
    out = {}
    for t in ("D1", "D2"):
        i = res._names.index(t)
        out[t] = (float(res.params[i]), float(res.bse[i]), float(res.pvalues[i]))
    return out


def robust_checks(w, tabs, ne, s_eu, sel):
    rows = []

    def add(name, cs, coefs):
        rows.append({"设定": name, "D1系数": coefs["D1"][0], "D1标准误": coefs["D1"][1], "D1_p": coefs["D1"][2],
                     "D2系数": coefs["D2"][0], "D2标准误": coefs["D2"][1], "D2_p": coefs["D2"][2], "纳入国家": " ".join(cs)})

    NN = NUM_CN[len(ne)]
    add(f"基准：非欧洲未征税{NN}国合并", ne, pooled_coefs(tabs, ne, s_eu))
    for k in ne:
        cs = [c for c in ne if c != k]
        add(f"剔除 {k}", cs, pooled_coefs(tabs, cs, s_eu))
    # 扩大对照集合：加入满足申报月数的未征税镜像国家
    base_m = [m for m in MONTHS if "2023-01" <= m <= "2026-09"]
    added, skipped = [], []
    for iso in EXTRA_UNTAXED:
        t = unit_table(w, iso)
        tabs[iso] = t
        obs = int((~t.loc[base_m].isna().all(axis=1)).sum())
        (added if obs >= MIN_OBS else skipped).append((iso, obs))
    cs = ne + [i for i, _ in added]
    add(f"加入插混几乎为零的市场（{NN}国 + " + "、".join(i for i, _ in added) + "）", cs, pooled_coefs(tabs, cs, s_eu))
    pd.DataFrame({"国家": [i for i, _ in added] + [i for i, _ in skipped], "申报月数(共45)": [o for _, o in added] + [o for _, o in skipped],
                  "是否加入": [True] * len(added) + [False] * len(skipped)}).to_csv(TABLES / "ext_pooled_robust_added.csv", index=False, encoding="utf-8-sig")

    # 镜像数据低单价清洗：纯电单车金额（value_usd_cif / qty）低于 3500 美元的记录剔除
    m = pd.read_csv(CLEAN / "mirror_imports_from_china.csv", keep_default_na=False, na_values=[""])
    m = m[m["powertrain"].isin(["BEV", "PHEV"]) & (m["qty_unit"] == 5) & (m["qty"] > 0)].copy()
    m["p"] = m["value_usd_cif"] / m["qty"]
    low = (m["powertrain"] == "BEV") & (m["p"] < MIRROR_MIN_UNIT_BEV)
    rem = []
    for iso in ne:
        g = m[(m["reporter_iso3"] == iso) & (m["powertrain"] == "BEV")]
        gl = g[g["p"] < MIRROR_MIN_UNIT_BEV]
        g23 = g[g["time"] >= "2023-01"]
        rem.append({"进口国": iso, "纯电记录数": len(g), "剔除记录数": len(gl), "纯电总辆数": g["qty"].sum(), "剔除辆数": gl["qty"].sum(),
                    "剔除比例": gl["qty"].sum() / g["qty"].sum(), "2023-01起剔除比例": g23[g23["p"] < MIRROR_MIN_UNIT_BEV]["qty"].sum() / g23["qty"].sum()})
    pd.DataFrame(rem).to_csv(TABLES / "ext_mirror_lowprice_removed.csv", index=False, encoding="utf-8-sig")
    wc = m[~low].pivot_table(index=["reporter_iso3", "time"], columns="powertrain", values="qty", aggfunc="sum")
    tabs_c = {iso: unit_table(wc, iso) for iso in ne}
    add(f"镜像低单价清洗（纯电单价 < 3500 美元剔除）后的{NN}国合并", ne, pooled_coefs(tabs_c, ne, s_eu))
    df = pd.DataFrame(rows)
    df.to_csv(TABLES / "ext_pooled_robust.csv", index=False, encoding="utf-8-sig")
    return df, pd.DataFrame(rem), skipped


def main():
    ann = annual_table()
    po, pdst = load_panels()
    b = bundle(po, pdst, "main", "q")
    w = load_mirror()

    # ---- 国家选择 ----
    sh24 = china_phev_share(2024)
    base_m = [m for m in MONTHS if "2023-01" <= m <= "2026-09"]
    sel_rows, tabs = [], {}
    for iso in sorted(w.index.get_level_values(0).unique()):
        t = unit_table(w, iso)
        obs = int((~t.loc[base_m].isna().all(axis=1)).sum())
        mean24 = float(t.loc[[f"2024-{i:02d}" for i in range(1, 13)]].fillna(0).sum(axis=1).mean())
        if iso in CANDIDATES_EUR + CANDIDATES_NE:
            grp = "欧洲未征税" if iso in CANDIDATES_EUR else "非欧洲未征税"
            if mean24 < MIN_MEAN24:
                inc, why = False, f"2024 年月均 BEV+PHEV 不足 {MIN_MEAN24} 辆"
            elif obs < MIN_OBS:
                inc, why = False, f"申报月份不足（{obs}/45）"
            elif iso in CANDIDATES_NE and not (sh24.get(iso, np.nan) >= MIN_PHEV_SHARE24):
                inc, why = False, f"中国插混几乎不进入：中国自报 2024 年插混占比 {sh24.get(iso, np.nan):.4f}，低于 {MIN_PHEV_SHARE24:.0%}"
            else:
                inc, why = True, "纳入"
        elif iso in POLICY_EXCLUDED:
            grp, inc, why = "不纳入", False, "有自身政策冲击，或插混几乎为 0"
        elif iso == "GBR":
            grp, inc, why = "欧洲未征税", False, "镜像数据不用，改用 HMRC（与主分析一致，已纳入）"
        else:
            grp, inc, why = "不纳入", False, "不在候选名单"
        sel_rows.append({"进口国": iso, "分组": grp, "2024年月均BEV+PHEV": mean24, "2023-01至2026-09申报月数(共45)": obs,
                         "中国自报2024年插混占比": float(sh24.get(iso, np.nan)), "纳入": inc, "说明": why})
        tabs[iso] = t
    sel = pd.DataFrame(sel_rows).sort_values("2024年月均BEV+PHEV", ascending=False)
    sel.to_csv(TABLES / "ext_country_selection.csv", index=False, encoding="utf-8-sig")
    # 各候选国中国自报 2024 年插混占比（2023 年一并列出）
    sh23 = china_phev_share(2023)
    cand = CANDIDATES_EUR + CANDIDATES_NE + ["NOR", "JPN", "KOR", "THA", "IDN", "IND", "MEX", "BRA", "TUR", "CAN", "USA", "RUS"]
    pd.DataFrame({"国家": cand, "中国自报2023年插混占比": [float(sh23.get(i, np.nan)) for i in cand], "中国自报2024年插混占比": [float(sh24.get(i, np.nan)) for i in cand],
                  "是否不低于1%": [bool(sh24.get(i, np.nan) >= MIN_PHEV_SHARE24) for i in cand]}).to_csv(
        TABLES / "ext_phev_share24_screen.csv", index=False, encoding="utf-8-sig")
    ne = [r["进口国"] for _, r in sel.iterrows() if r["纳入"] and r["进口国"] in CANDIDATES_NE]
    eur = [r["进口国"] for _, r in sel.iterrows() if r["纳入"] and r["进口国"] in CANDIDATES_EUR]
    print("非欧洲未征税：", ne, " 欧洲未征税（镜像）：", eur, "+ 英国（HMRC）")

    # ---- 各国占比序列 ----
    S = {"EU": share(b["EU"][["BEV", "PHEV"]]), "GBR": share(b["UK"][["BEV", "PHEV"]])}
    T = {"EU": b["EU"][["BEV", "PHEV"]], "GBR": b["UK"][["BEV", "PHEV"]]}
    for iso in eur + ne:
        T[iso] = tabs[iso]
        S[iso] = share(tabs[iso])
    ph = pd.Series([phase_of(m) for m in MONTHS], index=MONTHS)
    bm = [m for m in MONTHS if "2023-01" <= m <= "2023-09"]
    rows = []
    for iso, s in S.items():
        base = s.loc[bm].mean()
        d1 = s.loc[ph[ph == "D1"].index].mean()
        d2 = s.loc[ph[ph == "D2"].index].mean()
        m24 = float(T[iso].loc[[f"2024-{i:02d}" for i in range(1, 13)]].fillna(0).sum(axis=1).mean())
        rows.append({"市场": "欧盟" if iso == "EU" else NAME_CN.get(iso, iso), "iso": iso, "基准期平均占比": base, "D1平均占比": d1, "D2平均占比": d2,
                     "Δs(D1)": d1 - base, "Δs(D2)": d2 - base, "2024年月均BEV+PHEV": m24,
                     "数据来源": "Comext 主方法" if iso == "EU" else "HMRC" if iso == "GBR" else "进口国自报（镜像）"})
    rk = pd.DataFrame(rows)
    rk["名次(D1)"] = rk["Δs(D1)"].rank(ascending=False).astype(int)
    rk["名次(D2)"] = rk["Δs(D2)"].rank(ascending=False).astype(int)
    rk = rk.sort_values("Δs(D1)", ascending=False)
    rk.to_csv(TABLES / "ext_rank.csv", index=False, encoding="utf-8-sig")
    n = len(rk)
    f0 = lambda v: f"{v:,.0f}".replace(",", r"{,}")  # noqa: E731
    lines = [r"\begin{tabular}{lcccccc}", r"\toprule", r"市场 & $\Delta s$（D1） & 名次 & $\Delta s$（D2） & 名次 & \makecell{2024 年月均\\BEV+PHEV} & 数据来源 \\", r"\midrule"]
    for _, r in rk.iterrows():
        nm = r"\textbf{" + r["市场"] + "}" if r["iso"] == "EU" else r["市场"]
        lines.append(f"{nm} & {r['Δs(D1)']:.3f} & {r['名次(D1)']}/{n} & {r['Δs(D2)']:.3f} & {r['名次(D2)']}/{n} & {f0(r['2024年月均BEV+PHEV'])} & {r['数据来源']} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    (TABLES / "ext_rank.tex").write_text("\n".join(lines) + "\n", encoding="utf-8")

    # ---- 合并对照回归 ----
    ne_pool, ne_n = pool([tabs[i] for i in ne])
    all_pool, all_n = pool([tabs[i] for i in ne + eur] + [b["UK"][["BEV", "PHEV"]]])
    s_ne, s_all = share(ne_pool), share(all_pool)
    s_eu = S["EU"]
    series = {"s_EU − s_NE（非欧洲未征税合并）": s_eu - s_ne, "s_EU − s_ALL（英国+瑞士+非欧洲未征税合并）": s_eu - s_all}
    rows = []
    for spec in ["split", "merged"]:
        for nm, y in series.items():
            res, _ = ts_reg(y, spec)
            rows += tidy(res, "扩展：合并对照", spec, nm)
    pr = pd.DataFrame(rows)
    pr.to_csv(TABLES / "ext_pooled.csv", index=False, encoding="utf-8-sig")
    lines = [r"\begin{tabular}{lcccccc}", r"\toprule", "结果变量 & " + " & ".join(PHASE_CN[t] for t in ["A", "P", "D1", "D2"]) + r" & 样本量 & $R^2$ \\", r"\midrule"]
    for nm in series:
        sub = pr[(pr["设定"] == "split") & (pr["结果变量"] == nm)].set_index("阶段")
        r1, r2 = [TEXN(nm)], [""]
        for t in ["A", "P", "D1", "D2"]:
            r1.append(fmt(sub.loc[t, "系数"], 3) + stars(sub.loc[t, "p"])); r2.append("(" + fmt(sub.loc[t, "标准误"], 3) + ")")
        r1 += [str(int(sub["样本量"].iloc[0])), fmt(sub["R2"].iloc[0], 3)]; r2 += ["", ""]
        lines += [" & ".join(r1) + r" \\", " & ".join(r2) + r" \\"]
    lines += [r"\midrule", r"\multicolumn{7}{l}{合并终裁后（D）版本} \\"]
    for nm in series:
        sub = pr[(pr["设定"] == "merged") & (pr["结果变量"] == nm)].set_index("阶段")
        r1 = [TEXN(nm)] + [fmt(sub.loc[t, "系数"], 3) + stars(sub.loc[t, "p"]) for t in ["A", "P", "D"]]
        r2 = [""] + ["(" + fmt(sub.loc[t, "标准误"], 3) + ")" for t in ["A", "P", "D"]]
        lines += [" & ".join(r1) + r" & & \\", " & ".join(r2) + r" & & \\"]
    lines += [r"\bottomrule", r"\end{tabular}"]
    (TABLES / "ext_pooled.tex").write_text("\n".join(lines) + "\n", encoding="utf-8")

    # 合并对照的构成信息
    info = pd.DataFrame({"非欧洲合并_当月申报国数": ne_n, "全部合并_当月申报国数": all_n})
    info.to_csv(TABLES / "ext_pool_composition.csv", encoding="utf-8-sig")

    # ---- 图 5：季度插混占比四条线 ----
    q = pd.PeriodIndex(MONTHS, freq="M").asfreq("Q").astype(str)

    def qshare(df):
        g = df[["BEV", "PHEV"]].fillna(0.0).groupby(q).sum()
        return (g["PHEV"] / (g["BEV"] + g["PHEV"])).where(g["BEV"] + g["PHEV"] > 0)

    lines4 = [("中国→欧盟", qshare(b["CN"][["BEV", "PHEV"]]), COL["CN_EU"], 1.5, "o"),
              ("中国→英国", qshare(b["UK"][["BEV", "PHEV"]]), COL["CN_UK"], 1.3, "s"),
              ("中国→非欧洲未征税市场", qshare(ne_pool), COL["NONEU"], 1.3, "^"),
              ("其他来源国→欧盟", qshare(b["CT"][["BEV", "PHEV"]]), COL["CTRL_EU"], 1.1, "D")]
    fig, ax = new_fig((6.2, 3.0))
    add_phases(ax, "date")
    items = []
    for z, (lab, s, c, lw, mk) in enumerate(reversed(lines4), start=2):
        xs = pd.PeriodIndex(s.index, freq="Q").start_time + pd.Timedelta(days=45)
        ax.plot(xs, s.values, color=c, lw=lw, marker=mk, ms=3.4, mfc=c, mec="white", mew=0.6, zorder=z)
        items.append((s.dropna().iloc[-1], lab, c))
    date_axis(ax)
    ax.set_ylim(0, 0.6)
    ax.yaxis.set_major_locator(mtk.MultipleLocator(0.2))
    ax.yaxis.set_major_formatter(mtk.FuncFormatter(lambda v, _: f"{v * 100:.0f}%"))
    unit_label(ax, "插混占比")
    label_ends(ax, items)
    save_fig(fig, "fig5_ext_destinations")
    plt.close(fig)
    qdf = pd.DataFrame({lab: s for lab, s, *_ in lines4})
    qdf.index.name = "季度"
    qdf.to_csv(TABLES / "ext_quarterly_share.csv", encoding="utf-8-sig")

    # ---- 附录图：排名棒棒糖图（两个面板各自按本面板数值从大到小排序）----
    fig, axes = new_fig((6.2, 3.1), nrows=1, ncols=2)
    for ax, col, ttl in zip(axes, ["Δs(D1)", "Δs(D2)"], ["终裁后第一阶段", "终裁后第二阶段"]):
        sub = rk.sort_values(col, ascending=False).reset_index(drop=True)
        n = len(sub)
        ax.grid(axis="y", visible=False)
        ax.grid(axis="x", visible=True)
        ax.axvline(0, color=AXIS, lw=0.8, zorder=1)
        for i, r in sub.iterrows():
            yy, v, eu = n - 1 - i, r[col], r["iso"] == "EU"
            ax.hlines(yy, 0, v, color=NAVY if eu else "#d3d1cb", lw=1.6, zorder=2)
            ax.scatter([v], [yy], s=40 if eu else 26, color=NAVY if eu else "#9a9a9a", edgecolor="white", linewidth=0.6, zorder=3)
            # 正值写在圆点右侧，负值写在圆点左侧（横轴下限留出了标签空间）
            left = v < 0
            ax.annotate(f"{v:.2f}".replace("-", "−"), xy=(v, yy),
                        xytext=(-5 if left else 5, 0), textcoords="offset points",
                        ha="right" if left else "left", va="center", fontsize=7.2,
                        color=NAVY if eu else MUTED, fontweight="bold" if eu else "normal")
        ax.set_yticks(range(n))
        ax.set_yticklabels(sub["市场"].tolist()[::-1])
        for lab, nm in zip(ax.get_yticklabels(), sub["市场"].tolist()[::-1]):
            if nm == "欧盟":
                lab.set_color(NAVY)
                lab.set_fontweight("bold")
        ax.set_ylim(-0.7, n - 0.3)
        ax.set_xlim(-0.36, 0.72)
        ax.set_xticks([-0.2, 0, 0.2, 0.4, 0.6])
        ax.set_xticklabels(["−0.2", "0", "0.2", "0.4", "0.6"])
        ax.set_title(ttl, loc="left", fontsize=8.5, fontweight="bold", color=INK)
    fig.supxlabel("插混占比相对基准期的变化", fontsize=8, color=INK2)
    save_fig(fig, "figA2_ext_rank_dotplot")
    plt.close(fig)

    rb, rem, skipped = robust_checks(w, tabs, ne, s_eu, sel)
    pd.set_option("display.width", 250)
    print(rb.round(3).to_string(index=False))
    print(rem.round(4).to_string(index=False))
    print("未加入（申报月数不足）：", skipped)
    print(qdf.loc["2025Q1":].round(3).to_string())
    print(sel.to_string(index=False))
    print(rk.round(3).to_string(index=False))
    print(pr[pr["设定"] == "split"][["结果变量", "阶段", "系数", "标准误", "p"]].round(3).to_string(index=False))
    print(pr[pr["设定"] == "merged"][["结果变量", "阶段", "系数", "标准误", "p"]].round(3).to_string(index=False))
    print(ann[ann["iso"].isin(["EU", "GBR", "W00", "XEU", "AUS", "CHE"])].pivot(index="目的地", columns="年份", values="插混占比").round(3))


if __name__ == "__main__":
    main()
