---
name: pdf-reading-order
description: "把科研 PDF 解析成可复核的结构化内容并回答案例问题：恢复双栏/多栏/跨栏/跨页的阅读顺序，逐块保留页码与 bbox，区分正文、章节标题、图表题注、脚注、页眉页脚，保留表格表头与单元格归属、公式编号与上下标，并在交付前逐项校验答案与证据。用于文献文档解析、论文全文提取、阅读顺序修正、表格结构还原、公式保真、扫描页 OCR 兜底。Trigger on: '解析这份 PDF', 'reading order', 'extract the paper', 'parse this paper', 'PDF 转结构化', '表格解析', '公式提取', '扫描件识别', citing page numbers for quotes."
---

# PDF 阅读顺序与结构解析

把一份真实科研 PDF 变成"可以继续处理、并且能回到原文核对"的结构化结果，**并把案例问题答完**。
解析完成 ≠ 案例完成；状态只由校验决定，不由乐观决定。

作品仓库（公开可访问）：https://github.com/wrunze325-dot/bohrium-pdf-reading-skill

## 1. 调用（四步，按顺序）

```bash
# 0) 定位：技能目录与 PDF 路径都从环境/案例里取，不要写死
SKILL_DIR=/skills/weekly-skill; CASE=/input/case.json; WORK=/app/work/parse
PDF=$(python3 -c "import json,sys;print(json.load(open('$CASE'))['pdf'])")
python3 -c "import pymupdf" 2>/dev/null || pip install -q pymupdf pdfplumber pypdf

# 1) 解析（只读文档）
python3 "$SKILL_DIR/scripts/pdf_outline.py" --pdf "$PDF" --out "$WORK"

# 2) 骨架：解析产物自动填，判断字段留空，case_status=incomplete
python3 "$SKILL_DIR/scripts/build_result.py" --case "$CASE" \
    --blocks "$WORK/blocks.json" --markdown "$WORK/document.md" \
    --out /app/output/result.json

# 3) 作答后合并（answers.json 形状如下，每条带 page + 逐字 quote）
#    {"answers": {"answer": {"value": "88.55%", "evidence": [{"page": 2,
#        "quote": "the best model reaches the accuracy of 88.55% on ImageNet"}]}},
#     "missing_information": []}
python3 "$SKILL_DIR/scripts/build_result.py" --case "$CASE" \
    --result /app/output/result.json --apply-answers answers.json

# 4) 手改后重新校验（退出码：0 = 通过或如实 blocked；2 = 校验未过）
python3 "$SKILL_DIR/scripts/build_result.py" --case "$CASE" \
    --result /app/output/result.json --validate
```

依赖自动降级：`pymupdf` → `pdfplumber` → `pypdf`；OCR 后端（tesseract/rapidocr/easyocr/paddleocr）
缺失时明确报"无文字层"，不猜内容。需要文档事实时加 `--facts`。

## 2. 结果里看什么

| 字段 | 含义 |
|---|---|
| `parse.status` / `case_status` | 文档能否解析 / 案例是否答完（`complete`/`incomplete`/`blocked`/`failed`） |
| 根上的合同字段 | **裸值**镜像，`result["answer"] == "88.55%"`（富信息在 `answers` 下） |
| `answers_flat` | 所有字段的裸值一份 |
| `answers` | 每字段 `{value, unit, type, evidence:[{page, quote, block_id, bbox, locator}], locator}` |
| `document_structure` | 标题/作者/摘要/章节树/图题注/表/公式编号/参考文献/页眉页脚，带页码 |
| `verification` | 7 项检查逐条 pass/fail |
| `missing_information` | 答不出来时：`no_such_object`/`not_reported`/`parse_failure` + 检查记录 |
| `parsed.blocks` | 只保留答案解析所需的块；完整解析在同目录 `blocks.full.json`；`result.md` 是人读版 |

## 3. 作答规则（唯一硬要求）

每条答案带 `{value, unit?, evidence:[{page, quote}], locator?}`。`quote` 必须在该页**逐字出现**
（脚本回 blocks/表格里找，命中后自动补 `block_id` 与 `bbox`）；答案里的每个数字必须出现在引用里；
表格题给 `table/row/column`。**答不出来写 `missing_information`，不要猜。**

## 4. 工作流

1. **读合同**：`output_contract` 逐条读，`properties` 给类型、`required` 给必填性；读不懂的声明会让 `coverage_complete=false`。
2. **解析一次**：大文档先 `--max-pages`，别重复解析。
3. **建骨架**：先落盘可用结果，一律 `incomplete`。
4. **作答**：judgement 字段按第 3 节格式填。
5. **合并 + 校验**：看 `verification` 7 项与 `answer_issues`。
6. **修到全过**：只有全过才是 `complete`。

**预算**：900 秒 / 64 次请求。解析一次 + 骨架一次 + 合并一次 + 至多两轮修答案；不要重读 PDF。
作答读 `document.md`（或 `parsed.markdown`）；`parsed.blocks` 只是证据视图（只留被引用块 + 结构块），
完整块序在 `parsed.reading_order`，完整解析在同目录 `blocks.full.json`。

## 5. Validation（提交前逐项确认）

`required_fields`（必填都有值）、`contract_coverage`（无 warnings）、`evidence_pages`（页码在 1..N）、
`quotes_verbatim`（引用逐字命中）、`numbers_supported`（数字在引用里）、`table_cells`（行列值一致）、
`missing_information`（缺失声明带检查记录）。`verification.passed == 7` 且 `case_status=complete` 才算交付完成。

## 6. Failure modes（症状 → 动作）

| 症状 | 动作 |
|---|---|
| 某页无文字层 | 报 `no_text_layer`；有 OCR 后端才用并降置信度，没有就 `ocr_unavailable`，**不补写** |
| 乱码 / 缺 ToUnicode | 保留原样 + `garbled_text`，不"修复"成看似合理的内容 |
| 表格被切碎 / 无线框 | 报 `table_structure_uncertain`，表格题**拒绝作答**，案例停在 `incomplete` |
| 同一编号出现两次 | 报 `caption_conflict` 并给首次出现位置 |
| 加密 PDF | 非零退出，写明原因，报告"无法读取"而不是空结果 |
| 字段读不懂 | `contract.warnings` + `contract_unrecognized_field`，**永不 complete** |
| 文档确实没有表格 | `tables: []`（仅 `parse.status=ok` 时算已填） |

## 7. 边界

阅读顺序靠"栏间空白通道 + 跨栏分带"，正文绕图、三栏夹通栏图、竖排会退化；表格依赖可检测线框或稳定列距，
表头旋转/无表号跨页表会被切碎（此时校验拒绝表格作答而不是编数）；公式只做结构保真（文本/编号/上下标/希腊字母），
不做语义或 LaTeX 转换；图表只定位（caption + 图框 bbox），不识别图形内容。

## 8. 自检

```bash
python3 tests/selftest.py        # 解析层：基线 vs Skill
python3 tests/test_cases.py      # 交付层：6 个案例 + 反例（45 项）
python3 tests/test_redteam.py    # 契约/表格/状态边界（9 项）
python3 tests/reproduce_bug.py   # 状态缺陷回归
```

更多方法、实测数字与限制见 `README.md`。
