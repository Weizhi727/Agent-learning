# 工廠數據分析 Agent

一個基於 Claude AI 的互動式數據分析助手，支援從 CSV / TXT / Excel 檔案載入各廠區生產數據，並透過自然語言進行統計分析與圖表生成。

---

## 功能特色

- **多格式資料載入**：支援 `.csv`、`.txt`、`.xlsx`、`.xls`
- **廠區快速切換**：透過 `TY`、`GL` 等代碼一鍵載入對應資料
- **統計分析**：相關性分析（Pearson / Spearman / Kendall）、分佈分析（偏態、峰態、離群值）
- **圖表生成**：散點圖、直方圖、箱型圖、相關性熱力圖、時間序列圖
- **歷史記憶**：自動讀取 `analyses/` 中的歷史分析 Markdown，作為 Agent 的背景知識

---

## 專案結構

```
Agent-learning/
├── agent/
│   ├── data_loader.py      # 資料載入（CSV / TXT / Excel）
│   ├── analyzer.py         # 統計分析工具
│   ├── visualizer.py       # 圖表生成工具
│   ├── memory.py           # 歷史分析記憶載入
│   └── main.py             # Agent 主程式入口
├── config/
│   └── db_config.txt       # 廠區與資料檔路徑對應設定
├── analyses/
│   ├── ANALYSIS_FORMAT.md  # 歷史分析 Markdown 格式規範
│   └── *.md                # 你記錄的各次分析結果
├── data/                   # 放置原始資料檔案
├── outputs/                # 自動生成的圖表輸出
└── requirements.txt
```

---

## 快速開始

### 1. 安裝依賴

```bash
pip install -r requirements.txt
```

### 2. 設定廠區資料來源

編輯 `config/db_config.txt`，每行一個廠區：

```
TY  data/TY_production.xlsx
GL  data/GL_production.csv
```

支援相對路徑（相對於專案根目錄）或絕對路徑。

### 3. 啟動 Agent

```bash
# 直接啟動，手動輸入廠區
python -m agent.main

# 指定廠區自動載入
python -m agent.main --factory TY
```

---

## 使用範例

```
You: 載入 TY 廠的數據
→ 顯示欄位清單、資料筆數、各欄位統計概要

You: 欄位 yield_pct 和 furnace_dev 有什麼相關性？
→ 計算 Pearson 相關係數，輸出散點圖（含趨勢線）

You: 幫我看 yield_pct 的分佈情況
→ 輸出偏態、峰態、離群值數量，生成直方圖 + KDE 曲線

You: 畫一張所有數值欄位的相關性熱力圖
→ 輸出 outputs/heatmap_TY_pearson.png

You: 我之前有沒有分析過 TY 廠的良率問題？
→ 自動搜尋 analyses/ 目錄並摘要過去的分析結論
```

---

## 歷史分析 Markdown 格式

將分析結果儲存在 `analyses/` 目錄下，Agent 會在啟動時自動讀取並作為背景知識。

### 命名規則

```
<廠區代碼>_<主題>_<YYYYMM>.md

範例：
  TY_yield_202401.md
  GL_temperature_correlation_202312.md
```

### 檔案格式

```markdown
---
factory: TY
date: 2024-01-15
dataset: TY_production_2024Q1.xlsx
analyst: 分析者姓名
tags: yield, temperature, correlation
---

# 分析標題

## Context
說明這次分析的背景與目的。

## Dataset Info
- **Factory**: TY
- **Time Range**: 2024-01-01 ~ 2024-03-31
- **Key Columns**:
  - `yield_pct`: 批次良率百分比（0–100）
  - `furnace_dev`: 爐溫偏差（實際 − 目標，°C）

## Findings

### 發現一：標題
- **Type**: Correlation / Distribution / Trend / Anomaly
- **Columns involved**: `col_A`, `col_B`
- **Method**: Pearson
- **Result**: r = −0.61, p < 0.001
- **Interpretation**: 用白話說明這個數字代表什麼意義。
- **Visualisation**: `outputs/scatter_yield_pct_vs_furnace_dev_TY.png`

## Conclusions
- 條列式的結論與可執行建議

## Recommended Next Steps
- [x] 已完成的後續工作
- [ ] 尚未完成、值得繼續調查的項目

## Notes / Caveats
- 資料品質問題、感測器異常、分析限制等注意事項
```

> 完整格式說明請參考 [`analyses/ANALYSIS_FORMAT.md`](analyses/ANALYSIS_FORMAT.md)
> 範例檔案請參考 [`analyses/TY_yield_example_202401.md`](analyses/TY_yield_example_202401.md)

### Agent 如何使用這些檔案

| 機制 | 說明 |
|------|------|
| **自動載入** | 啟動時依廠區讀取所有對應的 `.md`，注入 system prompt |
| **避免重複** | 看到 `[x]` 已完成的項目，不會重複計算 |
| **主動建議** | 讀取 `Recommended Next Steps` 中 `[ ]` 的項目，主動提出 |
| **欄位對應** | 利用 `Key Columns` 的說明，將自然語言對應到正確欄位名稱 |
| **比較基準** | 記錄的數值結果（如 r = −0.61）可與新數據比較趨勢 |

---

## Agent 可用工具一覽

| 工具 | 功能 |
|------|------|
| `load_factory_data` | 載入指定廠區資料 |
| `describe_columns` | 顯示欄位清單與基本統計 |
| `analyze_correlation` | 計算兩欄位相關係數 |
| `analyze_distribution` | 單欄位分佈分析 |
| `plot_scatter` | 散點圖（含趨勢線） |
| `plot_histogram` | 直方圖 + KDE |
| `plot_boxplot` | 箱型圖（可分組） |
| `plot_heatmap` | 相關性熱力圖 |
| `list_previous_analyses` | 列出歷史分析檔案 |
| `load_previous_analysis` | 載入指定歷史分析內容 |

---

## 環境需求

- Python 3.11+
- `ANTHROPIC_API_KEY` 環境變數（需有 Claude API 存取權限）

```bash
export ANTHROPIC_API_KEY=sk-ant-...
```
