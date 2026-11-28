# -*- coding: utf-8 -*-
"""稳健性：针对主表 (2) M3(a)、(3) M2、(4) M4 三列的 D1 和 D2 系数逐项重估；PPML（对数三重差分）放附录。
标准误默认为保守版 AR(1)；(g)(h) 两行系数与基准相同，分别换成普通标准误和 6 阶 Newey-West；(k) 行把 D1 拆成 D1a、D1b。"""
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

sys.path.insert(0, str(Path(__file__).resolve().parent))
from analysis_utils import (CONTROLS, MAIN_START, MONTHS, TABLES, bundle, derive, fmt, load_panels, phase_of, phase_X, ppml_ddd,  # noqa: E402
                            stars, ts_reg)

warnings.filterwarnings("ignore", category=UserWarning)

SERIES = [("m3_ds", "(2) M3(a)"), ("m2_ds", "(3) M2"), ("m4_ddd", "(4) M4")]
TERMS = ["D1", "D2"]
BASE = dict(method="main", measure="q", start=MAIN_START, end="2026-09", drop_P=False, se="ar1", maxlags=6, placebo=False, controls=tuple(CONTROLS))


def compute(po, pdst, **kw):
    cfg = {**BASE, **kw}
    b = bundle(po, pdst, cfg["method"], cfg["measure"], list(cfg["controls"]))
    d = derive(b)
    idx = [m for m in MONTHS if cfg["start"] <= m <= cfg["end"]]
    if cfg["placebo"]:
        idx = [m for m in idx if m <= "2023-09"]
    if cfg["drop_P"]:
        idx = [m for m in idx if phase_of(m) != "P"]
    out = {}
    for key, _ in SERIES:
        y = d.loc[idx, key]
        if cfg["placebo"]:
            X = pd.DataFrame({"const": 1.0, "Post": [1.0 if m >= "2022-07" else 0.0 for m in y.index]}, index=y.index)
            res, _i = ts_reg(y, maxlags=cfg["maxlags"], X=X, start=cfg["start"], se=cfg["se"])
            terms = [("D1", "Post"), ("D2", "Post")]
        else:
            res, _i = ts_reg(y, "split", cfg["maxlags"], start=cfg["start"], se=cfg["se"])
            terms = [(t, t) for t in TERMS]
        for t, nm in terms:
            i = res._names.index(nm)
            out[(key, t)] = {"coef": float(res.params[i]), "se": float(res.bse[i]), "p": float(res.pvalues[i]), "n": int(res.nobs),
                         "rho_hat": res.rho_hat, "rho_tilde": res.rho_tilde}
    return out


