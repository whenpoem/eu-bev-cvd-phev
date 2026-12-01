# -*- coding: utf-8 -*-
"""11_brand_registrations.py — 德国市场分企业的插混占比（注册数据，描述性证据）。

数据：evstats.org 欧洲新车注册数据（CC BY 4.0），品牌 × 国家 × 月份，含纯电与插混辆数。
只用德国：该数据中只有德国（及非欧盟的瑞士）覆盖 2023 年前三季度的基准期，其余国家自 2024 年起。
只保留总部和主要产能在中国的品牌（classification 中 chinese_tier == 1），
即不含沃尔沃、极星、smart、路特斯等吉利控股或合资的欧洲品牌。

输出：
  output/tables/brand_de_firms.csv          逐企业基准期、终裁后两阶段的插混占比与注册量
  output/tables/brand_de_quarterly.csv      逐企业季度插混占比
  output/figures/fig8_brand_de.pdf/png      图 8
"""
import sys
import urllib.request

import numpy as np
import pandas as pd

from analysis_utils import (ROOT, TABLES, NAVY, TERRA, TEAL, GRAY, INK2, MUTED, AXIS, FIG_W,
                            new_fig, save_fig, add_phases, label_ends)

RAW = ROOT / "data" / "raw" / "evstats"
BASE_URL = "https://evstats.org/data/europe-ev-registrations/"
FILES = ["brands-monthly.csv", "brand-classification.csv"]

# 企业 → 终裁反补贴税率（%），条例 2024/2754；其余配合调查企业 20.7%。
DUTY = {"BYD": 17.0, "Geely Holding": 18.8, "SAIC": 35.3, "Great Wall Motor": 20.7, "Leapmotor": 20.7,
        "XPeng": 20.7, "Nio": 20.7, "Chery": 20.7, "Changan": 20.7, "Dongfeng": 20.7}
CN = {"BYD": "比亚迪", "Geely Holding": "吉利", "SAIC": "上汽", "Great Wall Motor": "长城",
      "Leapmotor": "零跑", "XPeng": "小鹏", "Nio": "蔚来", "Chery": "奇瑞", "Changan": "长安", "Dongfeng": "东风"}
PERIODS = {"基准期": ("2023-01", "2023-09"), "终裁后第一阶段": ("2024-11", "2025-06"),
           "终裁后第二阶段": ("2025-07", "2026-09")}
LAST_Q = "2026Q3"  # 2026 年第四季度只有 10 月，不画


def download(force=False):
    RAW.mkdir(parents=True, exist_ok=True)
    for fn in FILES:
        p = RAW / fn
        if p.exists() and p.stat().st_size > 0 and not force:
            continue
        req = urllib.request.Request(BASE_URL + fn, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=180) as r:
            p.write_bytes(r.read())


def load():
    df = pd.read_csv(RAW / "brands-monthly.csv")
    cls = pd.read_csv(RAW / "brand-classification.csv")
    df = df[(df["country"] == "DE") & (df["chinese_tier"] == 1)
            & (df["bev_completeness"] == "full") & (df["phev_completeness"] == "full")].copy()
    df["firm"] = df["brand"].map(dict(zip(cls["brand"], cls["group"])))
    df = df[df["firm"].isin(DUTY)]
    return df.groupby(["firm", "period"], as_index=False)[["bev", "phev"]].sum()


def share(d):
    n = d["bev"].sum() + d["phev"].sum()
    return (100 * d["phev"].sum() / n if n > 0 else np.nan), int(n)


def firm_table(m):
    rows = []
    for f in DUTY:
        g = m[m["firm"] == f]
        r = {"企业": CN[f], "firm": f, "税率": DUTY[f]}
        for k, (a, b) in PERIODS.items():
            s, n = share(g[(g["period"] >= a) & (g["period"] <= b)])
            r[f"{k}占比"], r[f"{k}注册量"] = s, n
        rows.append(r)
    t = pd.DataFrame(rows)
    tot = {"企业": "中国品牌合计", "firm": "ALL", "税率": np.nan}
    for k, (a, b) in PERIODS.items():
        s, n = share(m[(m["period"] >= a) & (m["period"] <= b)])
        tot[f"{k}占比"], tot[f"{k}注册量"] = s, n
    return pd.concat([t, pd.DataFrame([tot])], ignore_index=True)


