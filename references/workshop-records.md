# 出图检查、五金参数与试折记录（2026-12-29）

用户同意把前次总结的三件事落地：统一出图检查、五金安装参数库、试折补偿记录。由出图执行者处理已有资料并填写，不把这些工作重新交回客户逐单补表。未知项写明影响范围，继续完成无关的已授权工作。

## 文件与使用

- `assets/workshop/drawing-checklist-v1.json`：32项，覆盖来源/尺寸基准、结构装配、孔与五金、直接标注、真实展开、完整交付、固定归档及经验回写。
- `assets/workshop/hardware-catalog-v1.json`：13条有状态和来源的记录，区分项目确认、车间参考、指导书候选、厂家目录、未定变体与待选型号。空值为未知，`shop_qualified=false`表示未证明工厂压装合格。
- `assets/workshop/bend-trials-v1.json`：初始实测库为空。现有Ri/K工程候选不转成工厂已标定值。
- `scripts/workshop_records.py export --out <空目录> --code <本单VER> --project-id <订单号>`：导出带同版前缀的工作簿、CSV/JSON与可直接打开/打印的HTML。工作簿有使用说明、出图检查、五金参数、试折实测、来源索引。默认不覆盖已有记录。
- `scripts/workshop_records.py check-review <本单_CHECKLIST.json>`：检查32项记录是否完整；通过项须有实际证据/检查人/日期，不适用须有理由/检查人/日期。只校验记录结构，不证明证据真实性或制造验收完成。
- `scripts/workshop_records.py calibrate <本单_BEND_TRIALS.json>`：按同条件分组计算统计值；样本不足与待审核分别标明，永远不自动设置制造批准。

这是既有工程验收的记录工具。未把工具自动接入CAD生成器，也不替代实际STEP/CUT/NEST、逐页目视及原有发布门禁。执行者把本单已填写记录附到版本`EVIDENCE/`，不能把空模板说成验收通过。独立管理资料包归档为`客户图纸/YYYYMMDD/无订单/WORKSHOP-RECORDS/VER/`，不混入具体订单成品。

## 五金：先分类型，再选型号

1. 区分攻丝底孔、普通过孔、沉孔、压铆螺钉、压铆螺母、通/盲螺母柱、焊接件；M4不是安装孔径。
2. 查具体供货型号、材质、安装孔及公差、最小板厚、板材硬度、孔心到边距及压装方向/刀具可达。螺母材质是不锈钢不等于适合任意不锈钢板。
3. 螺柱采购必须有螺纹、柱长/实际隔距、通盲、材质及型号依据。不能由外径猜M几或由本库猜长度。
4. 指导书中S/CLS/SP组M4孔5.4，与PEM CLS-M4-0/SP-M4-1目录的5.41及公差分开保存。不得平均、混用，或静默把原型5.4改5.41。原孔与新型号冲突时列出型号、来源版本、差值和采用依据。
5. 7230的Ø2.5攻M3只用于已明确的该项目；M4攻丝3.3、盖过孔4.5同样先核用途和薄板有效牙长，不冒充所有安装孔的默认值。

厂家数值核对于2026-12-29：

- [PEM CLS-M4-0](https://www.pemnet.com/kr/products/product-finder/cls-m4-0/)：目录孔5.41，正公差0.08，孔心边距6.9，HRB上限70。该页未读到推荐最小板厚，库中保留空值。
- [PEM不锈钢紧固件手册](https://www.pemnet.com/wp-content/uploads/sites/2/2022/06/ssdata.pdf#page=3)：物理第3页SP-M4-1孔5.41，正公差0.08，最小板厚1，孔心边距6.9，HRB上限90。旧目录HB185与新版手册HB192不一致，未做HB换算门禁。只录本次核实的字段，不宣称已做压装试验。
- 其余指导书值沿用[用户指定指导书及物理页码](sheetmetal-design-guide-lw-sop-js-213.md)，来源缺少的公差、具体变体、板材与长度留空。

## 试折：可计算不等于可复用标定

首版计算只用于单刀V形折弯试件，长度单位mm：

- `actual_t_mm`、`actual_ri_mm`为实测厚度与回弹后的实际内R。
- `inside_angle_deg`是回弹后的内夹角；弯转角α=180°−内夹角，计算BA/K时α转弧度。
- `outside_a_mm`与`outside_b_mm`是两条外包边，各自由边量到两外表面延长线相交的虚拟尖角；不是内空、切点直段或后挡料。
- `flat_length_mm`是原平坯长度L0；仅一刀，`bend_count=1`、`dimension_basis=outside_virtual_sharp`。
- `BD=A+B−L0`；`BA=2(Ri+t)tan(α/2)−BD`；`K=(BA/α−Ri)/t`。计算拒绝非法角度、非正尺寸、缺基准、多刀及不合理BA/K，不能以错误数据生成补偿。

实测JSON每条还须有`sample_id`、`material`、`batch`、`nominal_t_mm`、`machine_id`、`punch_id`、`die_id`、`die_v_mm`、`target_inside_angle_deg`、`process`、`evidence`。按这些条件分组，至少3个独立样本才进入待审核统计；工作簿目标A/B、目标角度及允许偏差由实际需求填写，不预设±0.1。

审核发布前还须核材料批次、测量方法、实测R/厚度与角度、目标偏差、重复性、刀模状态、审核签名/日期及应用范围；实际条件变化需复核。K平均值只是候选统计，不直接回填生成器或旧图。无实测时保持空库，仍可按明确标注的工程候选推进试件设计。

参考：[Autodesk折弯表](https://help.autodesk.com/cloudhelp/2024/ENU/Inventor-Help/files/GUID-27FD9757-5B40-4528-B361-D9BDFDB2EA4D.htm)强调材料/厚度/R/角度及设备刀模条件；[K因子实测核定](https://www.autodesk.com/support/technical/article/caas/sfdcarticles/sfdcarticles/How-to-calculate-K-Factor-for-Inventor-Sheet-Metal.html)需按成形件测量调整。未将网上参数作为本工厂实测结果。
