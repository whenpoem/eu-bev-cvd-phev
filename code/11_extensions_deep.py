# -*- coding: utf-8 -*-
"""扩展分析（五项新机制与方法检验）：
  1. 价格与单车金额传导（CIF Unit Value DID 与无汇率三重差分）：检验是否存在欧盟特有降价/质量降级，并与 Ke (2026) 对比。
  2. 全球 208 国分税制贸易偏转检验（Bown & Crowley 2007）：区分欧盟、英国、其他 6 个加税国与其余约 174 个未征税市场。
  3. 合成控制法（SCM）与空间置换推断（Abadie et al. 2010）：应对单处理单位推断与非欧洲对照权重争议。
  4. 欧盟 27 国进境口岸重构（HHI）与规避渠道排查：二手纯电（8703 80 90）、低单价电动微车、第三国转口/建厂来源国。
  5. 四动力全景份额分解（BEV/PHEV/HEV/ICE）与 2024-10 抢运库存消化期检验。

运行方式：在 code/ 目录下运行 `python 11_extensions_deep.py`，仅依赖仓库内 data/clean/，可独立复现。
输出：output/tables/ext2_*.csv、output/figures/fig6_*.pdf/png 至 fig9_*.pdf/png、output/extensions_new_summary.md。
"""
import sys
from pathlib import Path

import matplotlib.dates as mdates
import matplotlib.ticker as mtk
import numpy as np
import pandas as pd
from scipy.optimize import minimize

sys.path.insert(0, str(Path(__file__).resolve().parent))
from analysis_utils import (  # noqa: E402
    AXIS, CLEAN, COL, CONTROLS, GRAY, INK, INK2, MAIN_START, MONTHS, MUTED, NAVY, NAVY_TINT,
    OUT, TABLES, TEAL, TERRA, add_phases, bundle, date_axis, label_ends, load_panels, month_x,
    new_fig, phase_of, save_fig, setup_mpl, stars, tidy, ts_reg, unit_label,
)

plt = setup_mpl()
MS = [m for m in MONTHS if m >= MAIN_START]
EU27_ISO3 = {
    "AUT", "BEL", "BGR", "HRV", "CYP", "CZE", "DNK", "EST", "FIN", "FRA", "DEU", "GRC", "HUN", "IRL",
    "ITA", "LVA", "LTU", "LUX", "MLT", "NLD", "POL", "PRT", "ROU", "SVK", "SVN", "ESP", "SWE",
}
TARIFF_CTRY6 = {"USA", "CAN", "BRA", "TUR", "MEX", "RUS"}


def _run_reg_rows(series_dict, module_name):
    rows = []
    for nm, y in series_dict.items():
        res, _ = ts_reg(y, "split")
        rows += tidy(res, module_name, "split", nm)
    return pd.DataFrame(rows)


def _fmt_cell(r):
    return f"{r['系数']:+.3f}{stars(r['p'])}（{r['标准误']:.3f}；p={r['p']:.3f}）"


def _md_table(headers, rows):
    out = ["| " + " | ".join(headers) + " |", "|" + "|".join(["---"] * len(headers)) + "|"]
    out += ["| " + " | ".join(str(x) for x in r) + " |" for r in rows]
    return "\n".join(out)


