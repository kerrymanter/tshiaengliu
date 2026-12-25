# 發布前檢查清單

## 倉庫內容

- [ ] 根目錄包含 `SKILL.md` 與 `agents/openai.yaml`，可作為 agent skill 被正確識別。
- [ ] `raw/` 目錄包含完整的 270 篇古籍純文本 Markdown 語料。
- [ ] `allusions/INDEX.md` 與各主題分片 CSV 結構完整（3,567 組去重事對），每片小於 42 KB，可正常檢索。
- [ ] `prebuilt/` 包含核心總指南 `風格DNA.md`（首 40 行含目錄）、擴充指南 `擴充語體.md` 與四體離線索引 `_meta/corpus_index.json`。
- [ ] `references/redestillation.md`、`tests/test_check_skill.py` 與 `evals/evals.json` 完整且與現行規格一致。
- [ ] `LICENSE` 為完整 GNU AGPL v3.0 原文，且 `README.md` 明確標示 `AGPL-3.0-or-later`。

## 內容一致性與自檢

- [ ] 執行 `python3 scripts/check_skill.py`、`python3 -O scripts/check_skill.py`、`python3 -m unittest discover -s tests -v` 與 `--pack-web` 全數通過。
- [ ] `SKILL.md`、`prebuilt/風格DNA.md`、`prebuilt/擴充語體.md`、`README.md` 與 `agents/openai.yaml` 的載入路徑與目錄結構一致。
- [ ] 明確說明對話與預設產物語體一致，且輸出四六文時須檢索 `allusions/` 並以純粹典雅漢語成文。
