# 文献核实与检索

核实日期：2026-11-28。

检索方式与范围：我使用的是通用网页检索，没有直接登录 Google Scholar、SSRN、NBER、知网、万方和百度学术的检索页面，因此"没有找到"只表示通用检索没有返回，不表示这些数据库里不存在。第二部分 B 的书目信息，核对依据是 Crossref 登记的出版社元数据（卷、期、页码、年份均读自 Crossref 记录）；陈强教材的出版年份只来自一条检索摘要。每条都标注了核实状态。

## 一、是否已有同类研究

### 结论

我没有找到任何用双重差分、三重差分或事件研究估计"纯电转向插混/混动"动力类型替代的学术研究。找到的证据有三类。第一类是只估计纯电进口量的双重差分，即一篇 2026 年的本科毕业论文，它没有把插混作为结果变量。第二类是智库和产业分析给出的描述性事实，显示中国对欧插混出口在纯电反补贴税之后快速增长，但没有设置对照组，也没有做识别。第三类是 Kiel 研究所和 Rhodium 集团在 2024 年做的事前模拟。因此"纯电反补贴税引起插混替代"这一估计，目前在公开材料里看不到现成的同类因果研究，这是本作业可以主张的贡献点，也要求在文献综述里说明"我们检索到的最接近的工作"。

### 最接近的研究（详述）