# ==============================================================================
# 模块 1：价格与单车金额传导（CIF Unit Value DID & FX-Free DDD）
# ==============================================================================
def module_unit_value(b_q, b_v, m_raw):
    uv = {k: (b_v[k] / b_q[k]).replace([np.inf, -np.inf], np.nan) for k in ("CN", "CT", "EU", "UK", "OT", "UKO")}
    # 5 个无 100% 估算且无大额低价异常的非欧洲市场（AUS, JPN, CHL, NZL, COL）构造镜像美元单价
    m_v = m_raw[(m_raw["qty_unit"] == 5) & (m_raw["qty"] > 0) &
                (m_raw["reporter_iso3"].isin(["AUS", "JPN", "CHL", "NZL", "COL"]))].copy()
    m_uv = m_v.groupby(["time", "powertrain"])[["qty", "value_usd_cif"]].sum().unstack()
    uv_ne_bev = (m_uv["value_usd_cif"]["BEV"] / m_uv["qty"]["BEV"]).reindex(MONTHS)
    uv_ne_phev = (m_uv["value_usd_cif"]["PHEV"] / m_uv["qty"]["PHEV"]).reindex(MONTHS)

    series = {
        "来源国对照 ln(UV_BEV)：CN − O6（欧元）": np.log(uv["CN"]["BEV"]) - np.log(uv["CT"]["BEV"]),
        "来源国对照 ln(UV_PHEV)：CN − O6（欧元）": np.log(uv["CN"]["PHEV"]) - np.log(uv["CT"]["PHEV"]),
        "来源国对照 ln(UV_HEV)：CN − O6（欧元）": np.log(uv["CN"]["HEV"]) - np.log(uv["CT"]["HEV"]),
        "来源国对照 ln(UV_ICE)：CN − O6（欧元）": np.log(uv["CN"]["ICE"]) - np.log(uv["CT"]["ICE"]),
        "欧盟内相对价差三重差分 ln(UV_BEV/PHEV)：CN − O6": (
            (np.log(uv["CN"]["BEV"]) - np.log(uv["CN"]["PHEV"])) -
            (np.log(uv["CT"]["BEV"]) - np.log(uv["CT"]["PHEV"]))
        ),
        "目的地对照 ln(UV_BEV)：EU(€) − UK(£)": np.log(uv["EU"]["BEV"]) - np.log(uv["UK"]["BEV"]),
        "目的地对照 ln(UV_PHEV)：EU(€) − UK(£)": np.log(uv["EU"]["PHEV"]) - np.log(uv["UK"]["PHEV"]),
        "无汇率三重差分 ln(UV_BEV/PHEV)：EU − UK": (
            (np.log(uv["EU"]["BEV"]) - np.log(uv["EU"]["PHEV"])) -
            (np.log(uv["UK"]["BEV"]) - np.log(uv["UK"]["PHEV"]))
        ),
        "无汇率三重差分 ln(UV_BEV/PHEV)：EU − 非欧洲洁净5国": (
            (np.log(uv["EU"]["BEV"]) - np.log(uv["EU"]["PHEV"])) -
            (np.log(uv_ne_bev) - np.log(uv_ne_phev))
        ),
    }
    reg_df = _run_reg_rows(series, "扩展1：单车金额传导")
    reg_df.to_csv(TABLES / "ext2_unit_value_regs.csv", index=False, encoding="utf-8-sig")

    # 分阶段均价表
    ph = pd.Series([phase_of(m) for m in MS], index=MS)
    mean_rows = []
    for p_lbl in ("pre", "A", "P", "D1", "D2"):
        idx = ph[ph == p_lbl].index
        mean_rows.append({
            "阶段": p_lbl,
            "CN_EU_BEV(€)": uv["CN"].loc[idx, "BEV"].mean(),
            "O6_EU_BEV(€)": uv["CT"].loc[idx, "BEV"].mean(),
            "CN_UK_BEV(£)": uv["UK"].loc[idx, "BEV"].mean(),
            "CN_EU_PHEV(€)": uv["CN"].loc[idx, "PHEV"].mean(),
            "O6_EU_PHEV(€)": uv["CT"].loc[idx, "PHEV"].mean(),
            "CN_UK_PHEV(£)": uv["UK"].loc[idx, "PHEV"].mean(),
            "NE5_BEV($)": uv_ne_bev.loc[idx].mean(),
            "NE5_PHEV($)": uv_ne_phev.loc[idx].mean(),
        })
    mean_df = pd.DataFrame(mean_rows)
    mean_df.to_csv(TABLES / "ext2_unit_value_means.csv", index=False, encoding="utf-8-sig")

    # 图 6：基准期归一化（2023Q1–Q3 = 100）后的季度单价指数对比（BEV vs PHEV，EU vs UK vs O6）
    q = pd.PeriodIndex(MONTHS, freq="M").asfreq("Q").astype(str)
    base_qs = ["2023Q1", "2023Q2", "2023Q3"]

    def q_uv_idx(v_ser, q_ser):
        gv = v_ser.groupby(q).sum()
        gq = q_ser.groupby(q).sum()
        u = (gv / gq).where(gq > 0)
        return u / u.loc[base_qs].mean() * 100.0

    fig, axes = new_fig((6.6, 3.1), nrows=1, ncols=2, sharey=True)
    panels = [
        (axes[0], "BEV", "(a) 纯电单车金额指数（征税品，2023Q1–Q3=100）"),
        (axes[1], "PHEV", "(b) 插混单车金额指数（未征税品，2023Q1–Q3=100）"),
    ]
    for ax, pt, ttl in panels:
        add_phases(ax, "date", labels=False)
        ax.axhline(100, color=AXIS, lw=0.7, ls="--", zorder=1)
        items = []
        for lab, k, col, lw, mk in [
            ("其他→欧盟", "CT", GRAY, 1.1, "D"),
            ("中国→英国", "UK", TERRA, 1.3, "s"),
            ("中国→欧盟", "CN", NAVY, 1.5, "o"),
        ]:
            s = q_uv_idx(b_v[k][pt], b_q[k][pt]).loc["2022Q1":]
            xs = pd.PeriodIndex(s.index, freq="Q").start_time + pd.Timedelta(days=45)
            ax.plot(xs, s.values, color=col, lw=lw, marker=mk, ms=2.8, mfc=col, mec="white", mew=0.5)
            items.append((s.dropna().iloc[-1], lab, col))
        ax.set_xlim(pd.Timestamp("2022-01-01"), pd.Timestamp("2026-10-01"))
        ax.xaxis.set_major_locator(mdates.YearLocator())
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
        ax.set_ylim(45, 138)
        ax.set_title(ttl, loc="left", fontsize=8.3, fontweight="bold", color=INK, pad=8)
        if pt == "PHEV":
            label_ends(ax, items, fontsize=7.6)
    save_fig(fig, "fig6_unit_value_did")
    plt.close(fig)
    return reg_df, mean_df


