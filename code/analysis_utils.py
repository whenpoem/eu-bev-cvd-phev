# -*- coding: utf-8 -*-
"""03 号及以后脚本共用的函数：路径、阶段变量、序列构造、回归、表格与作图样式。"""
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import stats
from scipy.linalg import qr

ROOT = Path(__file__).resolve().parents[1]
CLEAN = ROOT / "data" / "clean"
OUT = ROOT / "output"
TABLES = OUT / "tables"
FIGS = OUT / "figures"
for _p in (TABLES, FIGS):
    _p.mkdir(parents=True, exist_ok=True)

MONTHS = [str(p) for p in pd.period_range("2021-01", "2026-09", freq="M")]
CONTROLS = ["JP", "KR", "GB", "TR", "US", "MX"]
OTHER5 = ["JP", "KR", "TR", "US", "MX"]  # M4 的其他来源国（GB 是目的地，不在其中）
MAIN_START = "2023-01"  # 主基准期 2023-01 至 2023-09
PT3 = ["BEV", "PHEV", "HEV"]

# ----------------------------------------------------------------------------------------------
# 阶段
# ----------------------------------------------------------------------------------------------


def phase_of(t):
    if t < "2023-10":
        return "pre"
    if t <= "2024-06":
        return "A"
    if t <= "2024-10":
        return "P"
    if t <= "2025-06":
        return "D1"
    return "D2"


def phase_X(times, spec="split"):
    """阶段虚拟变量（含常数）。spec: split=A,P,D1,D2；merged=A,P,D；single=只有 Post（用于安慰剂时点）。"""
    ph = pd.Series([phase_of(t) for t in times], index=list(times))
    X = pd.DataFrame(index=list(times))
    X["const"] = 1.0
    if spec == "split":
        for k in ["A", "P", "D1", "D2"]:
            X[k] = (ph == k).astype(float)
    elif spec == "merged":
        X["A"] = (ph == "A").astype(float)
        X["P"] = (ph == "P").astype(float)
        X["D"] = ph.isin(["D1", "D2"]).astype(float)
    else:
        raise ValueError(spec)
    return X


def phase_terms(spec):
    return {"split": ["A", "P", "D1", "D2"], "merged": ["A", "P", "D"]}[spec]


PHASE_CN = {"A": "预期期", "P": "临时税期", "D1": "终裁后第一段", "D2": "终裁后第二段", "D": "终裁后",
            "Post": "安慰剂时点后", "const": "常数项"}

# ----------------------------------------------------------------------------------------------
# 数据读取与序列构造
# ----------------------------------------------------------------------------------------------


def load_panels():
    po = pd.read_csv(CLEAN / "panel_origin.csv", keep_default_na=False, na_values=[""])
    pdst = pd.read_csv(CLEAN / "panel_dest.csv", keep_default_na=False, na_values=[""])
    return po, pdst


def _wide(df, key, col, pts):
    w = df.pivot_table(index="time", columns="powertrain", values=col, aggfunc="sum").reindex(MONTHS).fillna(0.0)
    for p in pts:
        if p not in w.columns:
            w[p] = 0.0
    return w[pts]


def bundle(po, pdst, method="main", measure="q", controls=CONTROLS):
    """返回各市场的 (月份 × 动力类型) 数量或金额。method: main/raw/t5000/exbenl；measure: q 或 v。"""
    col = f"{measure}_{method}"
    pts4 = ["BEV", "PHEV", "HEV", "ICE"]
    b = {"EU": _wide(pdst[pdst["dest"] == "EU"], "EU", col, PT3),
         "UK": _wide(pdst[pdst["dest"] == "UK"], "UK", col, PT3),
         "CN": _wide(po[po["origin"] == "CN"], "CN", col, pts4)}
    b["O"] = {o: _wide(po[po["origin"] == o], o, col, pts4) for o in ["CN"] + list(CONTROLS)}
    ct = sum(b["O"][o] for o in controls)
    b["CT"] = ct
    b["OT"] = sum(b["O"][o] for o in OTHER5)
    uko = pdst[pdst["dest"] == "UK_OTH"]
    b["UKO"] = _wide(uko, "UK_OTH", col, PT3) if len(uko) else pd.DataFrame(0.0, index=MONTHS, columns=PT3)
    return b