**Ke (2026)，乌默奥大学经济学学士论文。** 已打开全文（38 页 PDF）核实。引用：Ke, Y. (2026). *EU countervailing duties and Chinese BEV trade flows: Descriptive evidence from a difference-in-differences analysis* [Bachelor's thesis, Umeå University]. 指导教师 Tomas Sjögren。链接：https://umu.diva-portal.org/smash/get/diva2:2109224/FULLTEXT01.pdf 。

数据与设计：欧盟统计局（Eurostat）月度进口数据，2022-01 至 2026-01；产品为 CN8 8703 80 10；处理组为中国，对照组为日本、韩国和美国；双重差分，含出口国和月份固定效应及汇率控制；处理时点以 2024-11 为主，另检验了其他时点；标准误为 HC1 稳健标准误，没有对序列相关做处理。

结论：进口数量的交互项为负，但不显著（约每月 -3,391 辆，约占中国税前月均 36,080 辆的 9.4%，p 值约 0.25）；进口金额（约 -3.36 亿欧元/月）和单位价值（约 -9,383 欧元/辆）在 HC1 下显著下降。作者自己指出了几点局限：税前趋势不完全平行、对照组只有三国、处理分阶段、没有处理序列相关。关键一点是：这篇论文只看纯电，没有把插混作为结果变量，只在局限部分提到中国厂商可能在纯电与插混之间转换，这会改变 8703 80 10 下的统计内容。因此它与本作业设计的关系是"可参照的纯电基线"，不是同类研究。这篇文献来自本科毕业论文，质量和同行评审程度有限，引用时需要说明。

**Kiel 研究所（2024）的模拟。** 已打开 2024-05-31 新闻稿和 Kiel Policy Brief 的检索摘要。

- 新闻稿（https://www.kielinstitut.de/publications/news/eu-tariffs-against-china-redirect-trade-of-evs-worth-almost-usd-4-billion ，已打开核实）："EU tariffs against China redirect trade of EVs worth almost USD 4 billion"。假设欧盟对中国电动车征 20% 关税，KITE 模型预测自中国进口下降 25%；2023 年进口近 50 万辆，下降相当于约 12.5 万辆、近 40 亿美元；欧盟本土销售增加约 33 亿美元；不含中国反制和短期扰动。"约 25%"在这里得到确认，前提是 20% 的假设税率。
- Kiel Policy Brief No. 177：Felbermayr, G., Friesenbichler, K., Hinz, J., & Mahlkow, H. (2024). *Time to be open, sustainable, and assertive: Tariffs on Chinese BEVs and retaliatory measures* (Kiel Policy Brief No. 177). Kiel Institute for the World Economy. 评估拟征的平均约 21% 临时税。已核实的二手摘要之间有出入：一份检索结果说"自中国进口小汽车下降超过 20%、自第三国下降约 1%"，另一份说该文后来以 ASCII Studies 工作论文形式发表，摘要称自中国的纯电进口下降 42%（https://ideas.repec.org/p/bdt/asciis/004.html ，仅检索摘要）。两种说法针对的口径不同（小汽车合计与纯电），我没能打开 PDF 原文核对，引用数字前必须回到原文。

**Rhodium Group（2024）。** 已打开全文（12 页）核实。引用：Sebastian, G., Barkin, N., & Kratz, A. (2024, April 29). *Ain't no duty high enough*. Rhodium Group. https://rhg.com/wp-content/uploads/2024/04/Aint-No-Duty-High-Enough.pdf 。

核实到的具体数字：预计委员会征收 15%–30% 的反补贴税；即使在 30% 的上端，比亚迪海豹 U 在欧盟的利润（约 14,300 欧元/辆，中国国内约 1,300 欧元/辆）仍比国内高约 15%（约 4,700 欧元）；要使欧洲市场对中国出口商失去吸引力，需要 40%–50% 的税率，垂直整合程度高的比亚迪还要更高；因此可能转向环境和安全方面的非传统工具。2023 年中国对欧盟的电动车进口额从 2020 年的 16 亿美元增至 115 亿美元，占欧盟电动车进口的 37%。全文没有出现"插混"或"混动"字样，所以它不是关于动力类型替代的研究。

另有检索摘要称 Rhodium 的后续材料写到：纯电关税使出口短暂放缓，随后恢复到税前水平，同时未被加税的插混和内燃机车出口快速增长（仅检索摘要，未打开原文）。

### 其他相关材料（均只做了摘要级核对）

| 来源 | 内容 | 方法性质 | 核实状态 |
|---|---|---|---|
| Soapbox Trade（Substack 笔记，2025） | 用 Eurostat 月度数据，2025 年 1–7 月纯电进口额减少 13.4 亿欧元，混动（含插混和非插混）增加 13.6 亿欧元；作者自己说明这是欧元值互换，不是辆数的一对一替换 | 描述性，无对照组 | 仅检索摘要，链接 https://substack.com/@soapboxtrade/note/c-166200942 |
| T&E 分析，electrive 2026-07-13 转述 | 中国品牌在欧盟插混市场份额由 2024 年 3% 升至 13%；中国厂商出口向插混转移；西方品牌因关税减少在中国生产 | 描述性 | 仅检索摘要，https://www.electrive.com/2026/07/13/te-analysis-eu-tariffs-deter-western-producers-from-china-but-byd-and-others-gain-ground/ |
| Reuters 转述，2026 | 中国对欧盟混动出口 2026 年上半年增至 75 亿美元，约为上年同期 25 亿美元的三倍 | 描述性 | 仅检索摘要，https://www.investing.com/news/stock-market-news/chinas-75-billion-eu-hybrid-boom-faces-new-curbs-under-china-eu-deal-4943257 |
| MOFCOM，转引 CnEVPost 2026-10-12 | 欧盟自中国混动进口 2024 年 10.7 万辆，2025 年 30.2 万辆（Eurostat） | 官方统计转述 | 仅二手，https://cnevpost.com/2026/10/12/china-eu-hybrid-trade-allows-growth/ |
| S&P Global Mobility | 预计中国品牌以更多内燃机、混动和插混进口补偿部分纯电进口的减少 | 预测 | 仅检索摘要 |
| Bruegel（First Glance）、Bocconi（IEP）、CEPR VoxEU | 讨论价格承诺的风险与收益，Bruegel 认为价格承诺提高出口利润；VoxEU 一篇题为"Don't swap tariffs for minimum prices on Chinese electric vehicles" | 政策评论，不涉及动力类型替代的估计 | 仅检索结果列出，未打开：https://www.bruegel.org/first-glance/scant-benefits-significant-risks-price-undertakings-chinese-electric-vehicles-entering ；https://iep.unibocconi.eu/eus-price-undertakings-chinese-evs-can-bring-more-risks-solutions ；https://cepr.org/index.php/voxeu/columns/dont-swap-tariffs-minimum-prices-chinese-electric-vehicles |
| ANU Press 章节 | 欧盟对华电动车反补贴税的争议与前景 | 法律与政策分析 | 仅检索摘要，https://press-files.anu.edu.au/downloads/press/n14544/pdf/ch06.pdf |

PIIE、ICCT、IMF/世界银行、arXiv/RePEc 的检索只在通用检索里零星出现（Kiel Policy Brief 的 RePEc 记录除外）；知网、万方和百度学术没有检索，中文文献部分是空白，需要用户自己在校园网下补查。

## 二、书目信息核对与 APA 引用

核对依据为 Crossref 登记的出版社元数据，括号里给出 DOI。

| 序号 | 作者与年份（你给的信息） | 核对结果 | 是否需要更正 |
|---|---|---|---|
| 1 | Flaaen, Hortaçsu & Tintelnot (2020, AER 110(7)) | 卷期页码正确：110(7), 2103–2127，2020 年 7 月 | 无 |
| 2 | Fajgelbaum, Goldberg, Kennedy & Khandelwal (2020, QJE 135(1)) | 正确：135(1), 1–55；在线发表于 2019-11-28，卷期年份为 2020 | 无 |
| 3 | Amiti, Redding & Weinstein (2019, JEP 33(4)) | 正确：33(4), 187–210；正式篇名是"The Impact of the 2018 Tariffs on Prices and Welfare"（工作论文版是"2018 Trade War"） | 篇名应以期刊版为准 |
| 4 | Bown & Crowley (2007, JIE 72(1)) | 正确：72(1), 176–201，2007 年 5 月；工作论文版是 2004 年 | 无 |
| 5 | Santos Silva & Tenreyro (2006, REStat 88(4)) | 正确：88(4), 641–658，2006 年 11 月；工作论文版是 2003 年 | 无 |
| 6 | Feenstra (1988, QJE) | 正确：103(1), 131–146，1988 年 2 月。Crossref 页码只登记了起始页 131，末页 146 出自我的记忆，末页未核实 | 补充卷期，末页待核 |
| 7 | Fajgelbaum, Goldberg, Kennedy, Khandelwal & Taglioni (2024, AER: Insights) | 正确：6(2), 295–312，2024 年 6 月 | 无 |
| 8 | Olden & Møen (2022, Econometrics Journal) | 正确：25(3), 531–553，2022（在线 2022-03-09） | 补充卷期页码 |
| 9 | Roth, Sant'Anna, Bilinski & Poe (2023, J. Econometrics) | 正确：235(2), 2218–2244，2023 年 8 月 | 补充卷期页码 |
| 10 | Cameron, Gelbach & Miller (2008, REStat) | 正确：90(3), 414–427，2008 年 8 月；工作论文版为 2007 年（NBER Technical Working Paper 344） | 补充卷期页码 |
| 11 | 陈强《计量经济学及 Stata 应用》第 2 版 | 一条检索摘要（基于某图书馆馆藏目录）给出：高等教育出版社，2024 年 1 月，ISBN 9787040613018，全书 20 章。另有课件引用年份为 2014，与此不一致，可能是第一版或课件年份 | 年份未核实：以书的版权页为准，我没有打开版权页 |

APA 第 7 版引用（可直接使用）：

- Amiti, M., Redding, S. J., & Weinstein, D. E. (2019). The impact of the 2018 tariffs on prices and welfare. *Journal of Economic Perspectives, 33*(4), 187–210. https://doi.org/10.1257/jep.33.4.187
- Bown, C. P., & Crowley, M. A. (2007). Trade deflection and trade depression. *Journal of International Economics, 72*(1), 176–201. https://doi.org/10.1016/j.jinteco.2006.09.005
- Cameron, A. C., Gelbach, J. B., & Miller, D. L. (2008). Bootstrap-based improvements for inference with clustered errors. *The Review of Economics and Statistics, 90*(3), 414–427. https://doi.org/10.1162/rest.90.3.414
- Fajgelbaum, P. D., Goldberg, P. K., Kennedy, P. J., & Khandelwal, A. K. (2020). The return to protectionism. *The Quarterly Journal of Economics, 135*(1), 1–55. https://doi.org/10.1093/qje/qjz036
- Fajgelbaum, P., Goldberg, P., Kennedy, P., Khandelwal, A., & Taglioni, D. (2024). The US–China trade war and global reallocations. *American Economic Review: Insights, 6*(2), 295–312. https://doi.org/10.1257/aeri.20230094
- Feenstra, R. C. (1988). Quality change under trade restraints in Japanese autos. *The Quarterly Journal of Economics, 103*(1), 131–146. https://doi.org/10.2307/1882645
- Flaaen, A., Hortaçsu, A., & Tintelnot, F. (2020). The production relocation and price effects of US trade policy: The case of washing machines. *American Economic Review, 110*(7), 2103–2127. https://doi.org/10.1257/aer.20190611
- Olden, A., & Møen, J. (2022). The triple difference estimator. *The Econometrics Journal, 25*(3), 531–553. https://doi.org/10.1093/ectj/utac010
- Roth, J., Sant'Anna, P. H. C., Bilinski, A., & Poe, J. (2023). What's trending in difference-in-differences? A synthesis of the recent econometrics literature. *Journal of Econometrics, 235*(2), 2218–2244. https://doi.org/10.1016/j.jeconom.2023.03.008
- Santos Silva, J. M. C., & Tenreyro, S. (2006). The log of gravity. *The Review of Economics and Statistics, 88*(4), 641–658. https://doi.org/10.1162/rest.88.4.641
- 陈强. (2024). *计量经济学及 Stata 应用*（第 2 版）. 高等教育出版社.（出版年份未核实，见上表第 11 行）

作者名字的缩写形式（如中间名首字母 P. D.、K.、J.）我没有逐一核对，Crossref 返回里只核对了姓；交稿前建议对照期刊页面补全名缩写。

## 三、与"只对部分产品或来源国征税引起产品结构或贸易流向替代"直接相关的推荐文献

下面五篇的卷期页码均已用 Crossref 核对；"与本作业的关系"一栏来自我对题名和领域的了解，没有逐篇读全文，已在表里注明。

| 文献 | 书目信息（已核实） | 与本作业的关系（未读全文） |
|---|---|---|
| Brenton, P. (2001). Anti-dumping policies in the EU and trade diversion. *European Journal of Political Economy, 17*(3), 593–607. https://doi.org/10.1016/S0176-2680(01)00047-7 | 核实 | 欧盟反倾销对来源国的贸易转移，是"对部分来源国征税引起流向变化"的早期欧盟证据 |
| Bown, C. P., & Crowley, M. A. (2007). Trade deflection and trade depression. *Journal of International Economics, 72*(1), 176–201. | 核实（已列在第二部分 B） | 一国对某出口来源国的反倾销措施会使该来源国的出口转向第三市场，可直接对应"转向对照市场"的机制 |
| Egger, P., & Nelson, D. (2011). How bad is antidumping? Evidence from panel data. *The Review of Economics and Statistics, 93*(4), 1374–1390. https://doi.org/10.1162/REST_a_00132 | 核实 | 面板数据估计反倾销对贸易的影响，含对非涉案来源国的转移，可用于设计固定效应和控制变量 |
| Vandenbussche, H., & Zanardi, M. (2010). The chilling trade effects of antidumping proliferation. *European Economic Review, 54*(6), 760–777. https://doi.org/10.1016/j.euroecorev.2010.01.003 | 核实 | 反倾销扩散对贸易流量的抑制，涉及采用国数目变化后的流量变化，可作为对照市场受政策影响的背景 |
| Freund, C., Mattoo, A., Mulabdic, A., & Ruta, M. (2024). Is US trade policy reshaping global supply chains? *Journal of International Economics, 152*, Article 104011. https://doi.org/10.1016/j.jinteco.2024.104011 | 核实 | 中美贸易战之后对第三国的贸易转移和转运，类似"对中国纯电征税后流向其他动力类型或市场"的识别思路 |

补充一篇关于产品结构调整的经典文献，已在第二部分 B 中核实：Feenstra (1988) 研究日本汽车在自愿出口限制下转向高质量车型的质量升级，与"出口商在配额或税收约束下改变产品结构"的机制直接相关；用它来支撑"中国厂商把出口结构向未被征税的插混转移"这一论点最合适。

我没有打开的另一条备选：Ketterer 在 *The World Economy* 上的论文"EU anti-dumping and tariff cuts: Trade policy substitution?"（2016，39(5)，576–596，DOI 10.1111/twec.12305，来自 Crossref 的检索结果），讨论政策工具之间的替代，是否适用本作业需要读后判断，因此没有列入推荐。