# ==============================================================================
# 模块 2：全球 208 国分税制贸易偏转检验（Bown & Crowley 2007）
# ==============================================================================
def module_global_deflection():
    ann = pd.read_csv(CLEAN / "china_exports_annual.csv", keep_default_na=False)
    ann = ann[(ann["qty_unit"] == 5) & (ann["partner_iso3"] != "W00")].copy()
    ann["region"] = np.where(
        ann["partner_iso3"].isin(EU27_ISO3), "欧盟27国（纯电加税）",
        np.where(ann["partner_iso3"] == "GBR", "英国（未加税）",
                 np.where(ann["partner_iso3"].isin(TARIFF_CTRY6), "其他6个加税大国", "其余约174个未征税市场"))
    )
    order = ["欧盟27国（纯电加税）", "英国（未加税）", "其余约174个未征税市场", "其他6个加税大国"]
    piv = ann[ann["powertrain"].isin(["BEV", "PHEV", "HEV", "ICE_petrol", "ICE_diesel"])].pivot_table(
        index=["region", "time"], columns="powertrain", values="qty", aggfunc="sum"
    ).fillna(0.0)
    piv["ICE"] = piv.get("ICE_petrol", 0.0) + piv.get("ICE_diesel", 0.0)
    piv["PHEV_share"] = piv["PHEV"] / (piv["BEV"] + piv["PHEV"])
    piv["EV_total"] = piv["BEV"] + piv["PHEV"]
    out = piv.reset_index()
    out["region_ord"] = out["region"].map({r: i for i, r in enumerate(order)})
    out = out.sort_values(["region_ord", "time"]).drop(columns="region_ord")
    out.to_csv(TABLES / "ext2_global_deflection.csv", index=False, encoding="utf-8-sig")

    # 2023 -> 2025 汇总对比
    srows = []
    for reg in order:
        g = out[out["region"] == reg].set_index("time")
        b23, b25 = g.loc[2023, "BEV"], g.loc[2025, "BEV"]
        p23, p25 = g.loc[2023, "PHEV"], g.loc[2025, "PHEV"]
        h23, h25 = g.loc[2023, "HEV"], g.loc[2025, "HEV"]
        sh23, sh25 = g.loc[2023, "PHEV_share"], g.loc[2025, "PHEV_share"]
        srows.append({
            "区域": reg, "2023_BEV": b23, "2025_BEV": b25, "BEV增速(%)": (b25 / b23 - 1) * 100,
            "2023_PHEV": p23, "2025_PHEV": p25, "2023_HEV": h23, "2025_HEV": h25,
            "2023_插混占比": sh23, "2025_插混占比": sh25, "插混占比变化(pp)": (sh25 - sh23) * 100,
        })
    sdf = pd.DataFrame(srows)
    sdf.to_csv(TABLES / "ext2_global_deflection_summary.csv", index=False, encoding="utf-8-sig")

    # 图 7：左图 BEV 2023->2025 增速（贸易偏转），右图插混占比变化（全球同步转型）
    fig, axes = new_fig((6.4, 2.8), nrows=1, ncols=2)
    labels_short = ["欧盟27国\n（纯电加税）", "英国\n（未加税）", "其余174国\n（未征税）", "其他6个\n加税大国"]
    cols = [NAVY, TERRA, TEAL, GRAY]
    x = np.arange(len(order))

    ax = axes[0]
    vals = sdf["BEV增速(%)"].values
    bars = ax.bar(x, vals, color=cols, width=0.55)
    ax.axhline(0, color=AXIS, lw=0.8)
    for b_, v in zip(bars, vals):
        ax.text(b_.get_x() + b_.get_width() / 2, v + (3 if v >= 0 else -7), f"{v:+.1f}%",
                ha="center", va="bottom" if v >= 0 else "top", fontsize=7.6, color=INK, fontweight="bold")
    ax.set_xticks(x)
    ax.set_xticklabels(labels_short, fontsize=7.5)
    ax.set_ylim(-20, 118)
    ax.set_title("(a) 中国纯电出口增速（%，2023→2025）", loc="left", fontsize=8.3, fontweight="bold", color=INK, pad=8)

    ax = axes[1]
    vals2 = sdf["插混占比变化(pp)"].values
    bars2 = ax.bar(x, vals2, color=cols, width=0.55)
    for b_, v in zip(bars2, vals2):
        ax.text(b_.get_x() + b_.get_width() / 2, v + 0.8, f"+{v:.1f}",
                ha="center", va="bottom", fontsize=7.6, color=INK, fontweight="bold")
    ax.set_xticks(x)
    ax.set_xticklabels(labels_short, fontsize=7.5)
    ax.set_ylim(0, 36)
    ax.set_title("(b) 插混占比上升幅度（百分点，2023→2025）", loc="left", fontsize=8.3, fontweight="bold", color=INK, pad=8)

    save_fig(fig, "fig7_global_deflection")
    plt.close(fig)
    return sdf