def _ln(x):
    return np.log1p(x)


def _shares(w):
    den = w["BEV"] + w["PHEV"]
    s = (w["PHEV"] / den).where(den > 0)
    den2 = w["BEV"] + w["PHEV"] + w["HEV"]
    s2 = ((w["PHEV"] + w["HEV"]) / den2).where(den2 > 0)
    return s, s2


def derive(b):
    """由 bundle 得到全部差分序列（M1、M2、M3(a)）。"""
    d = pd.DataFrame(index=MONTHS)
    cn = b["CN"]
    eu = b["EU"]
    # M1：用 CN 的欧盟侧序列（等于 dest=EU）
    for p in ["PHEV", "HEV", "ICE"]:
        d[f"m1_gap_{p}"] = _ln(cn[p]) - _ln(cn["BEV"])
    s, s2 = _shares(cn)
    d["m1_s"], d["m1_s2"] = s, s2
    # M2：EU - UK
    uk = b["UK"]
    for p in PT3:
        d[f"m2_d_{p}"] = _ln(eu[p]) - _ln(uk[p])
    d["m2_ddd_PHEV"] = d["m2_d_PHEV"] - d["m2_d_BEV"]
    d["m2_ddd_HEV"] = d["m2_d_HEV"] - d["m2_d_BEV"]
    seu, s2eu = _shares(eu)
    suk, s2uk = _shares(uk)
    d["m2_ds"], d["m2_ds2"] = seu - suk, s2eu - s2uk
    # M3(a)：CN - 合并对照
    ct = b["CT"]
    for p in PT3:
        d[f"m3_d_{p}"] = _ln(cn[p]) - _ln(ct[p])
    d["m3_ddd_PHEV"] = d["m3_d_PHEV"] - d["m3_d_BEV"]
    d["m3_ddd_HEV"] = d["m3_d_HEV"] - d["m3_d_BEV"]
    sct, s2ct = _shares(ct)
    d["m3_ds"], d["m3_ds2"] = s - sct, s2 - s2ct
    # M4：来源国 x 目的地 x 时间
    s_ceu, s_cuk = _shares(cn)[0], _shares(uk)[0]
    s_oeu, s_ouk = _shares(b["OT"])[0], _shares(b["UKO"])[0]
    d["m4_s_CN_EU"], d["m4_s_CN_UK"], d["m4_s_OT_EU"], d["m4_s_OT_UK"] = s_ceu, s_cuk, s_oeu, s_ouk
    d["m4_ddd"] = (s_ceu - s_cuk) - (s_oeu - s_ouk)
    d.index.name = "time"
    return d


# ----------------------------------------------------------------------------------------------
# 回归
# ----------------------------------------------------------------------------------------------


class TSResult:
    """时间序列回归结果：系数为 OLS，协方差矩阵可以是保守版 AR(1)、普通 OLS 或 Newey-West。
    接口与 statsmodels 结果对象的常用部分一致：params、bse、pvalues、tvalues、conf_int()、df_resid、nobs、rsquared、cov_params()。
    检验与置信区间一律使用 t(df_resid)。"""

    def __init__(self, params, cov, df_resid, nobs, rsquared, names, scale, resid, se_type, rho_hat, rho_tilde):
        self.params = np.asarray(params, dtype=float)
        self._cov = np.asarray(cov, dtype=float)
        self.df_resid = int(df_resid)
        self.nobs = float(nobs)
        self.rsquared = float(rsquared)
        self._names = list(names)
        self.scale = float(scale)
        self.resid = np.asarray(resid, dtype=float)
        self.se_type = se_type
        self.rho_hat = float(rho_hat)
        self.rho_tilde = float(rho_tilde)

    def cov_params(self):
        return self._cov

    @property
    def bse(self):
        return np.sqrt(np.diag(self._cov))

    @property
    def tvalues(self):
        return self.params / self.bse

    @property
    def pvalues(self):
        return 2 * stats.t.sf(np.abs(self.tvalues), self.df_resid)

    def conf_int(self, alpha=0.05):
        c = stats.t.ppf(1 - alpha / 2, self.df_resid)
        return np.column_stack([self.params - c * self.bse, self.params + c * self.bse])

    def wald_F(self, test_names):
        """H0：test_names 中的系数同时为 0。Wald 统计量除以约束个数 q，按 F(q, df_resid) 计算 p 值。"""
        idx = [self._names.index(n) for n in test_names]
        b = self.params[idx]
        V = self._cov[np.ix_(idx, idx)]
        wald = float(b @ np.linalg.solve(V, b))
        q = len(idx)
        F = wald / q
        return {"wald": wald, "q": q, "F": F, "df2": self.df_resid, "p": float(stats.f.sf(F, q, self.df_resid))}


