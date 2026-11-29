---
name: pdf-reading-order
description: "把科研 PDF 解析成可复核的结构化内容并回答案例问题：恢复双栏/多栏/跨栏/跨页的阅读顺序，逐块保留页码与 bbox，区分正文、章节标题、图表题注、脚注、页眉页脚，保留表格表头与单元格归属、公式编号与上下标，并在交付前逐项校验答案与证据。用于文献文档解析、论文全文提取、阅读顺序修正、表格结构还原、公式保真、扫描页 OCR 兜底。Trigger on: '解析这份 PDF', 'reading order', 'extract the paper', 'parse this paper', 'PDF 转结构化', '表格解析', '公式提取', '扫描件识别', citing page numbers for quotes."
---

# PDF 阅读顺序与结构解析（pdf-reading-order）

把一份真实科研 PDF 变成"可以继续处理、并且能回到原文核对"的结构化结果，**并把案例问题答完**。
解析完成 ≠ 案例完成；状态只由校验决定。

作品仓库（公开可访问）：https://github.com/wrunze325-dot/bohrium-pdf-reading-skill

## 1. 这个 Skill 解决什么

| 问题 | 普通文本抽取 | 本 Skill |
|---|---|---|
| 双栏/多栏页面 | 按内容流输出，左右栏交替、相邻段落拼接 | 先检测栏间空白通道，再按栏分段读取 |
| 跨栏标题 / 通栏图表 | 当作普通段落，把左右两栏拼成一句 | 识别跨栏元素，作为分带边界 |
| 表格 | 单元格文字散落成行 | 行列结构 + 表头，跨页续表合并回头部 |
| 公式 | 符号丢失、编号与上下标散落 | 公式文本 + 编号 + 上下标 + 希腊字母 |
| 脚注 / 页眉页脚 | 混进正文 | 单独分类，不污染阅读顺序 |
| 扫描页 | 输出空文本，看起来"没有内容" | 明确报告"无文字层"，尝试 OCR，失败则如实标注 |
| 定位 | 无 | 每块 `page` + `bbox` + `locator`，答案另带逐字引用 |
| 案例问答 | 全文丢给模型，答案无出处 | 答案必须过证据校验，脚本逐项判定 |

## 2. 依赖与调用

**运行环境**：Python 3.9+。依赖自动降级：

| 依赖 | 用途 | 缺失时 |
|---|---|---|
| `pymupdf`（首选） | 字符级坐标、字体、绘图区 | 降级 pdfplumber，再降级 pypdf（结果里标注降级） |
| `pdfplumber` | 表格行列与单元格 | 几何切分做低置信度表格（confidence 0.5） |
| `tesseract`/`pytesseract`/`rapidocr`/`easyocr`/`paddleocr` | 扫描页 OCR | 标"无文字层 + 无 OCR 后端"，不猜内容 |

```bash
SKILL_DIR=/skills/weekly-skill; WORK=/app/work/parse; CASE=/input/case.json

# 1) 解析（只负责读文档）
python3 "$SKILL_DIR/scripts/pdf_outline.py" --pdf /input/paper.pdf --out "$WORK"

# 2) 骨架：解析产物自动填，判断字段留空，case_status=incomplete
python3 "$SKILL_DIR/scripts/build_result.py" --case "$CASE" \
    --blocks "$WORK/blocks.json" --markdown "$WORK/document.md" \
    --out /app/output/result.json

# 3) 读原文作答（answers.json 里每条带 page + 逐字 quote），合并并校验
python3 "$SKILL_DIR/scripts/build_result.py" --case "$CASE" \
    --result /app/output/result.json --apply-answers answers.json

# 4) 手改后重新校验（不通过退出码 2）
python3 "$SKILL_DIR/scripts/build_result.py" --case "$CASE" \
    --result /app/output/result.json --validate
```

需要文档事实（页数、表格数、可检索词）时加 `--facts`。

## 3. 输出结构

`blocks.json`：`source` / `layout` / `blocks[]`（`type/page/bbox/column/locator/text/rich_text/scripts`，
表格带 `header/rows/row_pages/header_page`，公式带 `formula_number/greek/symbols`）/`tables`/`formulas`/
`figures`/`uncertainties`/`status`。

`result.json`（`schema: pdfoutline/result/v2`）：

| 字段 | 含义 |
|---|---|
| `parse.status` | 文档能否解析：`ok`/`partial`/`failed` |
| `case_status`（= `status`） | 案例是否答完：`complete`/`incomplete`/`blocked`/`failed` |
| `answers` | 每个合同字段一项；判断字段含 `value/unit/type/evidence/locator`；每条 `evidence` 另带 `context`（所在句与前后句，表格为表头+命中行）与 `derivation`（值怎么得到的） |
| 顶层同名字段 | 每个合同字段在根上再镜像一份，读 `result["answer"]` 也能取到 |
| `document_structure` | 标题 / 作者 / 摘要 / 章节树 / 图题注 / 表（表头、行数、跨页）/ 公式编号 / 参考文献 / 页眉页脚，各带页码 |
| `verification` | 7 项检查的通过情况（必填字段、合同覆盖、页码范围、逐字引用、数字溯源、表格行列、缺失声明） |
| `missing_information` | 答不出来时：`no_such_object` / `not_reported` / `parse_failure` + 检查记录 |
| `contract` | 读到的字段清单（structural/judgement）、是否需要、`warnings`、`coverage_complete` |
| `github` | 若 `GITHUB_URL.txt` 在 Skill 目录，写入仓库链接 |
| `change_log` | 解析、骨架、作答、校验各步记录 |

