# -*- coding: utf-8 -*-
"""事件研究（主图）：M3(a) 占比差、M2 占比差、M4 三重差分，季度，2021Q1–2026Q3，
基准为 2023Q1–2023Q3 三个季度（省略这三个季度的虚拟变量，系数相对这三个季度的平均）。
标准误为保守版 AR(1)（见 analysis_utils.ar1_cov；季度虚拟变量设计下 rho 通常为负，此时等于普通标准误），置信区间用 t(T-k)。
政策前联合检验（2021Q1–2022Q4，8 个季度）：Wald 统计量除以 8，按 F(8, df) 计算 p 值，只写入 CSV，图中不标注。
另做 M2 占比差的月度版本（基准 2023-07 至 2023-09）放附录。"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib.ticker as mtk

sys.path.insert(0, str(Path(__file__).resolve().parent))
from analysis_utils import (AXIS, INK, MONTHS, NAVY, NAVY_TINT, TABLES, add_phases, bundle, date_axis, derive,  # noqa: E402
                            fit_ts, load_panels, month_x, new_fig, save_fig, setup_mpl, unit_label, wald_pre)

plt = setup_mpl()
QUARTERS = [str(q) for q in pd.period_range("2021Q1", "2026Q3", freq="Q")]
BASE_Q = ["2023Q1", "2023Q2", "2023Q3"]
PRE_Q = [q for q in QUARTERS if q <= "2022Q4"]
SERIES = {
    "m3_ds": ("M3a", "M3(a) 占比差（中国 $-$ 其他来源国，欧盟）"),
    "m2_ds": ("M2", "M2 占比差（欧盟 $-$ 英国，中国出口）"),
    "m4_ddd": ("M4", "M4 三重差分（占比）"),
    "m1_s": ("M1", "M1 插混占比（中国对欧盟）"),
}
PLOT = ["m3_ds", "m2_ds", "m4_ddd"]
YLAB = {"m3_ds": "(a) 来源国对照：中国减其他来源国（欧盟市场）", "m2_ds": "(b) 目的地对照：欧盟减英国（中国出口）", "m4_ddd": "(c) 三重差分"}
AXC_TXT = "#52514e"

# 图中置信区间所用的标准误：保守版 AR(1)。季度虚拟变量每个只覆盖 3 个月，组内残差之和恒为 0，
# Newey-West 的得分项被机械压缩（标准误只有普通标准误的约 1/4–1/3），所以不再使用；
# 保守版 AR(1) 在 rho 修正后不超过 0 时等于普通标准误。
EVENT_SE = "ar1"


def event_reg(y, se="ar1"):
    y = y.dropna()
    q = pd.PeriodIndex(y.index, freq="M").asfreq("Q").astype(str)
    X = pd.DataFrame({"const": 1.0}, index=y.index)
    for qq in QUARTERS:
        if qq not in BASE_Q and (q == qq).any():
            X[qq] = (q == qq).astype(float)
    res = fit_ts(y.values, X.values, list(X.columns), se=se)
    return res, list(X.columns)


def plot_main(d):
    fig, axes = new_fig((6.2, 6.4), nrows=3, ncols=1, sharex=True)
    for n, (ax, k) in enumerate(zip(axes, PLOT)):
        res, names = event_reg(d[k], se=EVENT_SE)
        ci = res.conf_int()
        xs, co, lo, hi, base = [], [], [], [], []
        for i, qq in enumerate(QUARTERS):
            if qq in BASE_Q:
                xs.append(i); co.append(0.0); lo.append(0.0); hi.append(0.0); base.append(True)
            elif qq in names:
                j = names.index(qq)
                xs.append(i); co.append(res.params[j]); lo.append(ci[j, 0]); hi.append(ci[j, 1]); base.append(False)
        xs, co, lo, hi, base = map(np.array, (xs, co, lo, hi, base))
        add_phases(ax, "quarter", labels=(n == 0))
        ax.axhline(0, color=AXIS, lw=0.8, zorder=1)
        ax.vlines(xs, lo, hi, color=NAVY_TINT, lw=1.6, capstyle="round", zorder=2)
        ax.scatter(xs[~base], co[~base], s=22, color=NAVY, edgecolor="white", linewidth=0.7, zorder=3)
        ax.scatter(xs[base], co[base], s=22, facecolor="white", edgecolor=NAVY, linewidth=1.0, zorder=3)
        ax.set_xlim(-0.8, len(QUARTERS) - 0.2)
        ax.yaxis.set_major_formatter(mtk.FormatStrFormatter("%.1f"))
        ax.text(0, 1.03, YLAB[k], transform=ax.transAxes, ha="left", va="bottom", fontsize=8.5, fontweight="bold", color=INK)
    ticks = [i for i, qq in enumerate(QUARTERS) if qq.endswith("Q1")]
    axes[-1].set_xticks(ticks)
    axes[-1].set_xticklabels([QUARTERS[i][:4] for i in ticks])
    save_fig(fig, "fig4_event_study_main")
    plt.close(fig)


def monthly_version(d):
    """月度版本（M2 占比差，基准 2023-07 至 2023-09）：饱和模型，Newey-West 无法估计，
    标准误取 sigma*sqrt(1+1/3)，sigma 来自季度回归残差。"""
    y = d["m2_ds"].dropna()
    base = ["2023-07", "2023-08", "2023-09"]
    resq, _ = event_reg(y, se="ols")
    sigma = float(np.sqrt(resq.scale))
    ybase = y.loc[base].mean()
    rows = []
    for m in MONTHS:
        if m in base:
            rows.append({"month": m, "coef": 0.0, "se": 0.0, "lo": 0.0, "hi": 0.0, "base": True})
        elif m in y.index:
            se = sigma * np.sqrt(1 + 1 / 3)
            c = y.loc[m] - ybase
            rows.append({"month": m, "coef": c, "se": se, "lo": c - 1.96 * se, "hi": c + 1.96 * se, "base": False})
    df = pd.DataFrame(rows)
    df.to_csv(TABLES / "event_study_monthly_m2_share.csv", index=False, encoding="utf-8-sig")
    pre = df[(~df["base"]) & (df["month"] < "2023-07")]
    n = len(pre)
    cov = sigma ** 2 * (np.eye(n) + np.ones((n, n)) / 3)
    c = pre["coef"].values
    stat = float(c @ np.linalg.solve(cov, c))
    from scipy import stats as st
    w = (stat, n, float(1 - st.chi2.cdf(stat, n)))
    fig, ax = new_fig((6.2, 2.8))
    x = month_x(df["month"])
    add_phases(ax, "date")
    ax.axhline(0, color=AXIS, lw=0.8, zorder=1)
    ax.vlines(x, df["lo"], df["hi"], color=NAVY_TINT, lw=0.9, capstyle="round", zorder=2)
    nb = (~df["base"]).values
    ax.scatter(x[nb], df["coef"][nb], s=10, color=NAVY, edgecolor="white", linewidth=0.5, zorder=3)
    ax.scatter(x[~nb], df["coef"][~nb], s=10, facecolor="white", edgecolor=NAVY, linewidth=0.9, zorder=3)
    date_axis(ax)
    ax.yaxis.set_major_formatter(mtk.FormatStrFormatter("%.1f"))
    unit_label(ax, "相对基准期的变化（欧盟减英国的插混占比之差）")
    save_fig(fig, "figA1_event_study_monthly_m2_share")
    plt.close(fig)
    return w


def main():
    po, pdst = load_panels()
    d = derive(bundle(po, pdst, "main", "q"))
    coef_rows, wald_rows = [], []
    for k, (mod, lab) in SERIES.items():
        for se, se_cn in (("ar1", "保守版AR(1)"), ("ols", "普通")):
            res, names = event_reg(d[k], se=se)
            ci = res.conf_int()
            for i, nm in enumerate(names):
                coef_rows.append({"序列": k, "模型": mod, "标准误类型": se_cn, "季度": nm, "系数": res.params[i], "标准误": res.bse[i],
                                  "下限95": ci[i, 0], "上限95": ci[i, 1], "rho_hat": res.rho_hat, "rho_tilde": res.rho_tilde})
            w = wald_pre(res, names, PRE_Q)
            wald_rows.append({"序列": k, "模型": mod, "说明": lab, "标准误类型": se_cn, "Wald": w["wald"], "F": w["F"], "自由度1": w["q"], "自由度2": w["df2"],
                              "p值": w["p"], "rho_hat": res.rho_hat, "rho_tilde": res.rho_tilde, "样本量": int(res.nobs)})
    pd.DataFrame(coef_rows).to_csv(TABLES / "event_study_quarterly_coefs.csv", index=False, encoding="utf-8-sig")
    wald_all = pd.DataFrame(wald_rows)
    wald_all.to_csv(TABLES / "event_study_pretrend_wald.csv", index=False, encoding="utf-8-sig")
    plot_main(d)
    w = monthly_version(d)
    print(wald_all.drop(columns="说明").round(4).to_string(index=False))
    print("月度版本（M2 占比差）政策前联合检验：chi2=%.2f df=%d p=%.4f" % w)
    lines = [r"\begin{tabular}{llcccc}", r"\toprule",
             r"模型 & 序列 & \multicolumn{2}{c}{保守版 AR(1)} & \multicolumn{2}{c}{普通标准误} \\",
             r"\cmidrule(lr){3-4}\cmidrule(lr){5-6}", r" & & $F(8,\,\mathrm{df})$ & $p$ 值 & $F(8,\,\mathrm{df})$ & $p$ 值 \\", r"\midrule"]
    for k, (mod, lab) in SERIES.items():
        a = wald_all[(wald_all["序列"] == k) & (wald_all["标准误类型"] == "保守版AR(1)")].iloc[0]
        c = wald_all[(wald_all["序列"] == k) & (wald_all["标准误类型"] == "普通")].iloc[0]
        lines.append(f"{mod} & {lab} & {a['F']:.2f} & {a['p值']:.3f} & {c['F']:.2f} & {c['p值']:.3f} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    (TABLES / "event_study_pretrend_wald.tex").write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