def ar1_cov(X, e, XtXi):
    """保守版 AR(1) 协方差：rho_hat = sum(e_t e_{t-1}) / sum(e_t^2)（与模拟验证所用的估计式相同），
    小样本修正 rho_tilde = rho_hat + (1+3 rho_hat)/T，取 max(rho_tilde, 0)，截断在 0.95。
    Omega_ts = s2 * rho_tilde^|t-s|，s2 = e'e/(T-k)，协方差 = (X'X)^-1 X' Omega X (X'X)^-1。
    rho_tilde = 0 时等于普通 OLS 协方差。返回 (V, rho_hat, rho_tilde)。"""
    T, k = X.shape
    rho_hat = float(e[1:] @ e[:-1] / (e @ e))
    rho_t = rho_hat + (1 + 3 * rho_hat) / T
    rho_t = float(np.clip(max(rho_t, 0.0), -0.95, 0.95))
    s2 = float(e @ e) / (T - k)
    idx = np.arange(T)
    Om = s2 * rho_t ** np.abs(idx[:, None] - idx[None, :])
    V = XtXi @ (X.T @ Om @ X) @ XtXi
    return V, rho_hat, rho_t


def fit_ts(y, X, names, se="ar1", maxlags=6):
    """y（数组）对 X（数组，含常数）做 OLS，协方差按 se 选择：ar1（默认）、ols、nw（Newey-West，滞后阶数 maxlags，含小样本修正）。"""
    y = np.asarray(y, dtype=float)
    X = np.asarray(X, dtype=float)
    T, k = X.shape
    XtXi = np.linalg.inv(X.T @ X)
    beta = XtXi @ X.T @ y
    e = y - X @ beta
    rho_hat = float(e[1:] @ e[:-1] / (e @ e))
    rho_t = float(np.clip(max(rho_hat + (1 + 3 * rho_hat) / T, 0.0), -0.95, 0.95))
    s2 = float(e @ e) / (T - k)
    if se == "ar1":
        V, rho_hat, rho_t = ar1_cov(X, e, XtXi)
    elif se == "ols":
        V = XtXi * s2
    elif se == "nw":
        V = sm.OLS(y, X).fit(cov_type="HAC", cov_kwds={"maxlags": maxlags, "use_correction": True}, use_t=True).cov_params()
    else:
        raise ValueError(se)
    tss = float(((y - y.mean()) ** 2).sum()) if "const" in names else float((y ** 2).sum())
    return TSResult(beta, V, T - k, T, 1 - float(e @ e) / tss, names, s2, e, se, rho_hat, rho_t)


def ts_reg(y, spec="split", maxlags=6, mask=None, X=None, start=MAIN_START, se="ar1"):
    """对阶段虚拟变量做 OLS，标准误默认为保守版 AR(1)（se="ar1"）；se="ols" 为普通标准误，se="nw" 为 Newey-West（阶数 maxlags）。
    y 是以月份为索引的 Series。返回 (结果对象, 样本索引)。"""
    y = pd.Series(y).copy()
    if mask is not None:
        y = y[mask]
    y = y[[m >= start for m in y.index]].dropna()
    if X is None:
        X = phase_X(list(y.index), spec)
    else:
        X = X.loc[y.index]
    X = X.loc[:, X.abs().sum() > 0]  # 样本中不出现的阶段（如截至 2026-05 时没有 D2 的某些情形）
    res = fit_ts(y.values, X.values, list(X.columns), se=se, maxlags=maxlags)
    return res, y.index


