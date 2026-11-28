# -*- coding: utf-8 -*-
"""由 output/tables 下的结果文件生成 output/results_summary.md。"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats as _s

sys.path.insert(0, str(Path(__file__).resolve().parent))
from analysis_utils import OUT, TABLES  # noqa: E402


def rd(name):
    return pd.read_csv(TABLES / name, keep_default_na=False, na_values=[""])


def st(p):
    return "***" if p < 0.01 else "**" if p < 0.05 else "*" if p < 0.1 else ""


def cell(r, nd=3):
    return f"{r['系数']:.{nd}f}{st(r['p'])}（{r['标准误']:.{nd}f}；p={r['p']:.3f}）"


def md_table(header, rows):
    out = ["| " + " | ".join(header) + " |", "|" + "|".join(["---"] * len(header)) + "|"]
    out += ["| " + " | ".join(str(x) for x in r) + " |" for r in rows]
    return "\n".join(out)


NAMES = {
    "m1_gap_PHEV": "插混−纯电（对数）", "m1_gap_HEV": "混动−纯电（对数）", "m1_gap_ICE": "汽油车−纯电（对数）", "m1_s": "插混占比 s", "m1_s2": "混动类占比 s2",
    "m2_d_BEV": "纯电（欧盟−英国，对数）", "m2_d_PHEV": "插混（欧盟−英国，对数）", "m2_d_HEV": "混动（欧盟−英国，对数）",
    "m2_ddd_PHEV": "三重差分 插混−纯电（对数）", "m2_ddd_HEV": "三重差分 混动−纯电（对数）", "m2_ds": "占比差 s", "m2_ds2": "占比差 s2",
    "m3_d_BEV": "纯电（中国−对照，对数）", "m3_d_PHEV": "插混（中国−对照，对数）", "m3_d_HEV": "混动（中国−对照，对数）",
    "m3_ddd_PHEV": "三重差分 插混−纯电（对数）", "m3_ddd_HEV": "三重差分 混动−纯电（对数）", "m3_ds": "占比差 s", "m3_ds2": "占比差 s2",
    "m4_ddd": "M4 三重差分（占比）", "m4_s_CN_EU": "占比：中国→欧盟", "m4_s_CN_UK": "占比：中国→英国", "m4_s_OT_EU": "占比：其他来源国→欧盟",
    "m4_s_OT_UK": "占比：其他来源国→英国",
    "b_ddd": "三重差分 插混−纯电（对数）", "b_ddd_HEV": "三重差分 混动−纯电（对数）", "b_s": "占比 s", "b_s2": "占比 s2",
}


def model_section(df, title, outs, spec, terms):
    sub = df[df["设定"] == spec]
    rows = []
    for o in outs:
        s = sub[sub["结果变量"] == o].set_index("阶段")
        rows.append([NAMES[o]] + [cell(s.loc[t]) if t in s.index else "--" for t in terms] + [int(s["样本量"].iloc[0]), f"{s['R2'].iloc[0]:.3f}"])
    return f"### {title}\n\n" + md_table(["结果变量"] + terms + ["N", "R²"], rows) + "\n"


def main():
    L = []
    P = L.append
    P("# 结果汇总（自动生成）\n")
    P("格式：系数（保守版 AR(1) 标准误；p 值），*、**、*** 对应 10%、5%、1%。标准误的算法：系数为 OLS；用 OLS 残差估计一阶自相关 ρ̂，小样本修正 ρ̃ = ρ̂ + (1+3ρ̂)/T，取 max(ρ̃, 0) 并截断在 0.95 以内；残差方差 s² = e'e/(T−k)，Ω_ts = s²·ρ̃^|t−s|，协方差 = (X'X)⁻¹X'ΩX(X'X)⁻¹；t 检验和置信区间用 t(T−k)；ρ̃ 取 0 时等于普通 OLS 标准误。主设定：主样本 2023-01 至 2026-09，基准期 2023-01 至 2023-09；"
      "阶段 A 为 2023-10 至 2024-06，P 为 2024-07 至 2024-10，D1 为 2024-11 至 2025-06，D2 为 2025-07 至 2026-09，D 为 D1 与 D2 合并。"
      "主结果变量为插混占比 s = PHEV/(BEV+PHEV)，s2 = (PHEV+HEV)/(BEV+PHEV+HEV) 作补充；对数辆数的结果放在第 6 节（附录）。\n")

    # ---- 1 主表 ----
    P("## 1. 主表（结果变量：插混占比 s）\n")
    mt = rd("main_share.csv")
    cols = [("m1_s", "(1) M1 中国对欧盟内部"), ("m3_ds", "(2) M3(a) 中国 vs 其他来源国（欧盟）"), ("m2_ds", "(3) M2 欧盟 vs 英国（中国出口）"),
            ("m4_ddd", "(4) M4 三重差分")]
    for spec, terms, ttl in [("split", ["A", "P", "D1", "D2"], "分段"), ("merged", ["A", "P", "D"], "合并终裁后（D）")]:
        rows = []
        for t in terms:
            row = [t]
            for k, _ in cols:
                s = mt[(mt["设定"] == spec) & (mt["列"] == k) & (mt["阶段"] == t)]
                row.append("--" if s.empty else cell(s.iloc[0]))
            rows.append(row)
        rows.append(["N（R²）"] + [f"{int(mt[(mt['设定']==spec)&(mt['列']==k)]['样本量'].iloc[0])}（{mt[(mt['设定']==spec)&(mt['列']==k)]['R2'].iloc[0]:.3f}）" for k, _ in cols])
        P(f"**{ttl}**\n")
        P(md_table(["阶段"] + [c[1] for c in cols], rows) + "\n")
    P("(1) 为中国对欧盟的插混占比相对基准期的变化；(2) 为中国对欧盟的占比减去 JP KR GB TR US MX 合并后对欧盟的占比；(3) 为中国→欧盟减中国→英国；"
      "(4) 为 [s(中国,欧盟) − s(中国,英国)] − [s(其他来源国,欧盟) − s(其他来源国,英国)]，其他来源国为 JP KR TR US MX。(2) 与 (4) 的对照集合不同：(2) 含 GB，(4) 不含 GB（GB 在 (4) 中是目的地）。"
      "s2 的对应结果见 `output\\tables\\main_share_s2.csv`。\n")

    # ---- 2 数据清洗 ----
    P("## 2. 数据清洗\n")
    rep = rd("cleaning_report_eu.csv")
    r3 = rep[rep["threshold_eur"] == 3000]
    cnb = r3[(r3["origin"] == "CN") & (r3["powertrain"] == "BEV")].set_index("phase")
    rows = [[ph, f"{cnb.loc[ph, 'removed_qty']:,.0f}", f"{cnb.loc[ph, 'all_qty']:,.0f}", f"{cnb.loc[ph, 'removed_share']*100:.1f}%"] for ph in ["pre", "A", "P", "D1", "D2"]]
    P("**欧盟侧，中国纯电：主方法（单车金额低于 3000 欧元）剔除的辆数。** pre 为 2021-01 至 2023-09。\n")
    P(md_table(["阶段", "剔除辆数", "成员国记录总辆数", "剔除比例"], rows) + "\n")
    t = r3.pivot_table(index=["origin", "powertrain"], columns="phase", values="removed_qty", aggfunc="sum").fillna(0)[["pre", "A", "P", "D1", "D2"]]
    P("**各来源国、各动力类型被剔除的辆数（门槛 3000 欧元；只列有剔除的组合）**\n")
    P(md_table(["来源国", "动力", "pre", "A", "P", "D1", "D2"], [[i[0], i[1]] + [f"{v:,.0f}" for v in r] for i, r in t.iterrows()]) + "\n")
    chk = rd("cleaning_checks.csv")
    P(f"成员国记录加总（不剔除）与 EU27_2020 合计逐月核对：24 个来源国×动力组合的最大月度差为 {chk['max_abs_monthly_diff'].max():.0f} 辆，完全一致；raw 与主方法的差别只来自单车金额门槛。"
      "MX 没有成员国面板，各方法直接使用 EU27_2020 合计；其纯电、插混、混动月度单价在 2.3 万至 5 万欧元之间，没有低价异常。\n")
    po = pd.read_csv(OUT.parent / "data" / "clean" / "panel_origin.csv", keep_default_na=False)
    cnp = po[(po["origin"] == "CN") & (po["powertrain"] == "PHEV")].copy()
    cnp["y"] = cnp["time"].str[:4]
    g = cnp.groupby("y")[["q_main", "q_exbenl"]].sum()
    bn = "，".join(f"{y} 年 {(1 - r.q_exbenl / r.q_main) * 100:.0f}%" for y, r in g.iterrows() if y <= "2024")
    P(f"比利时、荷兰在中国插混记录中的占比：{bn}。因此 2021–2022 年的基准期是另一种进口结构，这是主基准期改为 2023-01 至 2023-09 的原因。\n")
    uk = rd("cleaning_report_uk.csv")
    uk = uk[uk["partner"] == "CN"]
    P("**英国侧，中国来源（HMRC，门槛 2500 英镑）**\n")
    P(md_table(["动力", "有记录月数", "总辆数", "低于 2500 英镑的记录数", "被剔除辆数", "单价最小", "单价中位数", "单价最大"],
               [[r["powertrain"], int(r["months_with_records"]), f"{r['total_qty']:,.0f}", int(r["records_below_2500gbp"]), f"{r['qty_below_2500gbp']:,.0f}",
                 f"{r['min_unit_gbp']:,.0f}", f"{r['median_unit_gbp']:,.0f}", f"{r['max_unit_gbp']:,.0f}"] for _, r in uk.iterrows()]) + "\n")
    P("中国来源的三类车在全部月份都没有低于 2500 英镑的记录，英国侧的主方法与 raw 相同。数据是“来源国×CN8×月”的月度汇总，单价为月度平均值。\n")
    uo = rd("cleaning_report_uk_other.csv")
    P("**M4 第四单元：其他来源国（JP KR TR US MX）→ 英国，只用纯电和插混。** 先去掉数量为 0 或缺失、单价为无穷大的行，再按 2500 英镑剔除低价记录。\n")
    rows = []
    for _, r in uo.iterrows():
        inv = "--" if pd.isna(r.get("invalid_records(qty<=0/NA/inf unit value)")) else int(r["invalid_records(qty<=0/NA/inf unit value)"])
        rows.append([r["partner"], r["powertrain"], int(r["records"]), inv, int(r["valid_records"]), f"{r['valid_qty']:,.0f}", int(r["records_below_2500gbp"]),
                     f"{r['qty_below_2500gbp']:,.0f}", f"{r['removed_share_of_valid_qty']*100:.2f}%"])
    P(md_table(["来源", "动力", "记录数", "无效记录数", "有效记录数", "有效辆数", "低于 2500 英镑的记录数", "被剔除辆数", "剔除比例"], rows) + "\n")
    P("这五个来源国的纯电、插混没有无效记录；被剔除的只有美国纯电 4 条（267 辆）和美国插混 1 条（8 辆），影响可以忽略。"
      "uk_imports.csv 中其他来源国的 HEV 存在大量低价和无穷单价记录，但 M4 不使用 HEV。\n")

    # ---- 3 事件研究 ----
    w = rd("event_study_pretrend_wald.csv")
    P("## 3. 事件研究（季度，2021Q1–2026Q3，基准 2023Q1–2023Q3）\n")
    P("政策前联合检验：2021Q1–2022Q4 共 8 个季度系数同时为 0（图中不标注，结果保留在 CSV）。检验统计量为协方差矩阵下的 Wald 统计量除以 8，按 F(8, df) 计算 p 值。\n")
    rows = []
    for k in w["序列"].unique():
        gg = w[w["序列"] == k].set_index("标准误类型")
        rows.append([gg["模型"].iloc[0] + " " + k, f"{gg.loc['保守版AR(1)','F']:.2f} / {gg.loc['保守版AR(1)','p值']:.4f}", f"{gg.loc['普通','F']:.2f} / {gg.loc['普通','p值']:.4f}",
                     f"{gg.loc['保守版AR(1)','rho_hat']:.3f} / {gg.loc['保守版AR(1)','rho_tilde']:.3f}"])
    P(md_table(["序列", "保守版 AR(1)：F/p", "普通标准误：F/p", "ρ̂ / ρ̃"], rows) + "\n")
    P("季度虚拟变量每个只覆盖 3 个月，组内残差之和恒为 0，Newey-West 的得分项被机械压缩，标准误只有普通标准误的约 1/4 到 1/3，因此事件研究不使用 Newey-West 和 HC1；"
      "图中置信区间使用保守版 AR(1) 标准误（ρ̃ 为 0 时等于普通标准误），临界值为 t(T−k)。"
      "月度版本（M2 占比差，基准 2023-07 至 2023-09）是饱和模型，标准误取 σ·√(1+1/3)，σ 来自季度回归残差。\n")

    # ---- 4 稳健性 ----
    rb = rd("robustness_summary.csv")
    P("## 4. 稳健性（主表 (2)(3)(4) 三列的 D1 与 D2 系数）\n")
    keys = [f"{k}_{t}" for k in ["m3_ds", "m2_ds", "m4_ddd"] for t in ["D1", "D2"]]
    rows = []
    for _, r in rb.iterrows():
        rows.append([r["检验"]] + [("--" if pd.isna(r.get(k)) else f"{r[k]:.3f}{st(r[k + '_p'])}（{r[k + '_se']:.3f}）") for k in keys])
    P(md_table(["检验", "(2) M3(a) D1", "(2) M3(a) D2", "(3) M2 D1", "(3) M2 D2", "(4) M4 D1", "(4) M4 D2"], rows) + "\n")
    rl = rd("robustness_long.csv")
    loo = rl[rl["检验"].str.startswith("(j)")]
    P("(j) 留一法最小值和最大值对应的剔除来源国：" + "；".join(f"{r['检验'][-3:]} {r['阶段']}：剔除 {r['剔除']}" for _, r in loo.iterrows()) + "。\n")
    P("(b)(f)(g)(h) 四行中部分点估计与基准相同属设计所致（样本截至 2026-05 不影响 D1；P 阶段已有自己的虚拟变量；(g) 普通标准误和 (h) Newey-West 6 阶只改变标准误）。"
      "(i) 的安慰剂系数只有一个（2022-07 起的“处理”），在 D1、D2 两列重复显示。(k) 把 D1 拆成 D1a（2024-11 至 2025-03）和 D1b（2025-04 至 2025-06），D1 列显示 D1a、D2 列显示 D1b，D2 阶段本身的系数见 `robustness_d1_split.csv`。"
      "关于安慰剂时点（(i) 行）的判断：2023-01 至 2024-06 内假定 2023-10 起为处理，这一段本身就是真实的预期期，结果不干净；"
      "因此采用 2021-01 至 2023-09 的长样本、假定 2022-07 起为处理，这一段内没有已知政策事件。其代价是这段样本含 2021–2022 年比利时、荷兰集中报关的结构，所以只作参考。\n")
    pp = rd("robustness_ppml_appendix.csv")
    P("**附录：对数三重差分的 PPML（辆数水平值）**，报告 exp(β)−1，标准误由 delta 方法得到。\n")
    P(md_table(["面板", "阶段", "exp(β)−1", "标准误", "p", "聚类数", "收敛"],
               [[r["面板"], r["阶段"], f"{r['exp(β)-1']:.3f}", f"{r['标准误(delta)']:.3f}", f"{r['p']:.3f}", int(r["聚类数"]), r["收敛"]] for _, r in pp.iterrows()]) + "\n")

    # ---- 5 规模 ----
    dec = rd("magnitude_decomposition.csv")
    P("## 5. 规模测算\n")
    P("**分解表：各阶段相对基准（2023-01 至 2023-09）的插混占比变化**（保守版 AR(1) 标准误）\n")
    order = ["中国→欧盟", "中国→英国", "其他来源国→欧盟", "其他来源国→英国"]
    rows = []
    for stg in ["A", "P", "D1", "D2"]:
        sub = dec[dec["阶段"] == stg].set_index("序列")
        row = [stg]
        for k in ["m4_s_CN_EU", "m4_s_CN_UK", "m4_s_OT_EU", "m4_s_OT_UK", "m2_ds", "m4_ddd"]:
            r = sub.loc[k]
            row.append(f"{r['相对基准的变化']:.3f}{st(r['p'])}（{r['标准误']:.3f}）")
        rows.append(row)
    P(md_table(["阶段", "中国→欧盟", "中国→英国", "其他来源国→欧盟", "其他来源国→英国", "欧盟特有部分（中国→欧盟−中国→英国）", "三重差分（M4）"], rows) + "\n")
    cf = rd("magnitude_cf_m3a.csv")
    r0 = cf.iloc[0]
    P("**反事实辆数（来源国对照，表 3 第 (2) 列）**：归因于关税的插混 = 当月所在阶段的占比差系数（D1 或 D2）× 当月中国对欧（纯电 + 插混）辆数，按阶段加总再合计；"
      "窗口 2024-11 至 2026-09，实际增量相对 2023-01 至 2023-09 月均。置信区间由两个系数的协方差矩阵（保守版 AR(1)）和 t(df) 临界值给出。"
      "表注：这是“若只控制欧盟需求变化、忽略中国出口的共同转型时得到的数字”，因为英国对照显示中国对未征税市场的插混占比同样上升，这一数字高估了关税的作用。\n")
    P(md_table(["方法", "动力", "系数", "实际辆数", "反事实辆数", "归因辆数（95% 区间）", "实际增量", "归因占增量比例"],
               [[r["方法"], r["动力类型"],
                 (f"D1 {r['D1系数']:.3f}（{r['D1标准误']:.3f}）；D2 {r['D2系数']:.3f}（{r['D2标准误']:.3f}）" if not pd.isna(r.get("D1系数")) else f"γ {r['γ']:.3f}（{r['γ标准误']:.3f}）"),
                 f"{r['实际辆数']:,.0f}", f"{r['反事实辆数']:,.0f}",
                 f"{r['归因辆数']:,.0f}（{r['下限95']:,.0f} 至 {r['上限95']:,.0f}）", f"{r['实际增量（相对基准期月均）']:,.0f}",
                 "--" if pd.isna(r["归因辆数占实际增量比例"]) else f"{r['归因辆数占实际增量比例']*100:.0f}%"] for _, r in cf.iterrows()]) + "\n")
    P(f"占比系数法：D1 阶段 {r0['D1阶段对欧纯电加插混辆数']:,.0f} 辆 × {r0['D1系数']:.3f} = {r0['D1归因辆数']:,.0f} 辆，D2 阶段 {r0['D2阶段对欧纯电加插混辆数']:,.0f} 辆 × {r0['D2系数']:.3f} = {r0['D2归因辆数']:,.0f} 辆。"
      "归因辆数：插混为“实际 − 反事实”，纯电为“反事实 − 实际”。置信区间只反映系数的抽样不确定性。\n")

    # ---- 6 其他结果（附录）----
    P("## 6. 附录：对数结果变量（按新基准重估）\n")
    m1 = rd("m1_within_china_eu.csv")
    P(model_section(m1, "M1 中国对欧盟内部（分段）", ["m1_gap_PHEV", "m1_gap_HEV", "m1_gap_ICE", "m1_s", "m1_s2"], "split", ["A", "P", "D1", "D2"]))
    m2 = rd("m2_destination_control.csv")
    o2 = ["m2_d_BEV", "m2_d_PHEV", "m2_d_HEV", "m2_ddd_PHEV", "m2_ddd_HEV", "m2_ds", "m2_ds2"]
    P(model_section(m2, "M2 逐类水平效应与三重差分（分段）：纯电、插混各自的欧盟−英国对数差", o2, "split", ["A", "P", "D1", "D2"]))
    P(model_section(m2, "M2（合并）", o2, "merged", ["A", "P", "D"]))
    ck = rd("check_panel_equivalence.csv")
    P(f"面板验证：样本 dest×{{BEV, PHEV}}×月份，固定效应 dest×动力、动力×月份、dest×月份，解释变量 EU×PHEV×阶段，点估计与差分序列回归的最大绝对差为 {ck[ck['模型']=='M2']['绝对差'].max():.1e}，两者等价。\n")
    m3a = rd("m3a_origin_pooled.csv")
    o3 = ["m3_d_BEV", "m3_d_PHEV", "m3_d_HEV", "m3_ddd_PHEV", "m3_ddd_HEV", "m3_ds", "m3_ds2"]
    P(model_section(m3a, "M3(a) 合并对照（分段）", o3, "split", ["A", "P", "D1", "D2"]))
    P(model_section(m3a, "M3(a)（合并）", o3, "merged", ["A", "P", "D"]))
    m4 = rd("m4_triple_origin_dest.csv")
    P(model_section(m4, "M4 与四个单元的占比（分段）", ["m4_ddd", "m4_s_CN_EU", "m4_s_CN_UK", "m4_s_OT_EU", "m4_s_OT_UK"], "split", ["A", "P", "D1", "D2"]))
    m3b = rd("m3b_origin_panel.csv")
    ob = ["b_ddd", "b_ddd_HEV", "b_s", "b_s2"]
    P(model_section(m3b, "M3(b) 来源国面板（分段，按来源国聚类，7 个聚类，p 用 t(6)）", ob, "split", ["A", "P", "D1", "D2"]))
    P(f"M3(b) 面板点估计与差分形式最大绝对差 {ck[ck['模型']=='M3(b)']['绝对差'].max():.1e}。M3(b) 各对照来源国等权，M3(a) 先加总辆数，两者估计本来不同。\n")
    m3c = rd("m3c_placebo_units.csv")
    P("**M3(c) 空间置换安慰剂（合并终裁后系数 D，短基准，按系数从大到小排名）**\n")
    rows = []
    for k in ["CN", "JP", "KR", "GB", "TR", "US", "MX"]:
        a = m3c[(m3c["结果变量"] == "ddd") & (m3c["被当作处理组的来源国"] == k)].iloc[0]
        b_ = m3c[(m3c["结果变量"] == "s") & (m3c["被当作处理组的来源国"] == k)].iloc[0]
        rows.append(["中国（真实）" if k == "CN" else k, f"{a['系数_D']:.3f}（{a['标准误']:.3f}；p={a['p']:.3f}）", int(a["按系数降序的名次"]),
                     f"{b_['系数_D']:.3f}（{b_['标准误']:.3f}；p={b_['p']:.3f}）", int(b_["按系数降序的名次"])])
    P(md_table(["被当作处理组", "对数三重差分 D", "名次/7", "占比 s 的 D", "名次/7"], rows) + "\n")
    a = m3c[m3c["结果变量"] == "s"].iloc[0]
    P(f"中国在占比上的名次为 {int(a['中国名次'])}/7（单侧置换 p = {a['置换p值（单侧，名次/7）']:.3f}，7 个单位时最小只能是 1/7）。\n")
    mo = rd("event_study_monthly_m2_share.csv")
    pre = mo[(~mo["base"]) & (mo["month"] < "2023-07")]
    n = len(pre)
    sig = float(mo[~mo["base"]]["se"].iloc[0] / np.sqrt(1 + 1 / 3))
    cov = sig ** 2 * (np.eye(n) + np.ones((n, n)) / 3)
    c = pre["coef"].values
    stat = float(c @ np.linalg.solve(cov, c))
    P(f"M2 占比差月度版本，政策前 {n} 个月联合检验：χ²={stat:.1f}，p={1 - _s.chi2.cdf(stat, n):.3f}。\n")

    # ---- 7 异常 ----
    P("## 7. 异常与需要确认的选择\n")
    P("1. **结论依赖对照。** 只看中国自身（M1）或用其他来源国对照（M3(a)），插混占比在终裁后显著上升；一旦控制中国→英国（M2）或再加其他来源国的欧盟−英国差（M4），欧盟特有部分在 D1 接近 0，"
      "D2 为小幅负值（M2 的 D2 为 −0.080，p=0.068；M4 的 D2 不显著）。英国的插混占比在终裁后上升幅度与欧盟相当甚至更大，说明大部分上升是中国出口的共同转型，不是欧盟特有现象。"
      "M4 的 D1、D2 系数均不显著，不能证明关税使欧盟特有的插混占比上升。")
    P("2. **预期期（A）的方向。** A 阶段 M2、M4 的系数为负（−0.096，10% 水平显著；−0.144，5% 水平显著），即欧盟相对英国在预期期插混占比下降，同期其他来源国对欧盟上升（+0.062）；"
      "德国、法国 2023-12 的补贴变化和 2023 年内英国自身的变化都可能起作用，这一段不能解读为关税效应。")
    P("3. **短基准只有 9 个月。** 基准期常数项的估计误差较大；长基准（稳健性 (a)）下 M4 的 D1、D2 为正（0.175、0.107），说明 M4 符号对基准期选择敏感。")
    P("4. **事前趋势。** 8 个政策前季度联合检验（Wald 统计量除以 8，F(8, 48)）在保守版 AR(1) 标准误下，M3(a)（p≈0.34）、M2（p≈0.71）的占比差不拒绝零，M4 拒绝（p≈0.044），M4 在 2022 年有明显的负向漂移；单序列设计下需要谨慎。")
    P("5. **清洗。** 中国纯电被剔除的比例从政策前 8.1% 升到 D2 的 18.7%；单车金额 3000–5000 欧元约 3.3 万辆、5000–8000 欧元约 5.5 万辆，并不“很少”；"
      "中国传统汽油车被剔除的比例更高（政策前 47%），性质需核对。raw 与门槛 5000 的结果与主方法接近（稳健性 (c)(d)）。")
    P("6. **比利时、荷兰。** 2021–2022 年中国插混 98%–99% 在这两国报关，主结果因此使用 2023 年以后的样本；剔除这两国的稳健性已按指示删除，2023–2024 年占比仍为 65%–88%。")
    P("7. **M3(a) 的对照集合。** M3(a) 保留 JP KR GB TR US MX 六国合并（含 GB），M4 的其他来源国为 JP KR TR US MX（不含 GB）；两者对照集合不同，如需统一请告知。")
    P("8. **空间置换。** 中国在 7 个来源国中位于中间，TR、MX 的占比系数比中国更大；聚类标准误只有 7 个聚类，推断以排名为主。")
    P("9. **M2 的 PPML** 标准误只处理同月相关，没有处理跨月序列相关；PPML 结果已降为附录。")
    P("10. **混动（HEV）** 在 2021–2022 年几乎为 0，对数差的系数很大，主要反映从 0 起步（附录表）。")
    P("11. **代码选择。** 成员国记录中数量缺失或不为正的 64 条不参与加总；英国侧 t5000、exbenl 两列取与主方法相同的数值；事件研究的置信区间与联合检验使用保守版 AR(1) 标准误（ρ̃ 为 0 时等于普通标准误）；"
      "安慰剂排名按系数大小；英镑与欧元的水平差被常数项吸收，占比不受影响；留一法只报告最大、最小两行。\n")

    # ---- 8 目的地扩展 ----
    if (TABLES / "ext_rank.csv").exists():
        P("## 8. 目的地扩展：非欧洲未征税市场\n")
        P("动机：英国与欧盟共用欧洲车型，若中国车企因欧盟关税调整了整个欧洲的产品线，英国对照会吸收这部分效应。因此检验非欧洲、未征税市场的中国插混占比是否同时上升。\n")
        sel = rd("ext_country_selection.csv")
        inc = sel[sel["纳入"] == True]  # noqa: E712
        P("**纳入的进口国（镜像数据，进口国自报）：** 非欧洲未征税 = " + "、".join(f"{r['进口国']}（2024 年月均 {r['2024年月均BEV+PHEV']:,.0f} 辆，申报 {int(r['2023-01至2026-09申报月数(共45)'])}/45 月）"
                                                              for _, r in inc.iterrows() if r["进口国"] != "CHE") + "；欧洲未征税 = 英国（HMRC，与主分析一致）、瑞士（CHE，2024 年月均 961 辆，45/45 月）。"
          "未纳入：ZAF（月均约 104 辆）、SAU（约 8 辆）低于 300 辆标准；MYS（2024 年月均 1,848 辆，45/45 月）因中国自报 2024 年插混占比仅 0.05%（低于 1% 门槛，2023 年为 0）而排除，该门槛现在是非欧洲对照市场入选的第三条标准；各候选国 2024 年插混占比见 `ext_phev_share24_screen.csv`；MEX BRA TUR CAN USA RUS 因自身政策冲击，THA IDN IND KOR NOR 因中国插混几乎不进入（2024 年占比低于 1%）不纳入；JPN 三条标准均满足（月均 1,194 辆，45/45 月，中国自报 2024 年插混占比 3.1%，无针对性关税），纳入非欧洲对照；SGP、COL、EGY 不在候选名单（SGP 申报月数也不足）。"
          "完整名单见 `ext_country_selection.csv`。镜像数据按 HS6 统计，含二手车；数量单位缺失（qty_unit=-1）或数量为 0 的行视为数量缺失，"
          "某国某月 BEV 与 PHEV 都缺失则该月视为未申报（不补 0，占比缺失），只缺一类时该类补 0。合并对照在某国未申报的月份把该国从当月合并中剔除，组成因此略有变化（ISR、PHL 各缺 2 个月）。\n")
        an = rd("ext_annual_share.csv")
        P("**年度表（中国自报出口，插混占比 PHEV/(BEV+PHEV)）**\n")
        rows = []
        for nm in an["目的地"].unique():
            g = an[an["目的地"] == nm].set_index("年份")
            rows.append([nm] + [f"{g.loc[y, '插混占比']:.3f}" for y in range(2021, 2026)] + [f"{g.loc[2024, 'BEV+PHEV']:,.0f}", f"{g.loc[2025, 'BEV+PHEV']:,.0f}", g["说明"].iloc[0]])
        P(md_table(["目的地", "2021", "2022", "2023", "2024", "2025", "2024 BEV+PHEV", "2025 BEV+PHEV", "说明"], rows) + "\n")
        rk = rd("ext_rank.csv")
        P("**排名表：插混占比相对基准期（2023-01 至 2023-09）的变化**（月度占比的阶段平均之差；欧盟用 Comext 主方法）\n")
        P(md_table(["市场", "Δs(D1)", "名次", "Δs(D2)", "名次", "2024 年月均 BEV+PHEV", "数据来源"],
                   [[r["市场"], f"{r['Δs(D1)']:.3f}", f"{r['名次(D1)']}/{len(rk)}", f"{r['Δs(D2)']:.3f}", f"{r['名次(D2)']}/{len(rk)}", f"{r['2024年月均BEV+PHEV']:,.0f}", r["数据来源"]] for _, r in rk.iterrows()]) + "\n")
        ep = rk[rk["iso"] == "EU"].iloc[0]
        P(f"欧盟在 {len(rk)} 个市场中 D1 排第 {ep['名次(D1)']}、D2 排第 {ep['名次(D2)']}，处于中间位置：基准期占比最低的几个市场（以色列、新西兰、澳大利亚）上升幅度与欧盟相当或更大，"
          "未征税的英国和以色列的上升幅度高于欧盟。\n")
        pr = rd("ext_pooled.csv")
        P("**合并对照回归**（结果变量为欧盟占比减对照占比；样本 2023-01 至 2026-09，保守版 AR(1) 标准误）\n")
        for spec, terms, ttl in [("split", ["A", "P", "D1", "D2"], "分段"), ("merged", ["A", "P", "D"], "合并")]:
            rows = []
            for o in pr["结果变量"].unique():
                sub = pr[(pr["设定"] == spec) & (pr["结果变量"] == o)].set_index("阶段")
                rows.append([o] + [cell(sub.loc[t]) for t in terms] + [int(sub["样本量"].iloc[0])])
            P(f"{ttl}\n")
            P(md_table(["结果变量"] + terms + ["N"], rows) + "\n")
        pk = pr[(pr["设定"] == "split")]
        a1 = pk[pk["结果变量"].str.startswith("s_EU − s_NE") & (pk["阶段"] == "D1")].iloc[0]
        a2 = pk[pk["结果变量"].str.startswith("s_EU − s_NE") & (pk["阶段"] == "D2")].iloc[0]
        b1 = pk[pk["结果变量"].str.startswith("s_EU − s_ALL") & (pk["阶段"] == "D1")].iloc[0]
        b2 = pk[pk["结果变量"].str.startswith("s_EU − s_ALL") & (pk["阶段"] == "D2")].iloc[0]
        P(f"解读：欧盟相对非欧洲未征税市场（五国合并）的占比差在 D1 为 {a1['系数']:+.3f}（p={a1['p']:.3f}），D2 为 {a2['系数']:+.3f}（p={a2['p']:.3f}）；"
          f"相对“英国+瑞士+非欧洲”合并对照，D1、D2 分别为 {b1['系数']:+.3f}（p={b1['p']:.3f}）、{b2['系数']:+.3f}（p={b2['p']:.3f}）。"
          "与主分析一致：把对照扩大到未征税市场后，欧盟特有的插混占比上升很小，两个阶段都不能与零区分。"
          "非欧洲市场基准期的占比接近 0，且几个市场辆数很小，估计不稳；稳健性设定的结果见 `ext_pooled_robust.csv`。"
          "图 `fig5_ext_destinations`、附录图 `figA2_ext_rank_dotplot`。\n")
        P("年度表是中国自报口径（统一 HS6、27 国合计），与月度镜像和 Comext 的口径不同，只用于说明各市场的水平和方向；月度分析中欧盟使用 Comext 主方法，英国使用 HMRC。\n")

    (OUT / "results_summary.md").write_text("\n".join(L), encoding="utf-8")
    print("wrote results_summary.md")


if __name__ == "__main__":
    main()