# ==============================================================================
# 模块 3：合成控制法（SCM）与空间置换推断（Abadie et al. 2010）
# ==============================================================================
def _fit_scm(Y1_pre, Y0_pre):
    k = Y0_pre.shape[1]
    res = minimize(
        lambda w: float(np.mean((Y1_pre - Y0_pre @ w) ** 2)),
        np.ones(k) / k,
        bounds=[(0.0, 1.0)] * k,
        constraints={"type": "eq", "fun": lambda w: float(np.sum(w) - 1.0)},
    )
    return res.x


def module_scm(b_q, m_raw):
    m_c = m_raw[m_raw["powertrain"].isin(["BEV", "PHEV"]) & (m_raw["qty_unit"] == 5) & (m_raw["qty"] > 0)]
    w_m = m_c.pivot_table(index=["reporter_iso3", "time"], columns="powertrain", values="qty", aggfunc="sum")

    def get_share(iso):
        if iso == "EU":
            df_ = b_q["EU"][["BEV", "PHEV"]]
        elif iso == "GBR":
            df_ = b_q["UK"][["BEV", "PHEV"]]
        else:
            g = w_m.loc[iso].reindex(MONTHS)
            for c in ("BEV", "PHEV"):
                if c not in g.columns:
                    g[c] = np.nan
            both_na = g[["BEV", "PHEV"]].isna().all(axis=1)
            df_ = g[["BEV", "PHEV"]].fillna(0.0)
            df_[both_na] = np.nan
        den = df_["BEV"] + df_["PHEV"]
        return (df_["PHEV"] / den).where(den > 0)

    pools = [
        ("洁净未征税6国（GBR,CHE,AUS,JPN,CHL,NZL）", ["GBR", "CHE", "AUS", "JPN", "CHL", "NZL"]),
        ("洁净非欧洲4国（AUS,JPN,CHL,NZL）", ["AUS", "JPN", "CHL", "NZL"]),
        ("含以色列与哥伦比亚非欧洲7国（AUS,ISR,JPN,PHL,CHL,NZL,COL）", ["AUS", "ISR", "JPN", "PHL", "CHL", "NZL", "COL"]),
    ]
    windows = [("立案前匹配（2023-01至2023-09）", "2023-09"), ("征税前匹配（2023-01至2024-06）", "2024-06")]

    sum_rows, ser_rows, plac_rows = [], [], []
    plot_cache = {}
    for pname, donors in pools:
        S_df = pd.DataFrame({iso: get_share(iso) for iso in ["EU"] + donors}).loc[MS]
        S_fill = S_df.interpolate(limit_direction="both")
        for wname, m_end in windows:
            m_idx = [m for m in MS if m <= m_end]
            d1_idx = [m for m in MS if phase_of(m) == "D1"]
            d2_idx = [m for m in MS if phase_of(m) == "D2"]
            post_idx = d1_idx + d2_idx

            w = _fit_scm(S_fill.loc[m_idx, "EU"].values, S_fill.loc[m_idx, donors].values)
            synth = pd.Series(S_fill[donors].values @ w, index=MS)
            gap = S_fill["EU"] - synth
            pre_rmspe = float(np.sqrt(np.mean(gap.loc[m_idx] ** 2)))
            post_rmspe = float(np.sqrt(np.mean(gap.loc[post_idx] ** 2)))
            ratio_eu = post_rmspe / max(pre_rmspe, 1e-6)

            # 空间置换
            ratios = {"EU": ratio_eu}
            plac_gaps = {"EU": gap}
            for d_iso in donors:
                oth = [u for u in ["EU"] + donors if u != d_iso]
                wp = _fit_scm(S_fill.loc[m_idx, d_iso].values, S_fill.loc[m_idx, oth].values)
                gp = S_fill[d_iso] - pd.Series(S_fill[oth].values @ wp, index=MS)
                r_pre = float(np.sqrt(np.mean(gp.loc[m_idx] ** 2)))
                r_post = float(np.sqrt(np.mean(gp.loc[post_idx] ** 2)))
                ratios[d_iso] = r_post / max(r_pre, 1e-6)
                plac_gaps[d_iso] = gp
                plac_rows.append({"对照池": pname, "匹配窗口": wname, "处理单位": d_iso,
                                  "pre_RMSPE": r_pre, "post_RMSPE": r_post, "RMSPE比值": ratios[d_iso],
                                  "D1均值缺口": float(gp.loc[d1_idx].mean()), "D2均值缺口": float(gp.loc[d2_idx].mean())})
            plac_rows.append({"对照池": pname, "匹配窗口": wname, "处理单位": "EU",
                              "pre_RMSPE": pre_rmspe, "post_RMSPE": post_rmspe, "RMSPE比值": ratio_eu,
                              "D1均值缺口": float(gap.loc[d1_idx].mean()), "D2均值缺口": float(gap.loc[d2_idx].mean())})
            rank_eu = sum(v >= ratio_eu for v in ratios.values())
            w_str = "; ".join(f"{c}:{wt:.2f}" for c, wt in zip(donors, w) if wt >= 0.01)
            sum_rows.append({
                "对照池": pname, "匹配窗口": wname, "合成权重": w_str,
                "匹配期RMSPE": pre_rmspe, "终裁后RMSPE": post_rmspe, "RMSPE比值": ratio_eu,
                "置换名次": f"{rank_eu}/{len(ratios)}", "置换p值": rank_eu / len(ratios),
                "D1均值缺口": float(gap.loc[d1_idx].mean()), "D2均值缺口": float(gap.loc[d2_idx].mean()),
            })
            if wname.startswith("征税前"):
                for m in MS:
                    ser_rows.append({"对照池": pname, "time": m, "EU": float(S_fill.loc[m, "EU"]),
                                     "Synthetic_EU": float(synth.loc[m]), "Gap": float(gap.loc[m])})
                plot_cache[pname] = (S_fill["EU"], synth, plac_gaps, rank_eu, len(ratios))

    sum_df = pd.DataFrame(sum_rows)
    sum_df.to_csv(TABLES / "ext2_scm_summary.csv", index=False, encoding="utf-8-sig")
    pd.DataFrame(ser_rows).to_csv(TABLES / "ext2_scm_series.csv", index=False, encoding="utf-8-sig")
    pd.DataFrame(plac_rows).to_csv(TABLES / "ext2_scm_placebo.csv", index=False, encoding="utf-8-sig")

    # 图 8：洁净 6 国合成欧盟 vs 实际欧盟（左）+ 空间置换缺口图（右）
    key_plot = "洁净未征税6国（GBR,CHE,AUS,JPN,CHL,NZL）"
    eu_s, syn_s, p_gaps, rk_eu, n_tot = plot_cache[key_plot]
    x = month_x(MS)
    fig, axes = new_fig((6.4, 2.9), nrows=1, ncols=2)

    ax = axes[0]
    add_phases(ax, "date", labels=False)
    ax.plot(x, eu_s.values, color=NAVY, lw=1.5, label="实际欧盟")
    ax.plot(x, syn_s.values, color=TERRA, lw=1.3, ls="--", label="合成欧盟（洁净6国）")
    ax.set_xlim(pd.Timestamp("2023-01-01"), pd.Timestamp("2026-10-01"))
    ax.xaxis.set_major_locator(mdates.YearLocator())
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    ax.set_ylim(0, 0.58)
    ax.yaxis.set_major_formatter(mtk.FuncFormatter(lambda v, _: f"{v * 100:.0f}%"))
    ax.legend(frameon=True, facecolor="white", framealpha=0.85, edgecolor="none", loc="upper left", fontsize=7.6)
    ax.set_title("(a) 实际欧盟 vs 合成欧盟（插混占比）", loc="left", fontsize=8.3, fontweight="bold", color=INK, pad=8)

    ax = axes[1]
    add_phases(ax, "date", labels=False)
    ax.axhline(0, color=AXIS, lw=0.8)
    for iso, gp in p_gaps.items():
        if iso == "EU":
            continue
        ax.plot(x, gp.values, color="#c8c6be", lw=0.9, zorder=2)
    ax.plot(x, p_gaps["EU"].values, color=NAVY, lw=1.6, zorder=4, label=f"欧盟（置换排名 {rk_eu}/{n_tot}）")
    ax.set_xlim(pd.Timestamp("2023-01-01"), pd.Timestamp("2026-10-01"))
    ax.xaxis.set_major_locator(mdates.YearLocator())
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    ax.set_ylim(-0.35, 0.45)
    ax.yaxis.set_major_formatter(mtk.FuncFormatter(lambda v, _: f"{v * 100:+.0f}%"))
    ax.legend(frameon=True, facecolor="white", framealpha=0.85, edgecolor="none", loc="upper left", fontsize=7.6)
    ax.set_title("(b) 空间置换缺口（灰线为对照国）", loc="left", fontsize=8.3, fontweight="bold", color=INK, pad=8)

    save_fig(fig, "fig8_scm_eu_phev")
    plt.close(fig)
    return sum_df


