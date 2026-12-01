# 欧盟纯电反补贴税与中国对欧插混出口：数据、代码与报告

计量经济学期末大作业，第 6 组。研究问题是 2024 年欧盟对中国产纯电动乘用车征收反补贴税之后，中国对欧出口从纯电转向插电式混合动力车（插混）的现象，在多大程度上由关税引起。报告正文为 `report/` 下的 LaTeX 源文件，编译方法见下文。

## 文件结构

| 文件夹 | 内容 |
|---|---|
| `data/raw/` | 接口返回的原始文件，未做任何修改。`comext/` 为欧盟统计局 Comext（数据集 DS-045409），`hmrc/` 为英国海关贸易统计，`comtrade/` 为联合国商品贸易统计数据库 |
| `data/clean/` | 清洗后的长表和分析面板 |
| `code/` | 取数、清洗、回归和作图的脚本，按编号顺序运行；`code/stata/` 为 Stata 独立复现主表的程序 |
| `output/tables/`、`output/figures/` | 回归表（CSV 与 LaTeX 片段）和图（PDF 与 PNG）；`output/results_summary.md` 汇总主要估计，非欧洲对照的稳健性检验见 `output/tables/ext_pooled_robust.csv` |
| `output/stata/` | Stata 复现得到的主表和分解表 |
| `report/` | 报告的 LaTeX 源文件；署名单独放在 `report/authors.tex`，该文件不在仓库中，缺少时标题页不显示署名 |
| `notes/` | 政策时间线与文献的核实记录、分析方案 |

## 运行顺序

需要 Python 3.9 及以上版本，以及 pandas、numpy、scipy、requests、statsmodels、matplotlib，脚本均在 `code/` 目录下运行。仓库已经包含 `data/raw/` 和 `data/clean/`，复现时可以跳过第一步的下载，直接从第二步或第三步开始。作图使用 Windows 自带的 Segoe UI 与微软雅黑字体，在其他系统上 matplotlib 会改用默认字体，图的内容不变。

第一步是下载原始数据，需要联网。三个下载脚本把每次请求的原始返回保存到 `data/raw/`，已存在的文件会跳过，加 `--force` 参数则重新下载。联合国数据库的免密钥接口每次只能取一个月份，并有调用量限制，触发限制时脚本会按提示等待后继续，因此 `01b` 完整运行需要一到两个小时，运行时不要同时开两个进程。

```
python 01_download_comext.py
python 01b_download_comtrade.py
python 01c_download_hmrc.py
```

第二步是清洗，从 `data/raw/` 生成 `data/clean/` 下的长表。

```
python 02_clean_comext.py
python 02b_clean_china_exports.py
python 02c_clean_hmrc.py
```

第三步是分析，`run_all.py` 依次运行 03 至 10 号脚本，从清洗后的数据生成 `output/` 下的全部表格和图。

```
python run_all.py
```

各脚本的内容：`03` 构造分析面板（含剔除单车金额低于 3000 欧元的记录）；`04` 描述统计和图 1 至图 3；`05` 主回归；`06` 事件研究；`07` 稳健性检验；`08` 规模测算与分解；`10` 非欧洲未征税市场的扩展分析；`11` 德国市场分企业的插混占比（报告附录 D，数据为 evstats.org 的欧洲新车注册数据，CC BY 4.0，脚本首次运行时下载到 `data/raw/evstats/`）；`09` 生成结果汇总。时间序列回归的标准误统一由 `analysis_utils.py` 中的 `ts_reg` 计算，默认采用 AR(1) 标准误（残差一阶自相关系数经小样本修正、负值取零），参数 `se="ols"` 或 `se="nw"` 可改为普通标准误或 Newey-West 标准误，原因见报告第 4.3 节。

Stata 复现在 `code/stata/` 目录下运行 `replicate_main.do`（Stata 18，需要 `reghdfe` 和 `esttab`），它不调用任何 Python 结果，从 `data/clean/` 的长表独立构造变量，重算报告表 3 和表 4 的点估计，标准误以 Python 结果为准。两套代码的点估计完全一致。运行日志含本机 Stata 的许可信息，没有放进仓库，运行 do 文件后会在 `output/stata/` 下重新生成。

报告在 `report/` 目录下用 xelatex 编译两遍（第二遍更新目录和交叉引用），图从 `output/figures/` 读取。`preamble.tex` 直接调用 `C:/Windows/Fonts/` 下的宋体、黑体、楷体和 Consolas，因此需要在 Windows 上用 TeX Live 编译：

```
xelatex main.tex
```

## 数据说明

原始数据于 2026 年 11 月 27—28 日下载，覆盖 2021 年 1 月至 2026 年 9 月。三个数据源都会修订历史数据，重新下载得到的数字可能与本项目略有出入。欧盟数据中，编码 8703 80 10（纯电）之下混有四轮轻型车、电动代步车等非乘用车，单车金额很低；丹麦 2026 年 8 月申报的 50513 辆中国纯电（单车金额 57 欧元）属于申报错误。这两类记录按单车金额门槛剔除，具体方法见报告第 3.2 节。