def quarterly(m):
    q = m.copy()
    q["q"] = pd.PeriodIndex(q["period"], freq="M").asfreq("Q").astype(str)
    q = q[q["q"] <= LAST_Q]
    g = q.groupby(["firm", "q"])[["bev", "phev"]].sum()
    a = q.groupby("q")[["bev", "phev"]].sum()
    a["firm"] = "ALL"
    g = pd.concat([g.reset_index(), a.reset_index()], ignore_index=True)
    g["n"] = g["bev"] + g["phev"]
    g["share"] = 100 * g["phev"] / g["n"]
    return g


def qidx(qs):
    """季度序号，2021Q1 = 0，与 add_phases(kind="quarter") 一致。"""
    p = pd.PeriodIndex(qs, freq="Q")
    return (p.year - 2021) * 4 + (p.quarter - 1)


def plot(q, t):
    import matplotlib.ticker as mtick
    fig, (ax, bx) = new_fig((FIG_W, 3.0), ncols=2, width_ratios=[1.45, 1])

    # (a) 季度插混占比：注册量最大、有基准期的两家企业 + 中国品牌合计
    lines = [("BYD", NAVY), ("SAIC", TERRA), ("ALL", GRAY)]
    ends = []
    for f, c in lines:
        g = q[(q["firm"] == f) & (q["n"] >= 100)].sort_values("q")  # 季度注册量不足 100 辆的点不画
        x = qidx(g["q"])
        lw, z = (1.2, 2) if f == "ALL" else (1.6, 3)
        ax.plot(x, g["share"], color=c, lw=lw, zorder=z, marker="o", ms=2.6, mew=0)
        lab = "中国品牌合计" if f == "ALL" else f"{CN[f]} {DUTY[f]:g}%"
        ends.append((g["share"].iloc[-1], lab, c))
    add_phases(ax, kind="quarter", labels=False)
    ax.text(14.5 + 1 / 3 + 0.25, 97, "终裁", fontsize=7.2, color=MUTED, va="top")
    ax.set_xlim(7.6, qidx([LAST_Q])[0] + 0.4)
    ticks = [8, 12, 16, 20]
    ax.set_xticks(ticks, [f"{2021 + k // 4}Q1" for k in ticks])
    ax.set_ylim(0, 100)
    ax.yaxis.set_major_locator(mtick.MultipleLocator(25))
    ax.set_title("(a) 季度插混占比（%）", loc="left", fontsize=8.5, color=INK2, pad=8)
    label_ends(ax, ends, fontsize=7.4, gap_pt=9.5)

    # (b) 终裁后第二阶段各企业的插混占比，注册量不足 300 辆的企业不列
    k = "终裁后第二阶段"
    b = t[(t["firm"] != "ALL") & (t[f"{k}注册量"] >= 300)].sort_values(f"{k}占比")
    y = np.arange(len(b))
    col = [{"BYD": NAVY, "SAIC": TERRA, "Great Wall Motor": TEAL}.get(f, GRAY) for f in b["firm"]]
    bx.barh(y, b[f"{k}占比"], color=col, height=0.62, zorder=2)
    bx.set_yticks(y, [f"{e}  {d:g}%" for e, d in zip(b["企业"], b["税率"])])
    for yi, v in zip(y, b[f"{k}占比"]):
        bx.text(v + 1.5, yi, f"{v:.0f}", va="center", fontsize=7.4, color=INK2)
    bx.set_xlim(0, 100)
    bx.xaxis.set_major_locator(mtick.MultipleLocator(25))
    bx.grid(axis="x", color="#e6e4de", lw=0.6)
    bx.grid(axis="y", visible=False)
    bx.spines["bottom"].set_visible(False)
    bx.tick_params(axis="y", length=0)
    bx.tick_params(axis="x", length=0)
    bx.set_title("(b) 2025 年 7 月起插混占比（%）", loc="left", fontsize=8.5, color=INK2, pad=8)
    save_fig(fig, "fig8_brand_de")


def main():
    download(force="--force" in sys.argv)
    m = load()
    t = firm_table(m)
    q = quarterly(m)
    t.to_csv(TABLES / "brand_de_firms.csv", index=False, encoding="utf-8-sig")
    q.to_csv(TABLES / "brand_de_quarterly.csv", index=False, encoding="utf-8-sig")
    plot(q, t)
    pd.set_option("display.width", 200)
    print(t.round(1).to_string(index=False))


if __name__ == "__main__":
    main()