# ==============================================================================
# 模块 4：欧盟 27 国进境口岸重构（HHI）与规避渠道排查
# ==============================================================================
def module_ports_and_evasion(com, b_q):
    p_months = {"pre": 9, "A": 9, "P": 4, "D1": 8, "D2": 15}
    mem_cn = com[(com["reporter"] != "EU27_2020") & (com["partner"] == "CN") &
                 (com["new_used"] == "new") & (com["powertrain"].isin(["BEV", "PHEV"])) &
                 (com["quantity"] > 0)].copy()
    mem_cn["uv"] = mem_cn["value_eur"] / mem_cn["quantity"]
    mem_cn_clean = mem_cn[mem_cn["uv"] >= 3000].copy()
    mem_cn_clean["phase"] = mem_cn_clean["time"].map(phase_of)

    # 口岸份额变化表
    port_rows = []
    hhi_ser = {}
    for pt in ("BEV", "PHEV"):
        sub = mem_cn_clean[(mem_cn_clean["powertrain"] == pt) & (mem_cn_clean["time"] >= MAIN_START)]
        g = sub.groupby(["reporter", "phase"])["quantity"].sum().unstack(fill_value=0.0)
        for ph_k, nm in p_months.items():
            if ph_k not in g.columns:
                g[ph_k] = 0.0
            g[ph_k] = g[ph_k] / nm
        g["基准份额(%)"] = g["pre"] / g["pre"].sum() * 100
        g["D2份额(%)"] = g["D2"] / g["D2"].sum() * 100
        g["份额变化(pp)"] = g["D2份额(%)"] - g["基准份额(%)"]
        for rep, r in g.sort_values("D2", ascending=False).head(10).iterrows():
            port_rows.append({"动力": pt, "成员国": rep, "基准月均": r["pre"], "D1月均": r["D1"], "D2月均": r["D2"],
                              "基准份额(%)": r["基准份额(%)"], "D2份额(%)": r["D2份额(%)"], "份额变化(pp)": r["份额变化(pp)"]})
        piv = mem_cn_clean[mem_cn_clean["powertrain"] == pt].pivot_table(
            index="time", columns="reporter", values="quantity", aggfunc="sum"
        ).fillna(0.0)
        sh = piv.div(piv.sum(axis=1), axis=0)
        hhi_ser[pt] = (sh ** 2).sum(axis=1).reindex(MONTHS)
    port_df = pd.DataFrame(port_rows)
    port_df.to_csv(TABLES / "ext2_port_shift.csv", index=False, encoding="utf-8-sig")

    # 规避渠道回归：口岸 HHI、二手纯电（8703 80 90）、低单价电动微车（<3000€，剔除丹麦 2026-08 错报）
    eu_used = com[(com["reporter"] == "EU27_2020") & (com["new_used"] == "used") &
                  (com["powertrain"].isin(["BEV", "PHEV"]))].copy()
    u_cn = eu_used[eu_used["partner"] == "CN"].pivot_table(
        index="time", columns="powertrain", values="quantity", aggfunc="sum"
    ).reindex(MONTHS).fillna(0.0)
    u_o6 = eu_used[eu_used["partner"].isin(CONTROLS)].pivot_table(
        index="time", columns="powertrain", values="quantity", aggfunc="sum"
    ).reindex(MONTHS).fillna(0.0)
    low_bev = mem_cn[(mem_cn["powertrain"] == "BEV") & (mem_cn["uv"] < 3000) &
                     ~((mem_cn["reporter"] == "DK") & (mem_cn["time"] == "2026-08"))]
    low_q = low_bev.groupby("time")["quantity"].sum().reindex(MONTHS).fillna(0.0)

    ev_series = {
        "欧盟27国进境口岸集中度 HHI：中国纯电": hhi_ser["BEV"],
        "欧盟27国进境口岸集中度 HHI：中国插混": hhi_ser["PHEV"],
        "二手纯电 ln(1+Q)：中国→欧盟": np.log1p(u_cn["BEV"]),
        "二手纯电来源国对照 ln(1+Q)：CN − O6": np.log1p(u_cn["BEV"]) - np.log1p(u_o6["BEV"]),
        "二手纯电占中国对欧总纯电比例": u_cn["BEV"] / (b_q["CN"]["BEV"] + u_cn["BEV"]),
        "低单价(<3000€)纯电 ln(1+Q)（剔除丹麦2026-08）": np.log1p(low_q),
    }
    ev_df = _run_reg_rows(ev_series, "扩展4：口岸重构与规避渠道")
    ev_df.to_csv(TABLES / "ext2_evasion_regs.csv", index=False, encoding="utf-8-sig")

    # 第三国转口/建厂来源国筛查（EU27 全部非欧盟伙伴）
    eu_members = set(com[com["reporter"] != "EU27_2020"]["reporter"].unique())
    eu_ext = com[(com["reporter"] == "EU27_2020") & (com["new_used"] == "new") &
                 (com["powertrain"].isin(["BEV", "PHEV", "HEV"])) &
                 com["partner"].str.fullmatch(r"[A-Z]{2}") & (~com["partner"].isin(eu_members)) &
                 (com["time"] >= MAIN_START)].copy()
    eu_ext["phase"] = eu_ext["time"].map(phase_of)
    tc_rows = []
    for pt in ("BEV", "PHEV", "HEV"):
        g = eu_ext[eu_ext["powertrain"] == pt].groupby(["partner", "phase"])["quantity"].sum().unstack(fill_value=0.0)
        for ph_k, nm in p_months.items():
            if ph_k not in g.columns:
                g[ph_k] = 0.0
            g[ph_k] = g[ph_k] / nm
        g["D2减基准月均"] = g["D2"] - g["pre"]
        for par, r in g.sort_values("D2", ascending=False).head(12).iterrows():
            tc_rows.append({"动力": pt, "来源国": par, "基准月均": r["pre"], "D1月均": r["D1"], "D2月均": r["D2"],
                            "D2减基准月均": r["D2减基准月均"]})
    tc_df = pd.DataFrame(tc_rows)
    tc_df.to_csv(TABLES / "ext2_third_country_rerouting.csv", index=False, encoding="utf-8-sig")
    return port_df, ev_df, tc_df, hhi_ser