def tidy(res, model, spec, outcome, extra=None, df_t=None):
    names = res._names
    rows = []
    for i, nm in enumerate(names):
        se = float(res.bse[i])
        coef = float(res.params[i])
        t = coef / se if se > 0 else np.nan
        p = float(res.pvalues[i]) if df_t is None else float(2 * (1 - stats.t.cdf(abs(t), df_t)))
        r = {"模型": model, "设定": spec, "结果变量": outcome, "阶段": nm, "系数": coef, "标准误": se, "t": t, "p": p,
             "样本量": int(res.nobs), "R2": float(res.rsquared) if hasattr(res, "rsquared") else np.nan,
             "rho_hat": getattr(res, "rho_hat", np.nan), "rho_tilde": getattr(res, "rho_tilde", np.nan)}
        if extra:
            r.update(extra)
        rows.append(r)
    return rows


def _fe_dummies(df, cols):
    return pd.get_dummies(df[cols].astype(str), drop_first=True, dtype=float)


def panel_phase_reg(long, treated, spec, cluster=True, ycol="y", start=MAIN_START):
    """y_ut = 单位固定效应 + 月份固定效应 + treated × 阶段。long 需含 unit、time、y。
    返回 (结果行列表, 聚类数)。标准误按 unit 聚类，用 t(G-1) 计算 p。"""
    long = long[long["time"] >= start].dropna(subset=[ycol]).copy()
    times = sorted(long["time"].unique())
    ph = phase_X(times, spec).drop(columns="const")
    isT = (long["unit"] == treated).astype(float).values
    Xp = ph.loc[long["time"].values].values * isT[:, None]
    Xp = pd.DataFrame(Xp, columns=ph.columns, index=long.index)
    FE = pd.concat([_fe_dummies(long, ["unit"]), _fe_dummies(long, ["time"])], axis=1)
    X = pd.concat([Xp, FE], axis=1)
    X.insert(0, "const", 1.0)
    G = long["unit"].nunique()
    if cluster:
        res = sm.OLS(long[ycol].values, X.values).fit(cov_type="cluster", cov_kwds={"groups": pd.factorize(long["unit"])[0]})
    else:
        res = sm.OLS(long[ycol].values, X.values).fit(cov_type="HC1")
    names = list(X.columns)
    rows = []
    for k in ph.columns:
        i = names.index(k)
        coef, se = float(res.params[i]), float(res.bse[i])
        t = coef / se if se > 0 else np.nan
        p = float(2 * (1 - stats.t.cdf(abs(t), G - 1))) if cluster else float(res.pvalues[i])
        rows.append({"阶段": k, "系数": coef, "标准误": se, "t": t, "p": p, "样本量": int(res.nobs), "R2": float(res.rsquared),
                     "聚类数": G if cluster else np.nan})
    return rows


def _prune_rank(Z):
    """去掉线性相关的列（QR 主元），保证 GLM 可估计。"""
    q, r, piv = qr(Z, mode="economic", pivoting=True)
    d = np.abs(np.diag(r))
    rank = int((d > d[0] * 1e-9).sum())
    keep = sorted(piv[:rank])
    return keep


def long_gap_panel(units, bundle_O, outcome="ddd", measure_log=True):
    """各来源国的 ln(1+PHEV) - ln(1+BEV) 或占比，拼成长表。bundle_O: {unit: DataFrame(month × pt)}。"""
    frames = []
    for u in units:
        w = bundle_O[u]
        if outcome == "ddd":
            y = _ln(w["PHEV"]) - _ln(w["BEV"])
        elif outcome == "s":
            y = _shares(w)[0]
        elif outcome == "s2":
            y = _shares(w)[1]
        elif outcome == "ddd_HEV":
            y = _ln(w["HEV"]) - _ln(w["BEV"])
        frames.append(pd.DataFrame({"unit": u, "time": MONTHS, "y": y.values}))
    return pd.concat(frames, ignore_index=True)


