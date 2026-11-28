* 独立复现：欧盟纯电关税——插混占比主表
* 说明：Stata 只用来独立复现点估计（OLS 系数、样本量、R2）。报告中的标准误为保守版 AR(1) 标准误，由 Python（code/analysis_utils.py）计算；
* 本文件中 regress 的括号内标准误为普通标准误，不是报告采用的标准误。
* 运行方式：在 code/stata 目录下执行；本文件先回到项目根目录
clear all
set more off
cd "../.."
capture mkdir "output/stata"

local t0 = ym(2023,1)
local t1 = ym(2026,9)

*---------------------------------------------------------------
* 一、欧盟侧
*---------------------------------------------------------------
import delimited using "data/clean/comext_long.csv", clear varnames(1)
keep if inlist(product,87038010,87036010)
tab new_used
keep if new_used=="new"
gen str1 pt = cond(product==87038010,"B","P")
gen t = monthly(time,"YM")
format t %tm
keep if t>=`t0' & t<=`t1'
tempfile eu_all
save `eu_all'

* 成员国：单车金额 >= 3000 欧元，且数量为正
keep if reporter!="EU27_2020" & inlist(partner,"CN","JP","KR","GB","TR","US")
count
drop if missing(quantity) | quantity<=0
count if value_eur/quantity < 3000
keep if value_eur/quantity >= 3000
tempfile eu_mem
save `eu_mem'

use `eu_all', clear
keep if reporter=="EU27_2020" & partner=="MX"
append using `eu_mem'