## 4. 工作流（按顺序，别跳步）

1. **读合同**：`/input/case.json` 的 `output_contract` 逐条读，记下每个字段名、类型、是否必填。
   `properties` 给类型与描述，`required` 给必填性；读不懂的声明会让 `coverage_complete=false`。
2. **解析一次**：`pdf_outline.py` 跑一次即可；大文档先 `--max-pages`，别重复解析。
3. **建骨架**：`build_result.py --blocks …`，先落盘可用结果，`case_status=incomplete`。
4. **作答**：对每个 judgement 字段写 `{value, unit, evidence:[{page, quote}], locator?}`。
   表格题必须给 `table/row/column`；答不出来写 `missing_information`，不要猜。
   脚本会在每条证据上补两个**推导出来**（不是模型自述）的字段：
   `context` = 引用所在句 + 前后句（表格题为"表头 + 命中行"），`derivation` = 这个值怎么得到的
   （表格给 table/row/column/命中行文本，正文给 block 与页码）。
5. **合并 + 校验**：`--apply-answers`，看 `verification` 的 7 项与 `answer_issues`。
6. **过不了的字段逐个修**：改答案或补证据，再 `--validate`；只有全过才是 `complete`。

**预算**：900 秒 / 64 次请求。解析一次 + 一次骨架 + 一次合并 + 至多两轮修答案；
不要反复读整份 PDF——答案从 `parsed.blocks` 里取，证据用 `locator` 回到原页。

## 5. Validation（提交前逐项确认）

| 检查 | 通过条件 |
|---|---|
| `required_fields` | 所有必填字段都有值（`contract.pending` 为空） |
| `contract_coverage` | `contract.warnings` 为空，字段没有被丢弃 |
| `evidence_pages` | 每条引用的 `page` 在 `1..总页数` |
| `quotes_verbatim` | 每条 `quote` 在引用页逐字出现（脚本回查 blocks/表格） |
| `numbers_supported` | 答案里每个数字都能在证据引用里找到 |
| `table_cells` | 表格答案的 table/row/column 存在且与值一致 |
| `missing_information` | "没有/未报告"类声明带有检查记录（`checked.tables`、`checked.queries`） |

`verification.passed` 等于 7 且 `case_status=complete` 才算交付完成。

## 6. Failure modes（症状 → 动作）

| 症状 | 动作 |
|---|---|
| 某页无文字层 | 报 `no_text_layer`；有 OCR 后端则 `ocr_used` 并降置信度，没有就 `ocr_unavailable`，**不补写** |
| 字体缺 ToUnicode、文字乱码 | 保留原样 + `garbled_text`，不要"修复"成看起来合理的内容 |
| 表格被切碎/无线框 | 保留低置信度结构 + `table_structure_uncertain`；表格题拒绝作答（`table_cell_mismatch`），案例停在 `incomplete` |
| 同一编号出现两次 | 报 `caption_conflict` 并给首次出现的位置 |
| 加密 PDF | 非零退出，`run.log` 写明；报告"无法读取"而不是空结果 |
| 字段读不懂 | `contract.warnings` + `contract_unrecognized_field`，**永远不能 complete** |
| 引用页码写成总页数 | `page_out_of_range` / `quote_not_found`，回到原文找正确页 |
| 文档确实没有表格 | `tables: []`（仅 `parse.status=ok` 时算已填），否则 `structural_empty_unconfirmed` |

## 7. 边界与已知限制

- 阅读顺序基于"栏间空白通道 + 跨栏分带"；正文绕图、三栏夹通栏图、竖排会退化。
- 表格依赖可检测线框或稳定列距；表头旋转、单元格内换行、无表号跨页表会被切碎
  （arXiv 2010.11929 的 Table 1 就是这类），此时校验会拒绝表格作答而不是编数。
- 公式只做结构保真（文本/编号/上下标/希腊字母），不做数学语义或 LaTeX 转换。
- 图表只定位（caption + 图框 bbox），不识别图形内容。
- 无文字层且无 OCR 后端时，该页内容不进结果。

## 8. 最小示例（示例数据，不是正式案例结果）

```bash
python3 tests/make_fixtures.py                      # 生成示例 PDF（需要 reportlab）
python3 scripts/pdf_outline.py --pdf tests/fixtures/two_column.pdf --out /tmp/ex
python3 scripts/build_result.py --case examples/case.example.json \
    --blocks /tmp/ex/blocks.json --markdown /tmp/ex/document.md --out /tmp/ex/result.json
python3 scripts/build_result.py --case examples/case.example.json \
    --result /tmp/ex/result.json --apply-answers examples/answers.example.json --validate
```

- `examples/example_result.incomplete.json`：只解析完，`status=incomplete`，`verification` 里能看到待办
- `examples/example_result.json`：`status=complete`，`answer=0.98`，证据 `page 2`，
  行列 `Two-column + skill` / `Order acc.`，`document_structure` 与 `verification` 齐全

## 9. 自查

```bash
python3 tests/make_fixtures.py      # 合成样本 + 真值
python3 tests/selftest.py           # 解析层：基线 vs Skill
python3 tests/test_cases.py         # 交付层：6 个案例的 v4/v5 对照 + 反例
python3 tests/reproduce_bug.py      # 状态缺陷回归
```

改解析逻辑先跑 `selftest.py`，改交付逻辑先跑 `test_cases.py`。