def full_fe_ddd(unit_w, treated, spec, other_pt="PHEV", start=MAIN_START):
    """样本 unit × {BEV, other_pt} × 月份，y = ln(1+Q)，固定效应 unit×pt、pt×time、unit×time，
    解释变量 treated × other_pt × 阶段。返回各阶段系数字典。用于核对与差分序列回归等价。"""
    MS = [m for m in MONTHS if m >= start]
    rows = []
    for u, w in unit_w.items():
        for p in ["BEV", other_pt]:
            rows.append(pd.DataFrame({"unit": u, "pt": p, "time": MS, "y": _ln(w.loc[MS, p]).values}))
    L = pd.concat(rows, ignore_index=True)
    ph = phase_X(MS, spec).drop(columns="const")
    flag = ((L["unit"] == treated) & (L["pt"] == other_pt)).astype(float).values
    Xp = ph.loc[L["time"].values].values * flag[:, None]
    Xp = pd.DataFrame(Xp, columns=ph.columns)
    FE = pd.concat([pd.get_dummies(L["unit"] + "|" + L["pt"], dtype=float),
                    pd.get_dummies(L["pt"] + "|" + L["time"], dtype=float),
                    pd.get_dummies(L["unit"] + "|" + L["time"], dtype=float)], axis=1)
    Z = FE.values[:, _prune_rank(FE.values)]  # 去掉线性相关的固定效应列，使系数唯一
    X = np.column_stack([Xp.values, Z])
    beta = np.linalg.lstsq(X, L["y"].values, rcond=None)[0]
    return {k: float(beta[i]) for i, k in enumerate(ph.columns)}


def ppml_ddd(unit_w, treated, spec, other_pt="PHEV", cluster_by="unit", start=MAIN_START):
    """PPML 三重差分：因变量为辆数水平值，固定效应 unit×pt、pt×time、unit×time。
    先去掉全为 0 的 unit×time、pt×time 组。返回 {阶段: (β, 标准误)}，聚类数。"""
    MS = [m for m in MONTHS if m >= start]
    rows = []
    for u, w in unit_w.items():
        for p in ["BEV", other_pt]:
            rows.append(pd.DataFrame({"unit": u, "pt": p, "time": MS, "y": w.loc[MS, p].values.astype(float)}))
    L = pd.concat(rows, ignore_index=True)
    for keys in (["unit", "time"], ["pt", "time"], ["unit", "pt"]):
        s = L.groupby(keys)["y"].transform("sum")
        L = L[s > 0]
    L = L.reset_index(drop=True)
    ph = phase_X(MS, spec).drop(columns="const")
    flag = ((L["unit"] == treated) & (L["pt"] == other_pt)).astype(float).values
    Xp = pd.DataFrame(ph.loc[L["time"].values].values * flag[:, None], columns=ph.columns)
    FE = pd.concat([pd.get_dummies(L["unit"] + "|" + L["pt"], dtype=float),
                    pd.get_dummies(L["pt"] + "|" + L["time"], dtype=float),
                    pd.get_dummies(L["unit"] + "|" + L["time"], dtype=float)], axis=1)
    keep = _prune_rank(FE.values)
    Z = FE.values[:, keep]
    X = np.column_stack([Xp.values, Z])
    # 阶段变量在样本中恒为 0 的列（例如该阶段处理组全部为 0）去掉
    zero = [i for i in range(Xp.shape[1]) if np.allclose(Xp.values[:, i], 0)]
    cols_keep = [i for i in range(X.shape[1]) if i not in zero]
    X = X[:, cols_keep]
    names = [c for i, c in enumerate(ph.columns) if i not in zero]
    groups = pd.factorize(L["unit"] if cluster_by == "unit" else L["time"])[0]
    mod = sm.GLM(L["y"].values, X, family=sm.families.Poisson())
    res = mod.fit(cov_type="cluster", cov_kwds={"groups": groups}, maxiter=200)
    G = len(np.unique(groups))
    out = {nm: (float(res.params[i]), float(res.bse[i])) for i, nm in enumerate(names)}
    return out, G, bool(res.converged)


