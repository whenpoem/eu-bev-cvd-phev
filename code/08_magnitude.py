# -*- coding: utf-8 -*-
"""规模测算。
(1) 分解表：各阶段相对基准（2023-01 至 2023-09）的插混占比变化，按四个单元（中国→欧盟、中国→英国、其他来源国→欧盟、
    其他来源国→英国）列出，欧盟特有部分 = 中国→欧盟变化 − 中国→英国变化（即 M2 系数），三重差分 = M4 系数。
(2) 反事实辆数（来源国对照，表 3 第 (2) 列）：归因于关税的插混 = 当月所在阶段的占比差系数（D1 或 D2）× 当月中国对欧
    （纯电 + 插混）辆数，窗口 2024-11 至 2026-09，按阶段加总再合计；置信区间由两个系数的协方差矩阵（保守版 AR(1)）
    和 t(df) 临界值给出。含义是“若只控制欧盟需求变化、忽略中国出口的共同转型时得到的数字”。
    对照行保留原来的对数辆数方法（Q_cf = Q·exp(−γ)），置信区间也用 t 临界值。"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from analysis_utils import MAIN_START, MONTHS, TABLES, bundle, derive, fmt, load_panels, phase_of, stars, ts_reg  # noqa: E402

STAGES = ["A", "P", "D1", "D2"]
STAGE_CN = {"A": "预期期", "P": "临时税期", "D1": "终裁后第一段", "D2": "终裁后第二段"}
UNITS = [("m4_s_CN_EU", "中国→欧盟"), ("m4_s_CN_UK", "中国→英国"), ("m4_s_OT_EU", "其他来源国→欧盟"), ("m4_s_OT_UK", "其他来源国→英国"),
         ("m2_ds", "欧盟特有部分（中国→欧盟减中国→英国）"), ("m4_ddd", "三重差分（欧盟特有部分减其他来源国的欧盟减英国）")]


def coefs(d, key, spec="split"):
    res, _ = ts_reg(d[key], spec)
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

    # ---- 反事实辆数：主方法（表 3 第 (2) 列的插混占比之差）----
    # 归因于关税的插混 = 当月所在阶段的系数 × 当月中国对欧（纯电 + 插混）辆数，按 D1、D2 加总再合计。
    # 置信区间：两个系数的协方差矩阵（保守版 AR(1)）给出线性组合的方差，临界值 t(df)。
    from scipy import stats
    cn = b["CN"]
    months = [m for m in MONTHS if m >= "2024-11"]
    base_m = [m for m in MONTHS if "2023-01" <= m <= "2023-09"]
    res2, _ = ts_reg(d["m3_ds"], "split")
    iD1, iD2 = res2._names.index("D1"), res2._names.index("D2")
    tot = (cn["BEV"] + cn["PHEV"])
    n1 = float(tot.loc[[m for m in months if phase_of(m) == "D1"]].sum())
    n2 = float(tot.loc[[m for m in months if phase_of(m) == "D2"]].sum())
    a_vec = np.array([n1, n2])
    bb = np.array([res2.params[iD1], res2.params[iD2]])
    V = res2.cov_params()[np.ix_([iD1, iD2], [iD1, iD2])]
    eff = float(a_vec @ bb)
    se_eff = float(np.sqrt(a_vec @ V @ a_vec))
    tcrit = float(stats.t.ppf(0.975, res2.df_resid))
    q_ph = cn.loc[months, "PHEV"]
    Q = float(q_ph.sum())
    qa = float(cn.loc[base_m, "PHEV"].mean())
    inc = Q - qa * len(months)
    rows = [{"方法": "占比系数法（表 3 第 (2) 列 D1、D2）", "动力类型": "插混", "窗口": "2024-11 至 2026-09", "月数": len(months),
             "D1系数": bb[0], "D1标准误": float(np.sqrt(V[0, 0])), "D2系数": bb[1], "D2标准误": float(np.sqrt(V[1, 1])),
             "D1阶段对欧纯电加插混辆数": n1, "D2阶段对欧纯电加插混辆数": n2, "D1归因辆数": bb[0] * n1, "D2归因辆数": bb[1] * n2,
             "γ": np.nan, "γ标准误": np.nan, "实际辆数": Q, "反事实辆数": Q - eff, "归因辆数": eff, "归因辆数标准误": se_eff,
             "下限95": eff - tcrit * se_eff, "上限95": eff + tcrit * se_eff, "t临界值": tcrit, "自由度": res2.df_resid,
             "基准期月均": qa, "实际增量（相对基准期月均）": inc, "归因辆数占实际增量比例": eff / inc}]
    # 对照：对数辆数方法 Q_cf = Q·exp(−γ)，γ 为 M3(a) 逐类对数差的合并终裁后系数 D
    for p, lab in [("PHEV", "插混"), ("BEV", "纯电")]:
        cc = coefs(d, f"m3_d_{p}", "merged")
        g, se, _ = cc["D"]
        df_r = ts_reg(d[f"m3_d_{p}"], "merged")[0].df_resid
        tc = float(stats.t.ppf(0.975, df_r))
        q = cn.loc[months, p]
        Qp = float(q.sum())
        qap = float(cn.loc[base_m, p].mean())
        incp = Qp - qap * len(months)
        cf = lambda gg: float((q * np.exp(-gg)).sum())  # noqa: E731
        Qcf = cf(g)
        if p == "PHEV":
            e_, lo, hi = Qp - Qcf, Qp - cf(g - tc * se), Qp - cf(g + tc * se)
        else:
            e_, lo, hi = Qcf - Qp, cf(g + tc * se) - Qp, cf(g - tc * se) - Qp
        lo, hi = min(lo, hi), max(lo, hi)
        rows.append({"方法": "对数辆数法（对照）", "动力类型": lab, "窗口": "2024-11 至 2026-09", "月数": len(months), "γ": g, "γ标准误": se,
                     "实际辆数": Qp, "反事实辆数": Qcf, "归因辆数": e_, "下限95": lo, "上限95": hi, "t临界值": tc, "自由度": df_r,
                     "基准期月均": qap, "实际增量（相对基准期月均）": incp,
                     "归因辆数占实际增量比例": e_ / incp if (p == "PHEV" and incp > 0) else np.nan})
    cf_df = pd.DataFrame(rows)
    cf_df.to_csv(TABLES / "magnitude_cf_m3a.csv", index=False, encoding="utf-8-sig")
    f0 = lambda v: f"{v:,.0f}".replace(",", r"{,}")  # noqa: E731
    neg = lambda s_: s_.replace("-", "$-$")  # noqa: E731
    pct = lambda v: "--" if pd.isna(v) else f"{v * 100:.0f}" + r"\%"  # noqa: E731
    r0, r1, r2 = cf_df.iloc[0], cf_df.iloc[1], cf_df.iloc[2]
    fm = lambda v: neg(f"{v:.3f}")  # noqa: E731
    lines = [r"\begin{tabular}{lccc}", r"\toprule",
             r" & \makecell{插混\（占比系数法）} & \makecell{插混\（对数辆数法）} & \makecell{纯电\（对数辆数法）} \\", r"\midrule",
             f"终裁后第一阶段占比差系数 D1 & {fm(r0['D1系数'])} ({r0['D1标准误']:.3f}) & -- & -- \\\\",
             f"终裁后第二阶段占比差系数 D2 & {fm(r0['D2系数'])} ({r0['D2标准误']:.3f}) & -- & -- \\\\",
             f"对数双重差分系数 $\gamma$ & -- & {fm(r1['γ'])} ({r1['γ标准误']:.3f}) & {fm(r2['γ'])} ({r2['γ标准误']:.3f}) \\\\",
             f"实际辆数 & {f0(r0['实际辆数'])} & {f0(r1['实际辆数'])} & {f0(r2['实际辆数'])} \\\\",
             f"反事实辆数 & {f0(r0['反事实辆数'])} & {f0(r1['反事实辆数'])} & {f0(r2['反事实辆数'])} \\\\",
             f"归因于关税的辆数 & {f0(r0['归因辆数'])} & {f0(r1['归因辆数'])} & {neg(f0(r2['归因辆数']))} \\\\",
             f"95\% 置信区间 & [{f0(r0['下限95'])}, {f0(r0['上限95'])}] & [{f0(r1['下限95'])}, {f0(r1['上限95'])}] & [{neg(f0(r2['下限95']))}, {neg(f0(r2['上限95']))}] \\\\",
             f"实际增量（相对基准期月均） & {f0(r0['实际增量（相对基准期月均）'])} & {f0(r1['实际增量（相对基准期月均）'])} & {f0(r2['实际增量（相对基准期月均）'])} \\\\",
             f"归因占实际增量比例 & {pct(r0['归因辆数占实际增量比例'])} & {pct(r1['归因辆数占实际增量比例'])} & -- \\\\",
             r"\bottomrule", r"\end{tabular}"]
    (TABLES / "magnitude_cf_m3a.tex").write_text("\n".join(lines) + "\n", encoding="utf-8")
    pd.set_option("display.width", 250)
    print(dec.round(3).to_string(index=False))
    print(cf_df.round(3).to_string(index=False))


if __name__ == "__main__":
    main()
