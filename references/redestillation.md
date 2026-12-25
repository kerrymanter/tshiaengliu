# 重新蒸餾工作流（維護者專用）

> 僅在用戶明確要求調整語料並重生成 `distilled/` 時讀取本檔（`distilled/` 存在時自動優先於 `prebuilt/`）。

## 執行進度核對表

```text
Redestillation Progress:
- [ ] Step 1: 執行 --stats 取得最新四體實測統計與跨體對照
- [ ] Step 2: 複核邊界篇，寫出 distilled/_meta/corpus_index.json 並重跑 --stats --target distilled
- [ ] Step 3: 依最新數據撰寫 distilled/風格DNA.md（附頂部目錄、原例與範例）
- [ ] Step 4: 執行 check_skill.py --target distilled 與單元測試驗證通過
```

## 一、執行步驟

1. **取得客觀統計**：執行 `python3 scripts/check_skill.py --stats`，取得四體（`中古口語公牘`、`駢散兼行`、`四六駢文`、`六朝駢論`）句律、標點、去引語高頻詞、跨體對照、邊界篇與範文候選。
2. **複核邊界篇並寫出索引**：
   - 細讀 `--stats` 標出的邊界篇與新增語料，寫入 `distilled/_meta/corpus_index.json`（非創作性附件可設 `"exclude_from_stats": true`；確保每篇 `char_count` 與 `exact_han_count()` 一致）。
   - 重跑 `python3 scripts/check_skill.py --stats --target distilled` 取得定稿數據；若替換核心範文，同步更新 `SKILL.md` 第一節與 `prebuilt/擴充語體.md` 範文清單。
3. **撰寫 `distilled/風格DNA.md`**：比照 `prebuilt/風格DNA.md` 結構（說明採中性現代繁體白話，古文限置引文與範例框；頂部附 `## 目錄`，含以下四節）：
   - **一、三體路由與優先序**：列實測篇數／字數、擴充語體入口、兩條底線與規則衝突優先序。
   - **二、中古口語公牘**：列文白定位與語體邊界、起訖口吻與短句節奏；彙整高頻句法對照表（古今異義詞附 2–4 字短釋義，原例必逐字出自 `中古口語公牘` 實文）；列單段與 `一、……` 條疏格式；附 3 至 4 組現代工程範例（置於 `example-ldy` 代碼框）。
   - **三、駢散兼行**：列實測句律、立論／設問駁難／條陳／落策骨架、常用推論虛詞與 1 組架構權衡範例。
   - **四、四六駢文**：列實測句律、依 `allusions/INDEX.md` 與 `--allusion` 檢典步驟，附 1 組純漢文句律結構範例。
4. **執行驗收**：
   ```bash
   python3 scripts/check_skill.py --target distilled
   python3 -m unittest discover -s tests -v
   ```
   確認全部校驗與單元測試通過後定稿。
