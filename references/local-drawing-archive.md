# 本工作区固定归档路径（2026-12-03）

用户已多次明确要固定目录，并要求交付时给完整路径。本条延续2026-11-26的`客户图纸`根目录，补上无订单项目的固定位置，替代“无订单就把最终包留在任意工作目录”的旧处理。

## 唯一最终目录

```text
/Users/liweitas001/Desktop/aiqing/work/drawing/客户图纸/
  YYYYMMDD/
    <真实订单号>/
      <VER>/                     # 唯一当前完整版本
        PDF/ STEP/ ...
      <VER>_CONFIRM_DRAFT.zip
      <VER>_CONFIRM_DRAFT.zip.sha256
      CURRENT.json
      SUPERSEDED/                # 旧版本目录、ZIP及校验文件
    无订单/
      <项目名>/                  # 例如挂架；项目名不冒充订单号
        <VER>/
        <VER>_CONFIRM_DRAFT.zip
        <VER>_CONFIRM_DRAFT.zip.sha256
        CURRENT.json
        SUPERSEDED/
  _资料/                         # 用户提供的设计规范等参考资料
```

- 有订单：日期取本单订单日码/VER日期段；外层为真实订单号。无订单：日期取项目首次建档日，修订沿用；用有意义的项目名，既不捏造编号，也不为缺订单号反复停工。
- ZIP内部有订单是`<真实订单号>/<VER>/...`；无订单是`<项目名>/<VER>/...`，其`CURRENT.json`明确标记`kind=project`。日期和“无订单”是归档命名空间，不是假的订单号。
- 中间工作有订单放`订单待确认/<真实订单号>/<VER>/`，无订单放`订单待确认/无订单/<项目名>/<VER>/`。`设计待确认`、Downloads、Desktop、临时run目录和聊天附件不再作为最终投递位置。
- 正文PDF在`<VER>/PDF/`。套料有独立目录：沿既有合法结构使用`NEST/`或`DXF/NEST/`，含合并套料DXF及同版预览；不能只把一个NEST文件混放在单件CUT目录便称目录齐全。归档工具不擅改现有包内工程路径或CAD/PDF内容。
- 新版本只保留一份当前版本，之前由工具登记的版本、ZIP、SHA移入同项目的`SUPERSEDED/`；不删除或迁移未登记的不明文件。历史项目是否批量迁移以用户该次要求为准。
- 原图/原型孔、图纸版本、加工用途和真实验收状态不因归档改变。归档成功只说明落盘及字节完整性，不代表制造门禁或生产放行。

## 实际落盘工具

先完成本单的几何/展开/孔位/PDF/齐套门禁，再归档已经可交付的完整版本目录。工具保留源目录所有文件的字节，重打固定层级ZIP，并逐成员校验。若源目录本身缺件，不得借归档工具声称齐套。

```bash
# 只查看本单会使用的固定位置，不写文件。
python3 scripts/archive_delivery.py plan --date 20261124 \
  --order-number 5127448323010005648 --version S-201-1-20261124-002-v2

# 已核验的STAGE必须是完整版本目录，而不是旧ZIP或一份散PDF。
python3 scripts/archive_delivery.py archive /ABS/VER \
  --date 20261124 --order-number 5127448323010005648 \
  --version S-201-1-20261124-002-v2

# 无订单项目也始终落在同一个最终根目录。
python3 scripts/archive_delivery.py plan --date 20261203 \
  --project-name 挂架 --version 挂架_冷板1.2_v5
```

CLI没有任意`--root`参数；本工作区根目录固定。已有版本不覆盖，登记版本倒退拒绝；同一身份修订应升vN。源目录不移动，原件不删除。工具只把`CURRENT.json`登记的旧版归档，不能按模糊文件名批量搬用户文件。

最后回复必须带一条完整当前ZIP的绝对路径，例如代码块里的`/Users/.../客户图纸/.../VER_CONFIRM_DRAFT.zip`；下载链接可附加，不能代替路径。回复前检查该路径存在、ZIP能解压、内部只有本单身份及本版本。