def wald_pre(res, names, pre_names):
    """对事件研究的政策前季度系数做联合检验：Wald 统计量除以约束个数，按 F(q, df_resid) 计算 p 值。
    返回字典 {wald, q, F, df2, p}；协方差矩阵取自 res（保守版 AR(1) 或普通标准误）。"""
    assert list(names) == list(res._names)
    return res.wald_F(pre_names)


# ----------------------------------------------------------------------------------------------
# 表格输出
# ----------------------------------------------------------------------------------------------


def stars(p):
    return "***" if p < 0.01 else "**" if p < 0.05 else "*" if p < 0.1 else ""


def fmt(x, nd=3):
    if x is None or (isinstance(x, float) and not np.isfinite(x)):
        return "--"
    return f"{x:.{nd}f}"


def tex_escape(s):
    parts = str(s).split("$")
    for i in range(0, len(parts), 2):  # 只转义数学环境之外的部分
        parts[i] = parts[i].replace("_", r"\_").replace("%", r"\%").replace("&", r"\&").replace("→", r"$\to$")
    return "$".join(parts)


def coef_table_tex(df, outcome_order, outcome_labels, terms, path, nd=3, show_n=True):
    """df：含 结果变量、阶段、系数、标准误、p、样本量、R2。每个结果变量占两行（系数、括号内标准误）。"""
    k = len(terms)
    colspec = "l" + "c" * k + ("cc" if show_n else "")
    head = ["结果变量"] + [PHASE_CN.get(t, t) for t in terms] + (["样本量", "$R^2$"] if show_n else [])
    lines = [r"\begin{tabular}{" + colspec + "}", r"\toprule", " & ".join(head) + r" \\", r"\midrule"]
    for o in outcome_order:
        sub = df[df["结果变量"] == o].set_index("阶段")
        if sub.empty:
            continue
        r1, r2 = [tex_escape(outcome_labels.get(o, o))], [""]
        for t in terms:
            if t in sub.index:
                r = sub.loc[t]
                r1.append(fmt(r["系数"], nd) + stars(r["p"]))
                r2.append("(" + fmt(r["标准误"], nd) + ")")
            else:
                r1.append("--")
                r2.append("")
        if show_n:
            any_r = sub.iloc[0]
            r1 += [str(int(any_r["样本量"])), fmt(any_r["R2"], 3)]
            r2 += ["", ""]
        lines.append(" & ".join(r1) + r" \\")
        lines.append(" & ".join(r2) + r" \\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    Path(path).write_text("\n".join(lines) + "\n", encoding="utf-8")


# ----------------------------------------------------------------------------------------------
# 作图
# ----------------------------------------------------------------------------------------------
INK = "#2b2b2b"
INK2 = "#5c5c5c"
MUTED = "#8a8a8a"
GRID = "#e6e4de"
AXIS = "#9a9890"
NAVY = "#1d4f91"
TERRA = "#c0532f"
TEAL = "#1f8a70"
GRAY = "#a3a3a3"
GRAY_TXT = "#7a7a7a"
NAVY_TINT = "#9fb3d4"  # 置信区间等浅色
BAND_A = "#f4f2ed"
BAND_P = "#e8e4da"
COL = {"BEV": NAVY, "PHEV": TERRA, "HEV": TEAL, "CN_EU": NAVY, "CN_UK": TERRA, "NONEU": TEAL, "CTRL_EU": GRAY}
FIG_W = 6.2
X_START, X_END = pd.Timestamp("2021-01-01"), pd.Timestamp("2026-10-01")


def setup_mpl():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcdefaults()
    plt.rcParams.update({
        "font.family": ["Segoe UI", "Microsoft YaHei"], "axes.unicode_minus": True, "font.size": 8.5,
        "axes.labelsize": 8.5, "xtick.labelsize": 8, "ytick.labelsize": 8, "legend.fontsize": 8,
        "text.color": INK, "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2,
        "axes.edgecolor": AXIS, "axes.linewidth": 0.7,
        "axes.spines.top": False, "axes.spines.right": False, "axes.spines.left": False,
        "axes.grid": True, "axes.grid.axis": "y", "grid.color": GRID, "grid.linewidth": 0.6,
        "axes.axisbelow": True, "xtick.major.size": 3, "xtick.major.width": 0.7,
        "ytick.major.size": 0, "ytick.major.pad": 4, "lines.linewidth": 1.4, "lines.solid_capstyle": "round",
        "pdf.fonttype": 42, "savefig.dpi": 300, "figure.facecolor": "white", "axes.facecolor": "white",
    })
    return plt


def new_fig(figsize, **kw):
    """固定尺寸、受约束排版的画布。"""
    plt = setup_mpl()
    return plt.subplots(figsize=figsize, layout="constrained", **kw)


def save_fig(fig, name):
    """不裁边，PDF 页面尺寸等于 figsize。"""
    fig.savefig(FIGS / f"{name}.pdf")
    fig.savefig(FIGS / f"{name}.png", dpi=300)


def month_x(months):
    """月度点画在当月 15 日。"""
    return pd.to_datetime(pd.Series(list(months)) + "-15")


def date_axis(ax):
    """日期横轴：2021-01-01 至 2026-10-01，主刻度为每年 1 月 1 日。"""
    import matplotlib.dates as mdates
    ax.set_xlim(X_START, X_END)
    ax.xaxis.set_major_locator(mdates.YearLocator())
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))