gen src = partner
keep src pt t quantity
* 宽表：每个 来源_pt 一列
foreach p in CN JP KR GB TR US MX {
    foreach k in B P {
        gen eu_`p'_`k' = quantity if src=="`p'" & pt=="`k'"
    }
}
collapse (sum) eu_*, by(t)
tempfile eu_wide
save `eu_wide'

*---------------------------------------------------------------
* 二、英国侧
*---------------------------------------------------------------
import delimited using "data/clean/uk_imports.csv", clear varnames(1)
keep if inlist(cn8,87038010,87036010)
gen str1 pt = cond(cn8==87038010,"B","P")
gen t = monthly(time,"YM")
format t %tm
keep if t>=`t0' & t<=`t1'
gen keep_ = (partner=="CN")
replace keep_ = 1 if inlist(partner,"JP","KR","TR","US","MX") & quantity>0 & !missing(quantity) & value_gbp/quantity>=2500
keep if keep_==1
duplicates report partner pt t
foreach p in CN JP KR TR US MX {
    foreach k in B P {
        gen uk_`p'_`k' = quantity if partner=="`p'" & pt=="`k'"
    }
}
collapse (sum) uk_*, by(t)
tempfile uk_wide
save `uk_wide'

*---------------------------------------------------------------
* 三、合并为完整 45 个月，缺失月份补 0
*---------------------------------------------------------------
clear
set obs 45
gen t = `t0' + _n - 1
format t %tm
merge 1:1 t using `eu_wide', nogen
merge 1:1 t using `uk_wide', nogen
foreach v of varlist eu_* uk_* {
    replace `v' = 0 if missing(`v')
}

* 加总
foreach k in B P {
    gen eu_O5_`k' = eu_JP_`k'+eu_KR_`k'+eu_TR_`k'+eu_US_`k'+eu_MX_`k'
    gen eu_O6_`k' = eu_O5_`k' + eu_GB_`k'
    gen uk_O5_`k' = uk_JP_`k'+uk_KR_`k'+uk_TR_`k'+uk_US_`k'+uk_MX_`k'
}
* 占比
foreach u in eu_CN uk_CN eu_O6 eu_O5 uk_O5 {
    gen s_`u' = `u'_P/(`u'_B+`u'_P)
}
gen y1 = s_eu_CN
gen y2 = s_eu_CN - s_eu_O6
gen y3 = s_eu_CN - s_uk_CN
gen y4 = (s_eu_CN - s_uk_CN) - (s_eu_O5 - s_uk_O5)
label var y1 "s(CN,EU)"
label var y2 "s(CN,EU)-s(O6,EU)"
label var y3 "s(CN,EU)-s(CN,UK)"
label var y4 "DDD"

* 阶段虚拟变量
gen A  = t>=ym(2023,10) & t<=ym(2024,6)
gen P  = t>=ym(2024,7)  & t<=ym(2024,10)
gen D1 = t>=ym(2024,11) & t<=ym(2025,6)
gen D2 = t>=ym(2025,7)  & t<=ym(2026,9)
gen D  = t>=ym(2024,11) & t<=ym(2026,9)

tsset t
list t eu_CN_B eu_CN_P uk_CN_B uk_CN_P eu_O6_B eu_O6_P eu_O5_B eu_O5_P uk_O5_B uk_O5_P, sep(0) noobs
list t s_eu_CN s_uk_CN s_eu_O6 s_eu_O5 s_uk_O5, sep(0) noobs
misstable summarize s_* y1-y4
save "output/stata/series_stata.dta", replace

*---------------------------------------------------------------
* 四、主表
*---------------------------------------------------------------
eststo clear
forvalues i=1/4 {
    regress y`i' A P D1 D2
    eststo m`i'
}
forvalues i=1/4 {
    regress y`i' A P D
    eststo d`i'
}
esttab m1 m2 m3 m4 d1 d2 d3 d4 using "output/stata/main_share_stata.csv", replace ///
    b(%9.4f) se(%9.4f) star(* 0.10 ** 0.05 *** 0.01) r2 obslast nonotes nogaps ///
    mtitles("s(CN,EU)" "CN,EU-O6,EU" "CN,EU-CN,UK" "DDD" "s(CN,EU)" "CN,EU-O6,EU" "CN,EU-CN,UK" "DDD") ///
    mgroups("D1/D2 split" "D merged", pattern(1 0 0 0 1 0 0 0))
esttab m1 m2 m3 m4 d1 d2 d3 d4 using "output/stata/main_share_stata.rtf", replace ///
    b(%9.4f) se(%9.4f) star(* 0.10 ** 0.05 *** 0.01) r2 obslast nonotes nogaps ///
    mtitles("s(CN,EU)" "CN,EU-O6,EU" "CN,EU-CN,UK" "DDD" "s(CN,EU)" "CN,EU-O6,EU" "CN,EU-CN,UK" "DDD")
* 日志中显示完整结果
esttab m1 m2 m3 m4, b(%9.5f) se(%9.5f) r2 obslast nogaps
esttab d1 d2 d3 d4, b(%9.5f) se(%9.5f) r2 obslast nogaps

*---------------------------------------------------------------
* 五、面板验证第 3 列
*---------------------------------------------------------------
preserve
keep t s_eu_CN s_uk_CN A P D1 D2
rename s_eu_CN s1
rename s_uk_CN s0
gen id = _n
reshape long s, i(id) j(EU)
gen unit = EU        // 1=(CN,EU) 0=(CN,UK)
rename t month
reghdfe s c.EU#(c.A c.P c.D1 c.D2), absorb(unit month)
reghdfe s c.EU#(c.A c.P c.D1 c.D2), absorb(unit month) vce(cluster month)
restore

*---------------------------------------------------------------
* 六、分解表：阶段均值 - 基准期均值
*---------------------------------------------------------------
gen base = t<=ym(2023,9)
local units s_eu_CN s_uk_CN s_eu_O5 s_uk_O5
matrix R = J(6,7,.)
matrix colnames R = CN_EU CN_UK O5_EU O5_UK DiD_CN DiD_O5 DDD
matrix rownames R = Base_mean A P D1 D2 D
local c = 0
foreach u of local units {
    local ++c
    quietly summ `u' if base
    local b = r(mean)
    matrix R[1,`c'] = `b'
    local r = 1
    foreach ph in A P D1 D2 D {
        local ++r
        quietly summ `u' if `ph'==1
        matrix R[`r',`c'] = r(mean) - `b'
    }
}
* 派生列：对基准均值的 DiD 与 DDD
forvalues r=1/6 {
    matrix R[`r',5] = R[`r',1]-R[`r',2]
    matrix R[`r',6] = R[`r',3]-R[`r',4]
    matrix R[`r',7] = R[`r',5]-R[`r',6]
}
matrix list R, format(%9.5f)
esttab matrix(R, fmt(5)) using "output/stata/decomposition_stata.csv", replace nonotes
