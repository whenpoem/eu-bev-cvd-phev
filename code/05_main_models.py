# -*- coding: utf-8 -*-
"""主模型：M1 中国对欧内部、M2 目的国对照（欧盟 vs 英国）、M3 来源国对照。
时间序列回归的系数为 OLS，标准误一律为保守版 AR(1)（analysis_utils.ts_reg 的默认设定）：
用 OLS 残差估计一阶自相关 rho，小样本修正 rho + (1+3rho)/T，取 max(.,0)，截断在 0.95 以内，Omega_ts = s^2 rho^|t-s|，t(T-k) 检验；rho 修正后不超过 0 时等于普通标准误。
M3(b)(c) 为面板，按来源国聚类（仅 7 个聚类，p 值用 t(G-1)）。"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from analysis_utils import (CONTROLS, MONTHS, TABLES, bundle, coef_table_tex, derive, full_fe_ddd, load_panels,  # noqa: E402
                            long_gap_panel, panel_phase_reg, phase_terms, ts_reg, tidy)

LAB = {
    "m1_gap_PHEV": "插混 $-$ 纯电（对数辆数差）", "m1_gap_HEV": "混动 $-$ 纯电（对数辆数差）", "m1_gap_ICE": "传统汽油车 $-$ 纯电（对数辆数差）",
    "m1_s": "插混占比 $s$", "m1_s2": "混动类占比 $s_2$",
    "m2_d_BEV": "纯电（欧盟 $-$ 英国）", "m2_d_PHEV": "插混（欧盟 $-$ 英国）", "m2_d_HEV": "混动（欧盟 $-$ 英国）",
    "m2_ddd_PHEV": "三重差分：插混 $-$ 纯电", "m2_ddd_HEV": "三重差分：混动 $-$ 纯电",
    "m2_ds": "插混占比差 $s^{EU}-s^{UK}$", "m2_ds2": "混动类占比差 $s_2^{EU}-s_2^{UK}$",
    "m3_d_BEV": "纯电（中国 $-$ 对照）", "m3_d_PHEV": "插混（中国 $-$ 对照）", "m3_d_HEV": "混动（中国 $-$ 对照）",
    "m3_ddd_PHEV": "三重差分：插混 $-$ 纯电", "m3_ddd_HEV": "三重差分：混动 $-$ 纯电",
    "m3_ds": "插混占比差 $s^{CN}-s^{对照}$", "m3_ds2": "混动类占比差 $s_2^{CN}-s_2^{对照}$",
    "m4_ddd": "M4 三重差分（占比）",
    "b_ddd": "三重差分：插混 $-$ 纯电", "b_ddd_HEV": "三重差分：混动 $-$ 纯电", "b_s": "插混占比 $s$", "b_s2": "混动类占比 $s_2$",
}
SPECS = ["split", "merged"]


def ts_block(d, model, outcomes):
    rows = []
    for spec in SPECS:
        for o in outcomes:
            res, _ = ts_reg(d[o], spec)
            rows += tidy(res, model, spec, o)
    return pd.DataFrame(rows)


def write_model(df, name, outcomes):
    df.to_csv(TABLES / f"{name}.csv", index=False, encoding="utf-8-sig")
    for spec in SPECS:
        sub = df[(df["设定"] == spec)]
        coef_table_tex(sub, outcomes, LAB, phase_terms(spec), TABLES / f"{name}_{spec}.tex")


MAIN_COLS = [("m1_s", "(1) M1\\\\中国对欧盟内部"), ("m3_ds", "(2) M3(a)\\\\中国 vs 其他来源国（欧盟）"),
             ("m2_ds", "(3) M2\\\\欧盟 vs 英国（中国出口）"), ("m4_ddd", "(4) M4\\\\三重差分")]


def main_table(d, outcomes, name, caption_cols=None):
    """主表：列为各模型，行为阶段；系数下方括号内为保守版 AR(1) 标准误。"""
    rows = []
    for spec in SPECS:
        for k, _ in outcomes:
            if k not in d.columns:
                continue
            res, _i = ts_reg(d[k], spec)
            for r in tidy(res, k, spec, k):
                rows.append(r)
    df = pd.DataFrame(rows).rename(columns={"模型": "列"})
    df.to_csv(TABLES / f"{name}.csv", index=False, encoding="utf-8-sig")
    from analysis_utils import stars, fmt, PHASE_CN
    lines = [r"\begin{tabular}{l" + "c" * len(outcomes) + "}", r"\toprule",
             "阶段 & " + " & ".join(r"\makecell{" + lab + "}" for _, lab in outcomes) + r" \\", r"\midrule"]
    for spec, terms, head in [("split", ["A", "P", "D1", "D2"], None), ("merged", ["A", "P", "D"], "合并终裁后（D）版本")]:
        if head:
            lines += [r"\midrule", r"\multicolumn{" + str(len(outcomes) + 1) + r"}{l}{" + head + r"} \\"]
        for t in terms:
            r1, r2 = [PHASE_CN[t]], [""]
            for k, _ in outcomes:
                s_ = df[(df["设定"] == spec) & (df["列"] == k) & (df["阶段"] == t)]
                if s_.empty:
                    r1.append("--"); r2.append("")
                else:
                    r = s_.iloc[0]
                    r1.append(fmt(r["系数"], 3) + stars(r["p"])); r2.append("(" + fmt(r["标准误"], 3) + ")")
            lines += [" & ".join(r1) + r" \\", " & ".join(r2) + r" \\"]
        r3 = ["样本量"]
        r4 = ["$R^2$"]
        for k, _ in outcomes:
            s_ = df[(df["设定"] == spec) & (df["列"] == k)]
            r3.append("--" if s_.empty else str(int(s_["样本量"].iloc[0])))
            r4.append("--" if s_.empty else fmt(s_["R2"].iloc[0], 3))
        lines += [" & ".join(r3) + r" \\", " & ".join(r4) + r" \\"]
    lines += [r"\bottomrule", r"\end{tabular}"]
    (TABLES / f"{name}.tex").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return df


def main():
    po, pdst = load_panels()
    b = bundle(po, pdst, "main", "q")
    d = derive(b)
    d.to_csv(TABLES / "series_main_monthly.csv", encoding="utf-8-sig")

    # ---------------- M1 ----------------
    o1 = ["m1_gap_PHEV", "m1_gap_HEV", "m1_gap_ICE", "m1_s", "m1_s2"]
    m1 = ts_block(d, "M1 中国对欧盟内部", o1)
    write_model(m1, "m1_within_china_eu", o1)

    # ---------------- M2 ----------------
    o2 = ["m2_d_BEV", "m2_d_PHEV", "m2_d_HEV", "m2_ddd_PHEV", "m2_ddd_HEV", "m2_ds", "m2_ds2"]
    m2 = ts_block(d, "M2 目的国对照（欧盟 vs 英国）", o2)
    write_model(m2, "m2_destination_control", o2)

    # M2 面板等价性核对
    chk = []
    for spec in SPECS:
        full = full_fe_ddd({"EU": b["EU"], "UK": b["UK"]}, "EU", spec)
        res, _ = ts_reg(d["m2_ddd_PHEV"], spec)
        for i, nm in enumerate(res._names):
            if nm == "const":
                continue
            chk.append({"模型": "M2", "设定": spec, "阶段": nm, "面板固定效应估计": full[nm], "差分序列估计": float(res.params[i]),
                        "绝对差": abs(full[nm] - float(res.params[i]))})

    # ---------------- M3(a) ----------------
    o3 = ["m3_d_BEV", "m3_d_PHEV", "m3_d_HEV", "m3_ddd_PHEV", "m3_ddd_HEV", "m3_ds", "m3_ds2"]
    m3a = ts_block(d, "M3(a) 来源国对照：合并对照", o3)
    write_model(m3a, "m3a_origin_pooled", o3)

    # ---------------- M4 ----------------
    o4 = ["m4_ddd", "m4_s_CN_EU", "m4_s_CN_UK", "m4_s_OT_EU", "m4_s_OT_UK"]
    LAB.update({"m4_s_CN_EU": "插混占比：中国→欧盟", "m4_s_CN_UK": "插混占比：中国→英国", "m4_s_OT_EU": "插混占比：其他来源国→欧盟",
                "m4_s_OT_UK": "插混占比：其他来源国→英国"})
    m4 = ts_block(d, "M4 来源国x目的地三重差分（占比）", o4)
    write_model(m4, "m4_triple_origin_dest", o4)
    main_table(d, MAIN_COLS, "main_share")
    main_table(d.assign(**{}), [("m1_s2", "(1) M1\\\\中国对欧盟内部"), ("m3_ds2", "(2) M3(a)\\\\中国 vs 其他来源国（欧盟）"),
                            ("m2_ds2", "(3) M2\\\\欧盟 vs 英国（中国出口）")], "main_share_s2")

    # ---------------- M3(b) 面板 ----------------
    units = ["CN"] + CONTROLS
    O = b["O"]
    rows = []
    for spec in SPECS:
        for key, oc in [("b_ddd", "ddd"), ("b_ddd_HEV", "ddd_HEV"), ("b_s", "s"), ("b_s2", "s2")]:
            long = long_gap_panel(units, O, oc)
            for r in panel_phase_reg(long, "CN", spec, cluster=True):
                r.update({"模型": "M3(b) 来源国对照：面板", "设定": spec, "结果变量": key})
                rows.append(r)
    m3b = pd.DataFrame(rows)[["模型", "设定", "结果变量", "阶段", "系数", "标准误", "t", "p", "样本量", "R2", "聚类数"]]
    ob = ["b_ddd", "b_ddd_HEV", "b_s", "b_s2"]
    write_model(m3b, "m3b_origin_panel", ob)
    for spec in SPECS:  # 核对差分形式与完全固定效应形式
        full = full_fe_ddd({u: O[u] for u in units}, "CN", spec)
        sub = m3b[(m3b["设定"] == spec) & (m3b["结果变量"] == "b_ddd")].set_index("阶段")
        for nm, v in full.items():
            chk.append({"模型": "M3(b)", "设定": spec, "阶段": nm, "面板固定效应估计": v, "差分序列估计": float(sub.loc[nm, "系数"]),
                        "绝对差": abs(v - float(sub.loc[nm, "系数"]))})
    chk = pd.DataFrame(chk)
    chk.to_csv(TABLES / "check_panel_equivalence.csv", index=False, encoding="utf-8-sig")
    print("面板与差分序列点估计最大绝对差：", chk.groupby("模型")["绝对差"].max().to_dict())

    # ---------------- M3(c) 安慰剂（空间置换） ----------------
    crow = []
    for key, oc in [("ddd", "ddd"), ("s", "s")]:
        coefs = {}
        long = long_gap_panel(units, O, oc)
        r = [x for x in panel_phase_reg(long, "CN", "merged", cluster=True) if x["阶段"] == "D"][0]
        coefs["CN"] = r
        for k in CONTROLS:
            us = [u for u in CONTROLS]
            long = long_gap_panel(us, O, oc)
            r = [x for x in panel_phase_reg(long, k, "merged", cluster=True) if x["阶段"] == "D"][0]
            coefs[k] = r
        s = pd.Series({k: v["系数"] for k, v in coefs.items()})
        rank = int(s.rank(ascending=False)[ "CN"])
        for k, v in coefs.items():
            crow.append({"结果变量": key, "被当作处理组的来源国": k, "系数_D": v["系数"], "标准误": v["标准误"], "p": v["p"],
                         "按系数降序的名次": int(s.rank(ascending=False)[k]), "对照单位数": 6 if k == "CN" else 5,
                         "中国名次": rank, "总数": 7, "置换p值（单侧，名次/7）": rank / 7})
    m3c = pd.DataFrame(crow)
    m3c.to_csv(TABLES / "m3c_placebo_units.csv", index=False, encoding="utf-8-sig")
    # tex
    lines = [r"\begin{tabular}{lcccc}", r"\toprule", r"被当作处理组的来源国 & \multicolumn{2}{c}{插混 $-$ 纯电（三重差分）} & \multicolumn{2}{c}{插混占比 $s$} \\",
             r"\cmidrule(lr){2-3}\cmidrule(lr){4-5}", r" & 系数 & 名次 & 系数 & 名次 \\", r"\midrule"]
    for k in ["CN"] + CONTROLS:
        a = m3c[(m3c["结果变量"] == "ddd") & (m3c["被当作处理组的来源国"] == k)].iloc[0]
        c = m3c[(m3c["结果变量"] == "s") & (m3c["被当作处理组的来源国"] == k)].iloc[0]
        name = "中国（真实处理组）" if k == "CN" else k
        lines.append(f"{name} & {a['系数_D']:.3f} & {a['按系数降序的名次']} & {c['系数_D']:.3f} & {c['按系数降序的名次']} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    (TABLES / "m3c_placebo_units.tex").write_text("\n".join(lines) + "\n", encoding="utf-8")

    # 屏幕摘要
    def show(df, model_col_filter, spec, outcomes, terms):
        s = df[(df["设定"] == spec) & df["结果变量"].isin(outcomes) & df["阶段"].isin(terms)]
        print(s[["结果变量", "阶段", "系数", "标准误", "p"]].round(4).to_string(index=False))

    print("--- main"); print(pd.read_csv(TABLES / "main_share.csv")[lambda x: x["设定"] == "split"][["列", "阶段", "系数", "标准误", "p"]].round(4).to_string(index=False))
    print("--- M1 split"); show(m1, None, "split", o1, ["A", "P", "D1", "D2"])
    print("--- M2 split"); show(m2, None, "split", o2, ["D1", "D2"])
    print("--- M3a merged"); show(m3a, None, "merged", o3, ["D"])
    print("--- M3b merged"); show(m3b, None, "merged", ob, ["D"])
    print(m3c.round(4).to_string(index=False))


if __name__ == "__main__":
    main()