def unit_label(ax, text):
    """坐标区左上角的水平 y 轴说明。"""
    ax.text(0, 1.03, text, transform=ax.transAxes, ha="left", va="bottom", fontsize=8, color=INK2)


def add_phases(ax, kind="date", labels=True):
    """政策阶段：预期期、临时税期色带，终裁竖线。kind: date（日期轴）或 quarter（季度序号轴，2021Q1=0）。"""
    import matplotlib.transforms as mtr
    if kind == "date":
        a0, a1, p1 = pd.Timestamp("2023-10-01"), pd.Timestamp("2024-07-01"), pd.Timestamp("2024-11-01")
        xf = p1 + pd.Timedelta(days=76)  # 约 2.5 个月
    else:
        a0, a1, p1 = 10.5, 13.5, 14.5 + 1 / 3
        xf = p1 + 0.8
    ax.axvspan(a0, a1, color=BAND_A, lw=0, zorder=0)
    ax.axvspan(a1, p1, color=BAND_P, lw=0, zorder=0)
    ax.axvline(p1, color=AXIS, lw=0.7, zorder=0.6)
    if labels:
        tr = mtr.blended_transform_factory(ax.transData, ax.transAxes)
        kw = dict(transform=tr, va="bottom", fontsize=7.2, color=MUTED)
        ax.text(a0 + (a1 - a0) / 2, 1.03, "预期期", ha="center", **kw)
        ax.text(a1 + (p1 - a1) / 2, 1.03, "临时税期", ha="center", **kw)
        ax.text(xf, 1.03, "终裁后", ha="left", **kw)


def label_ends(ax, items, fontsize=8, gap_pt=10.5, dx_pt=4):
    """在坐标区右缘外写序列名（加粗，颜色同线），按最小间距上下错开。items: [(y_end, label, color)]。
    需先设好 ylim。灰线的标签用较深的灰色。"""
    ax.figure.canvas.draw()  # 先排版一次，取得坐标区高度
    h = ax.get_window_extent().height / ax.figure.dpi * 72.0
    y0, y1 = ax.get_ylim()
    its = sorted(items, key=lambda z: z[0])
    pos = [(v - y0) / (y1 - y0) * h for v, _, _ in its]
    for _ in range(500):  # 反复把过近的相邻标签推开
        moved = False
        for i in range(1, len(pos)):
            d = pos[i] - pos[i - 1]
            if d < gap_pt - 1e-6:
                s = (gap_pt - d) / 2
                pos[i - 1] -= s
                pos[i] += s
                moved = True
        if not moved:
            break
    for (v, lab, c), p in zip(its, pos):
        ax.annotate(lab, xy=(1, p / h), xycoords="axes fraction", xytext=(dx_pt, 0), textcoords="offset points",
                    color=GRAY_TXT if c == GRAY else c, fontsize=fontsize, fontweight="bold", va="center", ha="left",
                    annotation_clip=False)
