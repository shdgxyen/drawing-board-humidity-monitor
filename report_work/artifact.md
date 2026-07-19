# 画板湿度检测技术报告模板执行契约

## Reference

- 主参考：`/Users/huyubo/Desktop/智勇/乐高分拣机械臂/乐高分拣机械臂技术报告_待审核.docx`
- SHA-256：`d211a8c49e54ce6adf995f709ffbe73a962a22066556eca728ecde41c9782c30`
- 参考渲染：`/private/tmp/board-moisture-report.eVeK3B/reference-render`
- 样式证据：`/private/tmp/board-moisture-report.eVeK3B/reference-style-evidence.json`
- 包清单：`/private/tmp/board-moisture-report.eVeK3B/reference-package-inventory.tsv`
- 页数：11；节数：1；Heading 1：9；Heading 2：11；正文表格：15；内嵌图片：8（组成 5 个题注图）；字段、正文脚注、内容控件：0。
- LibreOffice 渲染环境未正确显示 `Songti SC` 中文字形，但页形、分页、表格和图片位置可见；最终文件仍须保留参考文档的 `Songti SC` 字体设置，并以结构审计和同环境对比作为补充检查。

## Page System

- A4 纵向，21.0 cm x 29.7 cm。
- 上、下、左、右页边距均约 2.5 cm；正文单栏，正文可用宽度 16 cm。
- 仅一节；无首页差异、奇偶页差异、页眉、页脚或页码。
- 标题后直接进入正文，不制作封面、摘要、关键词或目录。
- 第 1 章后、第 2 章后及结论章前使用显式分页；其他章节按内容自然续排。

## Typography

- 全文主字体：`Songti SC`，黑色。
- 报告标题：普通段落直接格式，16 pt、加粗、居中，段后 8 pt，无首行缩进、与下段同页。
- 一级标题：`Heading 1`，15 pt、加粗、左对齐，段前 8 pt、段后 4 pt、1.25 倍行距、与下段同页。
- 二级标题：`Heading 2`，14 pt、加粗、左对齐，段前 6 pt、段后 3 pt、1.25 倍行距、与下段同页。
- 正文：`Normal`，12 pt、两端对齐、首行缩进 24 pt、1.25 倍行距、段前后 0 pt。
- 图表题注：`Normal` 直接格式，10.5 pt、居中、无首行缩进、段前 2 pt、段后 4 pt。
- 参考文档的标题和表题采用中文顺序编号，不使用自动题注字段。

## Lists, Tables And Figures

- 参考文档无项目符号或编号列表；流程和测试内容使用正文、分级标题和三线表表达。
- 表格宽度固定为 16 cm；列宽按信息密度明确设置，禁止自动调整列宽。
- 三线表：表顶和表底为 1 pt 黑线，表头底线为 0.75 pt；无竖线和内部横线。
- 单元格内边距约 80 DXA；文字 10.5 pt、居中、垂直居中、1.25 倍行距；表头加粗。
- 表格允许按行自然跨页，首行重复为表头；不得使用固定行高。
- 图片为内嵌式、段落居中，宽度不超过正文；题注紧随图片并与其保持同页。
- 新报告允许使用与参考相同的黑白技术框图、由本项目真实网页样式生成的界面示意，以及用户提供的本项目实物照片；不得使用无来源的实物照片或装饰性图片。

## Components And Content Flow

1. 项目概述：两段项目说明与“功能目标与完成状态”表。
2. 技术路线：处理链路说明、技术路线阶段表、系统总体架构与数据流图。
3. 方案选型：`3.1` 硬件与执行机构、`3.2` 开发环境与软件；各含选型表，可配硬件接线图。
4. 系统总体设计：模块边界、输入输出及控制关系表。
5. 硬件、供电与基础标定：`5.1` 接线与供电、`5.2` 传感器标定；各含参数表。
6. 湿度检测与加热控制：`6.1` 三路采样与滤波、`6.2` 自动加热状态机、`6.3` 安全与手动调试；各含参数或状态表。
7. 路由器联网与网页监控：`7.1` STA 连接和 mDNS、`7.2` 网页与状态接口；含网络参数表、网页字段表和界面图。
8. 集成调试与测试结果：`8.1` 关键问题与处理、`8.2` 功能与构建测试；含调试表、功能测试表、关键性能记录表和系统实物图。
9. 结论：两段总结，第一段陈述已完成闭环，第二段说明标定、反馈和供电边界。

## Slot Map

- `word/document.xml` 正文：全部替换为画板湿度检测项目内容；保留最终 `sectPr`，复用标题、Heading 1、Heading 2、Normal、题注、三线表和图片段落模式。
- `word/styles.xml`、`word/stylesWithEffects.xml`、`word/theme/theme1.xml`、`word/fontTable.xml`：保留参考文档并复用，不创建第二套样式系统。
- `word/settings.xml`、`word/webSettings.xml`、`word/numbering.xml`、`customXml/*`：保留。
- `word/header*`、`word/footer*`、脚注、批注、内容控件：参考正文未使用，不新增。
- `docProps/*`：允许更新为本项目标题、主题和通用关键词；不写入 Wi-Fi 密码、个人信息或采购链接。
- `word/media/*` 及图片关系：可新增系统架构、接线、状态机、网页界面图和用户提供的系统实物图；参考文档原媒体允许作为未引用的保留部件存在，不得在新正文中继续显示。

## Package Preservation

- 基线包共 34 个部件；完整部件路径、大小和 SHA-256 见 `reference-package-inventory.tsv`。
- Preserve-only：`[Content_Types].xml` 中与样式/主题/属性相关的声明、`_rels/*` 中非正文媒体关系、`customXml/*`、`docProps/*`（除允许更新的核心文本元数据）、`word/styles*.xml`、`word/theme/*`、`word/fontTable.xml`、`word/settings.xml`、`word/webSettings.xml`、`word/numbering.xml`。
- Editable：`word/document.xml`、其 `.rels` 中新增图片关系、新增 `word/media/*`、`docProps/core.xml` 的标题/主题/关键词文本。
- 参考文件在构建前后必须保持原路径和原 SHA-256。

## Fidelity Gates

- 最终文件保持 A4、约 2.5 cm 四边距、单节、无页眉页脚、`Songti SC`、相同字号层级和黑白三线表。
- 保持 9 个一级章节、11 个二级章节、15 张三线表的结构密度；图片数量可按本项目证据调整，但题注和位置规则不得改变。
- 逐页检查：无文字/表格截断，无标题孤行，无图题拆页，无异常大空白，无表格越界，无密码、采购链接或伪造测试数据。
- 技术真实性：默认干湿标定值只能写成程序预置参考值；网页只能表述“控制输出”，不得声称测得电流、温度或实际发热；编译成功不得等同于全部硬件测试。