# ==============================================================================
# 模块 5：四动力全景份额分解与 2024-10 抢运库存消化检验
# ==============================================================================
def module_full_mix_and_frontloading(b_q, hhi_ser):
    tot_cn = b_q["CN"][["BEV", "PHEV", "HEV", "ICE"]].sum(axis=1)
    tot_ct = b_q["CT"][["BEV", "PHEV", "HEV", "ICE"]].sum(axis=1)
    mix_series = {}
    for pt, cn_nm in (("BEV", "纯电"), ("PHEV", "插混"), ("HEV", "普通混动"), ("ICE", "传统汽油车")):
        mix_series[f"四动力全盘占比（中国→欧盟）：{cn_nm}"] = b_q["CN"][pt] / tot_cn
        mix_series[f"四动力全盘占比来源国对照（CN−O6）：{cn_nm}"] = b_q["CN"][pt] / tot_cn - b_q["CT"][pt] / tot_ct
    mix_df = _run_reg_rows(mix_series, "扩展5：四动力全景份额")
    mix_df.to_csv(TABLES / "ext2_full_powertrain_mix.csv", index=False, encoding="utf-8-sig")

    # 抢运库存消化期检验：剔除 2024-11 与 2024-12 两个库存消化月后重估主表 M2 与 M4
    s_eu = b_q["EU"]["PHEV"] / (b_q["EU"]["BEV"] + b_q["EU"]["PHEV"])
    s_uk = b_q["UK"]["PHEV"] / (b_q["UK"]["BEV"] + b_q["UK"]["PHEV"])
    s_oeu = b_q["OT"]["PHEV"] / (b_q["OT"]["BEV"] + b_q["OT"]["PHEV"])
    s_ouk = b_q["UKO"]["PHEV"] / (b_q["UKO"]["BEV"] + b_q["UKO"]["PHEV"])
    m2_ds = s_eu - s_uk
    m4_ddd = (s_eu - s_uk) - (s_oeu - s_ouk)
    mask_nodig = pd.Series([m not in ("2024-11", "2024-12") for m in MONTHS], index=MONTHS)
    fl_rows = []
    for nm, y in (("M2 目的地对照（EU−UK）", m2_ds), ("M4 三重差分", m4_ddd)):
        for tag, mk in (("基准全样本", None), ("剔除2024-11与12库存消化月", mask_nodig)):
            res, _ = ts_reg(y, "split", mask=mk)
            fl_rows += tidy(res, "扩展5：抢运消化期检验", tag, nm)
    fl_df = pd.DataFrame(fl_rows)
    fl_df.to_csv(TABLES / "ext2_frontloading_check.csv", index=False, encoding="utf-8-sig")

    # 图 9：左图欧盟27国进境口岸 HHI（BEV vs PHEV），右图中国→欧盟四动力全景堆叠占比
    fig, axes = new_fig((6.4, 2.9), nrows=1, ncols=2)
    x = month_x(MS)

    ax = axes[0]
    add_phases(ax, "date", labels=False)
    ax.plot(x, hhi_ser["BEV"].loc[MS].values, color=NAVY, lw=1.4, label="中国纯电（BEV）")
    ax.plot(x, hhi_ser["PHEV"].loc[MS].values, color=TERRA, lw=1.4, label="中国插混（PHEV）")
    ax.set_xlim(pd.Timestamp("2023-01-01"), pd.Timestamp("2026-10-01"))
    ax.xaxis.set_major_locator(mdates.YearLocator())
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    ax.set_ylim(0, 1.02)
    ax.legend(frameon=True, facecolor="white", framealpha=0.85, edgecolor="none", loc="upper right", fontsize=7.6)
    ax.set_title("(a) 欧盟27国进境口岸集中度（HHI）", loc="left", fontsize=8.3, fontweight="bold", color=INK, pad=8)

    ax = axes[1]
    q = pd.PeriodIndex(MS, freq="M").asfreq("Q").astype(str)
    qtot = b_q["CN"].loc[MS, ["BEV", "PHEV", "HEV", "ICE"]].groupby(q).sum()
    qsh = qtot.div(qtot.sum(axis=1), axis=0)
    xq = pd.PeriodIndex(qsh.index, freq="Q").start_time + pd.Timedelta(days=45)
    ax.stackplot(
        xq,
        qsh["BEV"].values, qsh["PHEV"].values, qsh["HEV"].values, qsh["ICE"].values,
        labels=["纯电 BEV", "插混 PHEV", "普通混动 HEV", "传统汽油车 ICE"],
        colors=[NAVY, TERRA, TEAL, "#d5d3cc"], alpha=0.88,
    )
    ax.axvline(pd.Timestamp("2024-11-01"), color="white", lw=1.1, ls="--")
    ax.set_xlim(pd.Timestamp("2023-01-01"), pd.Timestamp("2026-10-01"))
    ax.xaxis.set_major_locator(mdates.YearLocator())
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    ax.set_ylim(0, 1.0)
    ax.yaxis.set_major_formatter(mtk.FuncFormatter(lambda v, _: f"{v * 100:.0f}%"))
    ax.legend(frameon=True, facecolor="white", framealpha=0.88, edgecolor="none", loc="lower left", fontsize=7.0, ncol=2)
    ax.set_title("(b) 中国→欧盟四类乘用车全景份额", loc="left", fontsize=8.3, fontweight="bold", color=INK, pad=8)

    save_fig(fig, "fig9_port_hhi_and_mix")
    plt.close(fig)
    return mix_df, fl_df


