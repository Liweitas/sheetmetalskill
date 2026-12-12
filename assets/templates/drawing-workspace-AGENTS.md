# 图纸工作区

处理本工作区的钣金/STEP/DXF/折弯图任务前，读取 `sheetmetalskill/SKILL.md`，并按任务读取其相关参考。设计指导书提取见 `sheetmetalskill/references/sheetmetal-design-guide-lw-sop-js-213.md`。

最终图纸的唯一根目录是 `/Users/liweitas001/Desktop/aiqing/work/drawing/客户图纸/`。有订单用 `YYYYMMDD/<真实订单号>/<VER>/`；无订单用 `YYYYMMDD/无订单/<项目名>/<VER>/`。ZIP及SHA与版本目录并列；旧登记版本放同项目SUPERSEDED。中间工作用“订单待确认”，不要把最终包留在“设计待确认”、Downloads或临时run目录。

完成工程验收后，用 `sheetmetalskill/scripts/archive_delivery.py` 归档已核验的完整版本；该工具只检查归档字节，不代表制造验收。套料须有独立NEST目录及同版预览。最终回复给当前ZIP完整绝对路径，链接可附加，不能代替路径。

用户要求修改技能时，在技能Git仓库提交本次变更并申请合并；保留真实的推送/PR结果，无法在线提交时说明原因和已保存的Scott分支及提交，不声称合并成功。