def main():
    po, pdst = load_panels()
    tests = [("基准（主设定：基准期 2023-01 至 2023-09）", {}),
             ("(a) 长基准（2021-01 至 2023-09）", dict(start="2021-01")),
             ("(b) 样本截至 2026-05", dict(end="2026-05")),
             ("(c) 欧盟侧使用未剔除的合计数据（raw）", dict(method="raw")),
             ("(d) 剔除门槛改为 5000 欧元", dict(method="t5000")),
             ("(e) 进口金额代替辆数计算占比", dict(measure="v")),
             ("(f) 剔除临时税期（2024-07 至 2024-10）", dict(drop_P=True)),
             ("(g) 普通标准误", dict(se="ols")),
             ("(h) Newey-West 6 阶", dict(se="nw", maxlags=6)),
             ("(i) 安慰剂时点：2021-01 至 2023-09，2022-07 起为“处理”", dict(placebo=True, start="2021-01"))]
    rows = []
    for name, kw in tests:
        r = compute(po, pdst, **kw)
        for (k, t), v in r.items():
            rows.append({"检验": name, "序列": k, "阶段": t, **v})
    # (j) 留一法：只保留最大值和最小值（仅 M3(a)；M2、M4 不使用合并对照）
    loo = {}
    for k in CONTROLS:
        kept = tuple(c for c in CONTROLS if c != k)
        loo[k] = compute(po, pdst, controls=kept)
    for t in TERMS:
        vals = {k: loo[k][("m3_ds", t)] for k in CONTROLS}
        kmin = min(vals, key=lambda z: vals[z]["coef"])
        kmax = max(vals, key=lambda z: vals[z]["coef"])
        rows.append({"检验": "(j) 留一法：最小值", "序列": "m3_ds", "阶段": t, **vals[kmin], "剔除": kmin})
        rows.append({"检验": "(j) 留一法：最大值", "序列": "m3_ds", "阶段": t, **vals[kmax], "剔除": kmax})
    # (k) 终裁后第一阶段拆分：D1a = 2024-11 至 2025-03，D1b = 2025-04 至 2025-06（其余阶段不变）
    split_rows = []
    d = derive(bundle(po, pdst, "main", "q"))
    for key, _ in SERIES:
        y = d[key].loc[[m for m in MONTHS if m >= MAIN_START]].dropna()
        X = phase_X(list(y.index), "split")
        X["D1a"] = X["D1"] * np.array([1.0 if m <= "2025-03" else 0.0 for m in y.index])
        X["D1b"] = X["D1"] - X["D1a"]
        X = X.drop(columns="D1")
        res, _i = ts_reg(y, X=X)
        for nm in ["D1a", "D1b", "D2"]:
            i = res._names.index(nm)
            split_rows.append({"序列": key, "阶段": nm, "coef": float(res.params[i]), "se": float(res.bse[i]), "p": float(res.pvalues[i]),
                               "n": int(res.nobs), "rho_hat": res.rho_hat, "rho_tilde": res.rho_tilde})
    sp = pd.DataFrame(split_rows)
    sp.to_csv(TABLES / "robustness_d1_split.csv", index=False, encoding="utf-8-sig")
    KNAME = "(k) 终裁后第一阶段拆分（D1 列为 D1a，D2 列为 D1b）"
    for key, _ in SERIES:
        for src, dst in (("D1a", "D1"), ("D1b", "D2")):
            r_ = sp[(sp["序列"] == key) & (sp["阶段"] == src)].iloc[0]
            rows.append({"检验": KNAME, "序列": key, "阶段": dst, "coef": r_["coef"], "se": r_["se"], "p": r_["p"], "n": r_["n"],
                         "rho_hat": r_["rho_hat"], "rho_tilde": r_["rho_tilde"]})
    df = pd.DataFrame(rows)
    df.to_csv(TABLES / "robustness_long.csv", index=False, encoding="utf-8-sig")

    cols = [(k, t) for k, _ in SERIES for t in TERMS]
    head = [f"{lab}：{'终裁后第一段' if t == 'D1' else '终裁后第二段'}" for (k, lab) in SERIES for t in TERMS]
    order = list(dict.fromkeys(df["检验"]))
    lines = [r"\begin{tabular}{l" + "c" * 6 + "}", r"\toprule",
             "检验 & " + " & ".join(r"\makecell{" + h.replace("：", r"\\") + "}" for h in head) + r" \\", r"\midrule"]
    wide = []
    for o in order:
        r1, r2 = [o.replace("“", "``").replace("”", "''")], [""]
        wr = {"检验": o}
        for (k, t) in cols:
            s = df[(df["检验"] == o) & (df["序列"] == k) & (df["阶段"] == t)]
            if s.empty:
                r1.append("--"); r2.append("")
            else:
                s = s.iloc[0]
                r1.append(fmt(s["coef"], 3) + stars(s["p"])); r2.append("(" + fmt(s["se"], 3) + ")")
                wr[f"{k}_{t}"] = s["coef"]; wr[f"{k}_{t}_se"] = s["se"]; wr[f"{k}_{t}_p"] = s["p"]
        wide.append(wr)
        lines += [" & ".join(r1) + r" \\", " & ".join(r2) + r" \\"]
        if o.startswith("基准"):
            lines.append(r"\midrule")
    lines += [r"\bottomrule", r"\end{tabular}"]
    (TABLES / "robustness_summary.tex").write_text("\n".join(lines) + "\n", encoding="utf-8")
    pd.DataFrame(wide).to_csv(TABLES / "robustness_summary.csv", index=False, encoding="utf-8-sig")

    # ---- 附录：对数三重差分的 PPML（辆数水平值，固定效应 unit×动力、动力×月份、unit×月份）----
    b = bundle(po, pdst, "main", "q")
    prow = []
    r, G, conv = ppml_ddd({"EU": b["EU"], "UK": b["UK"]}, "EU", "split", cluster_by="time")
    for t in TERMS:
        be, se = r[t]
        prow.append({"面板": "M2（EU×{BEV,PHEV}，按月份聚类）", "阶段": t, "β": be, "exp(β)-1": np.exp(be) - 1, "标准误(delta)": np.exp(be) * se,
                     "p": float(2 * (1 - stats.norm.cdf(abs(be / se)))), "聚类数": G, "收敛": conv})
    units = {u: b["O"][u] for u in ["CN"] + list(CONTROLS)}
    r, G, conv = ppml_ddd(units, "CN", "split", cluster_by="unit")
    for t in TERMS:
        be, se = r[t]
        prow.append({"面板": "M3(b)（7 个来源国，按来源国聚类）", "阶段": t, "β": be, "exp(β)-1": np.exp(be) - 1, "标准误(delta)": np.exp(be) * se,
                     "p": float(2 * (1 - stats.t.cdf(abs(be / se), G - 1))), "聚类数": G, "收敛": conv})
    pp = pd.DataFrame(prow)
    pp.to_csv(TABLES / "robustness_ppml_appendix.csv", index=False, encoding="utf-8-sig")
    lines = [r"\begin{tabular}{llccc}", r"\toprule", r"面板 & 阶段 & $\exp(\hat\beta)-1$ & 标准误 & $p$ 值 \\", r"\midrule"]
    TIMES = r"$\times$"
    for _, r_ in pp.iterrows():
        pan = r_["面板"].replace("×", TIMES)
        ph = "终裁后第一段" if r_["阶段"] == "D1" else "终裁后第二段"
        lines.append(pan + " & " + ph + " & " + fmt(r_["exp(β)-1"], 3) + stars(r_["p"]) + " & " + fmt(r_["标准误(delta)"], 3) + " & " + fmt(r_["p"], 3) + r" \\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    (TABLES / "robustness_ppml_appendix.tex").write_text("\n".join(lines) + "\n", encoding="utf-8")
    pd.set_option("display.width", 250)
    print(pd.DataFrame(wide).filter(regex="^检验|^m.*_D.$").round(3).to_string(index=False))
    print(df[df["检验"].str.startswith("(j)")][["检验", "阶段", "coef", "剔除"]])
    print(sp.round(4).to_string(index=False))
    print(pp)


if __name__ == "__main__":
    main()
