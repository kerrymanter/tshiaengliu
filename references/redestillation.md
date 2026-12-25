# 重新蒸餾工作流（維護者專用）

> 僅在用戶明確要求調整語料並重生成 `distilled/` 時讀取本檔（`distilled/` 存在時自動優先於 `prebuilt/`，含 `--style` 與 `--pack-web`）。

## 執行進度核對表

```text
Redestillation Progress:
- [ ] Step 1: 執行 --stats 取得最新四體與子類實測統計及跨體對照
- [ ] Step 2: 複核邊界篇，寫出 distilled/_meta/corpus_index.json 並重跑 --stats --target distilled
- [ ] Step 3: 依最新數據撰寫 distilled/風格DNA.md（及必要時更新擴充語體.md）
- [ ] Step 4: 執行 check_skill.py --target distilled 與單元測試驗證通過
```

## 一、執行步驟

1. **取得客觀統計**：執行 `python3 scripts/check_skill.py --stats`，取得四體（`中古口語公牘`、`駢散兼行`、`四六駢文`、`六朝駢論`）與子類（如 `四六駢文·論事陳情`）句律、標點、句末語氣詞、去引語高頻詞、跨體對照、邊界篇與範文候選（候選長度區間 120–450 字）。
2. **複核邊界篇並寫出索引**：
   - 細讀 `--stats` 標出的邊界篇與新增語料，寫入 `distilled/_meta/corpus_index.json`（非創作性附件可設 `"exclude_from_stats": true`，論事陳情四六可標 `"subregister": "論事陳情"`；確保每篇 `char_count` 與 `exact_han_count()` 一致）。
   - 重跑 `python3 scripts/check_skill.py --stats --target distilled` 取得定稿數據；若替換核心範文，同步更新 `SKILL.md` 第一節與 `prebuilt/擴充語體.md` 範文清單。
3. **撰寫 `distilled/風格DNA.md`**：比照 `prebuilt/風格DNA.md` 結構（說明採中性現代繁體白話，古文限置引文與範例框；頂部附 `## 目錄` 且錨點須與標題對應，含以下四節）：
   - **一、四體路由與優先序**：列各體實測篇數／字數（須與索引加總完全一致）、兩條底線與規則衝突優先序。
   - **二、中古口語公牘**：列文白定位與語體邊界、起訖口吻與短句節奏；依頻率由高至低彙整常用句法對照表（原例必逐字出自 `中古口語公牘` 實文）；列單段與 `一、……` 條疏格式；附 3 至 4 組現代工程範例（置於 `example-ldy` 代碼框）。
   - **三、駢散兼行**：列實測句律、立論／設問駁難／條陳／落策骨架、常用推論虛詞與 1 組架構權衡範例。
   - **四、四六駢文**：列實測句律、表狀體式分際與依 `allusions/INDEX.md`、`--allusion` 檢典步驟，附 1 組純漢文句律結構範例。
   - 若調整四六論事陳情或六朝駢論語料，同步更新 `distilled/擴充語體.md` 實測數據。
4. **執行驗收**：
   ```bash
   python3 scripts/check_skill.py --target distilled
   python3 -m unittest discover -s tests -v
   ```
   校驗門檻：長參考指南（> 100 行）須於首 40 行設目錄且錨點有效；典故分片單檔 `<= 42 KB`；口語公牘節奏上限為 `avg <= 基準+1.5`、`>=9 <= min(30%, 基準+15%)`、500 字內分號 `<= 1`（否則 `<= max(2.0, 基準×2)`）、`colon_headers == 0`。確認全部通過後定稿。
