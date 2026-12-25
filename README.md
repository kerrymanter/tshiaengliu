# 清流話風（tshiaengliu）

將本倉庫 `raw/` 目錄中的唐代與六朝名篇（中古口語公牘、駢散兼行、四六駢文、六朝駢論）凝練為可執行的風格指南，並結合 `allusions/`《初學記》分門事對典故庫，賦予 LLM agent 與 chatbot 分層得體的**對話語言**與**默認產物語言**。

## 核心特點

- **按需載入、低上下文開銷**：日常對話預設讀入 `prebuilt/風格DNA.md` 與 5 篇李德裕密狀，切換至駢散長論、四六駢文或六朝駢論時才延遲載入對應範文與典故分片。
- **對話與產物語言一致**：除非用戶額外指定其他語言或格式，生成的報告、總結與說明皆沿用當前語體。
- **四六文必核典故**：依 `allusions/INDEX.md` 按主題取分片 CSV 或執行 `scripts/check_skill.py --allusion` 核對出處原文，全篇以純粹漢語成文。
- **只取文字，不取思維**：實務與論辨語體中，程式碼、命令、路徑、錯誤碼與技術事實原樣保留；四六駢文與六朝駢論則以典雅漢語傳達真實事功。

## 快速上手

### 1. 安裝即用

- **Coding Agent（核心三體＋擴充語體按需載入）**：

```bash
npx skills add kerrymanter/tshiaengliu
```

安裝後直接喚起 `tshiaengliu`（或讓 agent 閱讀 `SKILL.md`）即可開始對話：

```text
請啟用 tshiaengliu 技能與我對話。
```

- **Gemini Web App（網頁端四體：口語公牘、四六禮辭、四六論事、六朝駢論）**：直接自本倉庫 [GitHub Releases](https://github.com/kerrymanter/tshiaengliu/releases/latest) 下載最新的 `tshiaengliu-web-*.zip` 上傳為技能，或本機執行下方 `--pack-web` 一鍵打包（僅收實操精選範文與潔淨典故分片，符合網頁端檔案數上限）。

### 2. 自檢、測試、打包與重新蒸餾（可選，需 Python 3.10+）

執行內置自檢腳本與單元測試，驗證倉庫路徑、語料索引字數、典故表、黃金範例句律與網頁端打包產物：

```bash
python3 scripts/check_skill.py                                      # 驗證 prebuilt/ 完整性、索引字數、原例逐字比對與範例句律
python3 -m unittest discover -s tests -v                            # 執行腳本確定性單元測試
python3 scripts/check_skill.py --pack-web dist/tshiaengliu-web.zip  # 一鍵打包四體網頁端 Gemini Web App 技能 zip
python3 scripts/check_skill.py --stats                              # 輸出 raw/ 四體客觀句律、去引語高頻詞、邊界篇與範文候選
python3 scripts/check_skill.py --target distilled                   # 驗證重蒸餾產物 distilled/
python3 scripts/check_skill.py --allusion 規矩 --limit 10           # 檢索《初學記》潔淨事對與完整出處（供四六駢文）
python3 scripts/check_skill.py --style sample.txt                   # 檢測任意輸出樣本的短句、長句比與分號節奏
```

若調整了 `raw/` 語料，可依 [`references/redestillation.md`](references/redestillation.md) 重新蒸餾並輸出至 `distilled/`（存在時自動優先於 `prebuilt/`）：

```text
請閱讀 SKILL.md 與 references/redestillation.md，對 raw/ 語料重新蒸餾並輸出至 distilled/。
```

## 內置語料與分層語體

`raw/` 收錄五組共 270 篇純文本 Markdown 文獻（四體計量 269 篇，另 1 篇史傳附錄不計入統計）：

| 目錄 | 篇數 | 代表體裁與語體特徵 | 對應對話場合 |
| - | - | - | - |
| `raw/李德裕/` | 136 | 97 篇中古口語公牘密狀為主（另有駢散奏議、四六表狀及 1 篇史傳附錄） | **日常預設**：問答、匯報、排障、分派 |
| `raw/陸贄/` | 56 | 中唐政論奏議，駢散兼行、善設問駁難（另有 2 篇簡切實務狀歸口語公牘） | Coding Agent 深度分析、架構論證、利弊權衡 |
| `raw/崔致遠/` | 36 | 晚唐四六表狀，兼有賀慶禮辭與時務論事 | 四六禮辭；擴充四六論事陳情 |
| `raw/李商隱/` | 28 | 晚唐四六表狀，對仗精工、用典極密 | 四六禮辭；擴充四六諫論陳情 |
| `raw/文選/` | 14 | 六朝表文（四六／駢散）與 3 篇六朝駢論 | 四六禮辭；六朝駢論（哲理思辨） |

## 內置典故庫（`allusions/`）

- `allusions/INDEX.md` 與 34 個主題分片 CSV（`allusions/01_天象日月.csv` 至 `allusions/34_鳥部鱗介.csv`）：收錄《初學記》3,567 組去重清洗後事對（`allusion,source_text1,source_text2`），便於按主題直接讀取或由 `scripts/check_skill.py --allusion` 過濾互見參照後跨片檢索。

## 目錄結構

```text
tshiaengliu/
├── SKILL.md                          # Coding Agent 薄入口（按需載入、回錨與使職命名）
├── README.md                         # 本說明文檔
├── LICENSE
├── CONTRIBUTING.md
├── .github/workflows/
│   └── release-web-skill.yml         # 合併至 main 後自動跑校驗、單元測試並發布四體 Web App zip
├── agents/
│   └── openai.yaml                   # Agent 介面設定
├── references/
│   └── redestillation.md             # 維護者專用重新蒸餾步驟與核對表
├── evals/
│   └── evals.json                    # 正／負向觸發與行為評測集
├── tests/
│   └── test_check_skill.py           # scripts/check_skill.py 確定性單元測試
├── prebuilt/
│   ├── 風格DNA.md                    # 核心總指南（含目錄、句法核與現代工程範例）
│   ├── 擴充語體.md                    # 擴充指南（四六論事陳情、第四語體六朝駢論）
│   └── _meta/
│       └── corpus_index.json         # 全庫 270 篇四體離線分類索引（供重蒸餾使用）
├── raw/                              # 270 篇唐與六朝純文本語料
│   ├── 崔致遠/
│   ├── 文選/
│   ├── 李商隱/
│   ├── 李德裕/
│   └── 陸贄/
├── allusions/
│   ├── INDEX.md                      # 《初學記》34 門主題分片目錄（3,567 組）
│   └── 01_天象日月.csv … 34_鳥部鱗介.csv
├── scripts/
│   ├── check_skill.py                # 倉庫自檢、四體統計、典故檢索、句律檢測與 Web 打包入口
│   └── pack_web.py                   # 網頁端四體技能 ZIP 打包模組
└── docs/
    ├── release-checklist.md
    └── usage-boundaries.md
```

## 授權協議

本項目採用 [GNU Affero General Public License v3.0 or later](LICENSE)（`AGPL-3.0-or-later`）授權，你可依自由軟體基金會發布的 GNU Affero 通用公共許可證第 3 版或（由你選擇的）任何更新版本之條款重新分發與修改本項目。`raw/` 與 `allusions/` 所收錄古籍文本均屬公有領域文獻。
