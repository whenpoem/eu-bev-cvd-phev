# -*- coding: utf-8 -*-
"""描述统计：表 1 与图 1–3。"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import matplotlib.ticker as mtk

from analysis_utils import (COL, MONTHS, TABLES, add_phases, bundle, date_axis, label_ends, load_panels,  # noqa: E402
                            month_x, new_fig, save_fig, setup_mpl, unit_label)

plt = setup_mpl()


def table1(b):
    yrs = list(range(2021, 2027))
    ydf = pd.Series([int(m[:4]) for m in MONTHS], index=MONTHS)
    blocks = {"中国→欧盟": b["CN"], "中国→英国": b["UK"], "其他来源国→欧盟": b["CT"]}
    rows = []
    for name, w in blocks.items():
        for y in yrs:
            s = w.loc[ydf == y].sum()
            bev, ph, hev = s["BEV"], s["PHEV"], s["HEV"]
            ice = s["ICE"] if "ICE" in s.index else np.nan
            rows.append({"市场": name, "年份": f"{y}" + ("（1–9月）" if y == 2026 else ""), "纯电": bev, "插混": ph, "混动": hev,
                         "传统汽油车": ice, "插混占比": ph / (bev + ph) if bev + ph > 0 else np.nan})
    df = pd.DataFrame(rows)
    df.to_csv(TABLES / "table1_descriptives.csv", index=False, encoding="utf-8-sig")
    lines = [r"\begin{tabular}{lrrrrr}", r"\toprule", r"年份 & 纯电 & 插混 & 混动 & 传统汽油车 & 插混占比 \\", r"\midrule"]
    for i, (name, g) in enumerate(df.groupby("市场", sort=False)):
        if i:
            lines.append(r"\midrule")
        lines.append(r"\multicolumn{6}{l}{" + name + r"} \\")
        for _, r in g.iterrows():
            ice = "--" if pd.isna(r["传统汽油车"]) else f"{int(round(r['传统汽油车'])):,}".replace(",", r"{,}")
            f = lambda v: f"{int(round(v)):,}".replace(",", r"{,}")  # noqa: E731
            lines.append(f"{r['年份']} & {f(r['纯电'])} & {f(r['插混'])} & {f(r['混动'])} & {ice} & {r['插混占比']*100:.1f}\\% \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    (TABLES / "table1_descriptives.tex").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return df


def fig1(b):
    x = month_x(MONTHS)
    fig, ax = new_fig((6.2, 2.9))
    add_phases(ax, "date")
    items = []
    for p, lab, lw, dash in [("BEV", "纯电", 1.3, None), ("PHEV", "插混", 1.3, None), ("HEV", "混动", 1.1, (3.5, 1.5))]:
        y = b["CN"][p].values / 1000.0
        ln, = ax.plot(x, y, color=COL[p], lw=lw)
        if dash:
            ln.set_dashes(dash)
        items.append((y[-1], lab, COL[p]))
    date_axis(ax)
    ax.set_ylim(0, 90)
    ax.yaxis.set_major_locator(mtk.MultipleLocator(20))
    unit_label(ax, "千辆")
    label_ends(ax, items)
    save_fig(fig, "fig1_cn_eu_monthly_units")
    plt.close(fig)


def fig2(b):
    x = month_x(MONTHS)

    def s(w):
        den = w["BEV"] + w["PHEV"]
        return (w["PHEV"] / den).where(den > 0).values

    fig, ax = new_fig((6.2, 2.9))
    add_phases(ax, "date")
    items = []
    for key, w, lab, lw, z in [("CTRL_EU", b["CT"], "其他来源国→欧盟", 1.0, 2), ("CN_UK", b["UK"], "中国→英国", 1.1, 3),
                               ("CN_EU", b["CN"], "中国→欧盟", 1.4, 4)]:
        y = s(w)
        ax.plot(x, y, color=COL[key], lw=lw, zorder=z)
        items.append((pd.Series(y).dropna().iloc[-1], lab, COL[key]))
    date_axis(ax)
    ax.set_ylim(0, 0.8)
    ax.yaxis.set_major_locator(mtk.MultipleLocator(0.2))
    ax.yaxis.set_major_formatter(mtk.FuncFormatter(lambda v, _: f"{v * 100:.0f}%"))
    unit_label(ax, "插混占比")
    label_ends(ax, items)
    save_fig(fig, "fig2_phev_share")
    plt.close(fig)


def fig3(po):
    cn = po[po["origin"] == "CN"].copy()
    cn["q"] = pd.PeriodIndex(cn["time"], freq="M").asfreq("Q").astype(str)
    fig, ax = new_fig((6.2, 2.7))
    add_phases(ax, "date")
    items = []
    for p, lab in [("BEV", "纯电"), ("PHEV", "插混")]:
        g = cn[cn["powertrain"] == p].groupby("q")[["q_main", "v_main"]].sum()
        uv = (g["v_main"] / g["q_main"]).where(g["q_main"] > 0)
        xs = pd.PeriodIndex(g.index, freq="Q").start_time + pd.Timedelta(days=45)
        ax.plot(xs, uv.values / 1000.0, color=COL[p], lw=1.3, marker="o", ms=3.2, mfc=COL[p], mec="white", mew=0.7)
        items.append((uv.dropna().iloc[-1] / 1000.0, lab, COL[p]))
    date_axis(ax)
    ax.set_ylim(0, 32)
    ax.yaxis.set_major_locator(mtk.MultipleLocator(10))
    unit_label(ax, "单车金额（千欧元）")
    label_ends(ax, items)
    save_fig(fig, "fig3_unit_value_quarterly")
    plt.close(fig)


def main():
    po, pdst = load_panels()
    b = bundle(po, pdst, "main", "q")
    t1 = table1(b)
    print(t1.to_string())
    fig1(b)
    fig2(b)
    fig3(po)


if __name__ == "__main__":
    main()
