# -*- coding: utf-8 -*-
"""规模测算。
(1) 分解表：各阶段相对基准（2023-01 至 2023-09）的插混占比变化，按四个单元（中国→欧盟、中国→英国、其他来源国→欧盟、
    其他来源国→英国）列出，欧盟特有部分 = 中国→欧盟变化 − 中国→英国变化（即 M2 系数），三重差分 = M4 系数。
(2) M3(a) 反事实辆数：Q_cf = Q·exp(−γ)，γ 为 M3(a) 逐类双重差分的 D 系数，窗口 2024-11 至 2026-09。
    含义是“若只控制欧盟需求变化、忽略中国出口的共同转型时得到的数字”。"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from analysis_utils import MAIN_START, MONTHS, TABLES, bundle, derive, fmt, load_panels, stars, ts_reg  # noqa: E402

STAGES = ["A", "P", "D1", "D2"]
STAGE_CN = {"A": "预期期", "P": "临时税期", "D1": "终裁后第一段", "D2": "终裁后第二段"}
UNITS = [("m4_s_CN_EU", "中国→欧盟"), ("m4_s_CN_UK", "中国→英国"), ("m4_s_OT_EU", "其他来源国→欧盟"), ("m4_s_OT_UK", "其他来源国→英国"),
         ("m2_ds", "欧盟特有部分（中国→欧盟减中国→英国）"), ("m4_ddd", "三重差分（欧盟特有部分减其他来源国的欧盟减英国）")]


def coefs(d, key, spec="split"):
    res, _ = ts_reg(d[key], spec, 6)
    out = {}
    for i, nm in enumerate(res._names):
        out[nm] = (float(res.params[i]), float(res.bse[i]), float(res.pvalues[i]))
    return out


def main():
    po, pdst = load_panels()
    b = bundle(po, pdst, "main", "q")
    d = derive(b)
    base_mean = {k: float(d.loc[[m for m in MONTHS if "2023-01" <= m <= "2023-09"], k].mean()) for k, _ in UNITS[:4]}
    rows = []
    C = {k: coefs(d, k) for k, _ in UNITS}
    for st in STAGES:
        for k, lab in UNITS:
            c, se, p = C[k][st]
            rows.append({"阶段": st, "单元": lab, "序列": k, "相对基准的变化": c, "标准误": se, "p": p})
    dec = pd.DataFrame(rows)
    dec.to_csv(TABLES / "magnitude_decomposition.csv", index=False, encoding="utf-8-sig")
    lines = [r"\begin{tabular}{lcccccc}", r"\toprule",
             r"阶段 & \makecell{中国\\→欧盟} & \makecell{中国\\→英国} & \makecell{其他来源国\\→欧盟} & \makecell{其他来源国\\→英国} & \makecell{欧盟特有部分\\（欧盟减英国）} & \makecell{三重差分\\（M4）} \\", r"\midrule"]
    for st in STAGES:
        r1, r2 = [STAGE_CN[st]], [""]
        for k, _ in UNITS:
            c, se, p = C[k][st]
            r1.append(fmt(c, 3) + stars(p)); r2.append("(" + fmt(se, 3) + ")")
        lines += [" & ".join(r1) + r" \\", " & ".join(r2) + r" \\"]
    r0 = ["基准期平均占比"] + [fmt(base_mean[k], 3) for k, _ in UNITS[:4]] + ["--", "--"]
    lines += [r"\midrule", " & ".join(r0) + r" \\", r"\bottomrule", r"\end{tabular}"]
    (TABLES / "magnitude_decomposition.tex").write_text("\n".join(lines) + "\n", encoding="utf-8")

    # ---- M3(a) 反事实辆数 ----
    cn = b["CN"]
    months = [m for m in MONTHS if m >= "2024-11"]
    base_m = [m for m in MONTHS if "2023-01" <= m <= "2023-09"]
    rows = []
    for p, lab in [("PHEV", "插混"), ("BEV", "纯电")]:
        cc = coefs(d, f"m3_d_{p}", "merged")
        g, se, _ = cc["D"]
        q = cn.loc[months, p]
        Q = float(q.sum())
        qa = float(cn.loc[base_m, p].mean())
        inc = Q - qa * len(months)
        cf = lambda gg: float((q * np.exp(-gg)).sum())  # noqa: E731
        Qcf = cf(g)
        if p == "PHEV":
            eff, lo, hi = Q - Qcf, Q - cf(g - 1.96 * se), Q - cf(g + 1.96 * se)
        else:
            eff, lo, hi = Qcf - Q, cf(g + 1.96 * se) - Q, cf(g - 1.96 * se) - Q
        lo, hi = min(lo, hi), max(lo, hi)
        rows.append({"动力类型": lab, "窗口": "2024-11 至 2026-09", "月数": len(months), "γ": g, "标准误": se, "实际辆数": Q, "反事实辆数": Qcf,
                     "归因辆数": eff, "下限95": lo, "上限95": hi, "基准期月均": qa, "实际增量（相对基准期月均）": inc,
                     "归因辆数占实际增量比例": eff / inc if (p == "PHEV" and inc > 0) else np.nan})
    cf_df = pd.DataFrame(rows)
    cf_df.to_csv(TABLES / "magnitude_cf_m3a.csv", index=False, encoding="utf-8-sig")
    f0 = lambda v: f"{v:,.0f}".replace(",", r"{,}")  # noqa: E731
    lines = [r"\begin{tabular}{lrrrrrr}", r"\toprule",
             r"动力 & $\hat\gamma$ & 实际辆数 & 反事实辆数 & \makecell{归因辆数\\（插混多出口，\\纯电少出口）} & 实际增量 & \makecell{归因占\\增量比例} \\", r"\midrule"]
    for _, r in cf_df.iterrows():
        ratio = "--" if pd.isna(r["归因辆数占实际增量比例"]) else f"{r['归因辆数占实际增量比例']*100:.0f}" + r"\%"
        lines.append(f"{r['动力类型']} & {r['γ']:.3f} & {f0(r['实际辆数'])} & {f0(r['反事实辆数'])} & {f0(r['归因辆数'])} & {f0(r['实际增量（相对基准期月均）'])} & {ratio} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    (TABLES / "magnitude_cf_m3a.tex").write_text("\n".join(lines) + "\n", encoding="utf-8")
    pd.set_option("display.width", 250)
    print(dec.round(3).to_string(index=False))
    print(cf_df.round(3).to_string(index=False))


if __name__ == "__main__":
    main()