def write_summary(uv_reg, uv_mean, defl_sum, scm_sum, port_df, ev_df, tc_df, mix_df, fl_df):
    L = ["# 新扩展分析结果汇总（自动生成：`code/11_extensions_deep.py`）\n",
         "所有时间序列回归均与主分析保持完全一致：OLS 点估计 + 保守版 AR(1) 标准误 + t(df) 检验（样本 2023-01 至 2026-09）。\n"]

    L.append("## 1. 价格与单车金额传导（直接回应并检验 Ke 2026）\n")
    rows = []
    for o in uv_reg["结果变量"].unique():
        sub = uv_reg[uv_reg["结果变量"] == o].set_index("阶段")
        rows.append([o] + [_fmt_cell(sub.loc[t]) for t in ("A", "P", "D1", "D2")])
    L.append(_md_table(["回归设定", "预期期 A", "临时税期 P", "终裁后 D1", "终裁后 D2"], rows) + "\n")

    L.append("## 2. 全球 208 国分税制贸易偏转（Bown & Crowley 2007）\n")
    rows = [[r["区域"], f"{r['2023_BEV']:,.0f}", f"{r['2025_BEV']:,.0f}", f"{r['BEV增速(%)']:+.1f}%",
             f"{r['2023_插混占比']:.3f}", f"{r['2025_插混占比']:.3f}", f"{r['插混占比变化(pp)']:+.1f} pp"]
            for _, r in defl_sum.iterrows()]
    L.append(_md_table(["区域", "2023纯电", "2025纯电", "纯电增速", "2023插混占比", "2025插混占比", "占比变化"], rows) + "\n")

    L.append("## 3. 合成控制法（SCM）与空间置换检验\n")
    rows = [[r["对照池"], r["匹配窗口"], r["合成权重"], f"{r['D1均值缺口']:+.3f}", f"{r['D2均值缺口']:+.3f}",
             r["置换名次"], f"{r['置换p值']:.2f}"] for _, r in scm_sum.iterrows()]
    L.append(_md_table(["对照池", "匹配窗口", "合成权重", "D1缺口", "D2缺口", "RMSPE名次", "置换p值"], rows) + "\n")

    L.append("## 4. 欧盟 27 国进境口岸重构与规避渠道检验\n")
    rows = []
    for o in ev_df["结果变量"].unique():
        sub = ev_df[ev_df["结果变量"] == o].set_index("阶段")
        rows.append([o] + [_fmt_cell(sub.loc[t]) for t in ("A", "P", "D1", "D2")])
    L.append(_md_table(["结果变量", "预期期 A", "临时税期 P", "终裁后 D1", "终裁后 D2"], rows) + "\n")

    L.append("## 5. 四动力全景份额分解与 2024-10 抢运消化期稳健性\n")
    rows = []
    for o in mix_df["结果变量"].unique():
        sub = mix_df[mix_df["结果变量"] == o].set_index("阶段")
        rows.append([o] + [_fmt_cell(sub.loc[t]) for t in ("D1", "D2")])
    L.append(_md_table(["四动力份额指标", "终裁后 D1", "终裁后 D2"], rows) + "\n")

    rows = []
    for (o, tag), g in fl_df.groupby(["结果变量", "设定"], sort=False):
        sub = g.set_index("阶段")
        rows.append([o, tag, _fmt_cell(sub.loc["D1"]), _fmt_cell(sub.loc["D2"])])
    L.append(_md_table(["模型", "样本设定", "终裁后 D1", "终裁后 D2"], rows) + "\n")

    (OUT / "extensions_new_summary.md").write_text("\n".join(L), encoding="utf-8")


def main():
    com = pd.read_csv(CLEAN / "comext_long.csv", keep_default_na=False)
    m_raw = pd.read_csv(CLEAN / "mirror_imports_from_china.csv", keep_default_na=False)
    po, pdst = load_panels()
    b_q = bundle(po, pdst, "main", "q")
    b_v = bundle(po, pdst, "main", "v")

    uv_reg, uv_mean = module_unit_value(b_q, b_v, m_raw)
    defl_sum = module_global_deflection()
    scm_sum = module_scm(b_q, m_raw)
    port_df, ev_df, tc_df, hhi_ser = module_ports_and_evasion(com, b_q)
    mix_df, fl_df = module_full_mix_and_frontloading(b_q, hhi_ser)
    write_summary(uv_reg, uv_mean, defl_sum, scm_sum, port_df, ev_df, tc_df, mix_df, fl_df)
    print("全部 5 项新扩展分析完成，结果已写入 output/tables/ext2_*.csv、output/figures/fig6-9 与 output/extensions_new_summary.md")


if __name__ == "__main__":
    main()
