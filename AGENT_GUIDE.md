# Agent 入門完整指南

> 適合對象：剛開始接觸 LLM Agent 的開發者
> 涵蓋：Agent 架構、核心概念、常見框架、Azure / OpenAI Assistants 實作細節

---

## 目錄

1. [什麼是 Agent？](#1-什麼是-agent)
2. [Agent 的核心架構](#2-agent-的核心架構)
3. [記憶體的種類](#3-記憶體的種類)
4. [Tool / Function Calling 機制](#4-tool--function-calling-機制)
5. [常見 Agent 推理模式](#5-常見-agent-推理模式)
6. [一般 Agent vs OpenAI Assistants API](#6-一般-agent-vs-openai-assistants-api)
7. [OpenAI Assistants — Thread / Run 詳解](#7-openai-assistants--thread--run-詳解)
8. [Azure AI Agent Service](#8-azure-ai-agent-service)
9. [LangChain Agent 生態系](#9-langchain-agent-生態系)
10. [各框架比較速查表](#10-各框架比較速查表)
11. [設計 Agent 的常見陷阱](#11-設計-agent-的常見陷阱)
12. [進階架構：Multi-Agent](#12-進階架構multi-agent)

---

## 1. 什麼是 Agent？

傳統的 LLM 只能「問一次、答一次」，像一個問答機器。
**Agent** 的差異在於它有**自主行動的能力**：

```
傳統 LLM:
  User Input → LLM → Answer

Agent:
  User Goal → LLM (思考) → 決定呼叫工具 → 取得結果 → 再思考 → ... → 最終回答
```

Agent 的三個關鍵特性：

| 特性 | 說明 |
|------|------|
| **自主規劃** | 能把一個大目標拆解成多個步驟 |
| **使用工具** | 能呼叫外部 API、查資料庫、執行程式碼等 |
| **迴圈執行** | 根據工具回傳的結果，決定下一步要做什麼 |

---

## 2. Agent 的核心架構

```
┌─────────────────────────────────────────────────────┐
│                     Agent Loop                      │
│                                                     │
│  ┌──────────┐    ┌──────────┐    ┌──────────────┐  │
│  │  Input   │───▶│   LLM    │───▶│ Tool Calls   │  │
│  │ (目標)   │    │ (大腦)   │    │ (手)         │  │
│  └──────────┘    └──────────┘    └──────┬───────┘  │
│        ▲              ▲                 │           │
│        │              │    工具執行結果  │           │
│        │         ┌────┴──────┐         │           │
│        │         │  Memory   │◀────────┘           │
│        │         │  (記憶)   │                      │
│        │         └───────────┘                      │
│        │                                            │
│   達成目標 or 需要使用者補充資訊 → 結束迴圈          │
└─────────────────────────────────────────────────────┘
```

### 2.1 各元件說明

#### LLM（大腦）
負責理解目標、決定要呼叫哪個工具、解讀工具結果、產生最終回應。
常見選擇：`gpt-4o`、`claude-sonnet-4-6`、`gemini-1.5-pro`

#### Tools（工具 / 手）
Agent 可以執行的動作，例如：
- 搜尋網路
- 讀寫資料庫
- 執行 Python 程式碼
- 呼叫外部 API
- 讀取本地檔案

#### Memory（記憶）
儲存對話歷史、中間結果、長期知識。
詳見 [第 3 節](#3-記憶體的種類)。

#### Planner（規劃器，非必要）
部分 Agent 架構中有獨立的規劃模組，負責把大任務拆解成子任務清單，再依序執行。

---

## 3. 記憶體的種類

Agent 的記憶可分為四種層次：

```
┌────────────────────────────────────────────────────────────┐
│  記憶體層次（由短到長）                                     │
│                                                            │
│  In-Context  →  External Cache  →  Vector DB  →  永久儲存  │
│  （最快）                                        （最持久） │
└────────────────────────────────────────────────────────────┘
```

### 3.1 In-Context Memory（對話視窗內）

最直接的記憶方式，就是把歷史訊息放進 `messages` 陣列傳給 LLM。

```python
messages = [
    {"role": "system", "content": "你是分析助手"},
    {"role": "user", "content": "幫我分析 TY 廠數據"},
    {"role": "assistant", "content": "已載入，共 1842 筆"},
    {"role": "user", "content": "yield_pct 的分佈如何？"},  # ← 新訊息
]
```

**限制**：受 context window 大小限制（如 128K tokens），對話過長時需截斷。

---

### 3.2 Short-Term / Session Memory

在單次對話 session 中用變數儲存狀態（如目前載入的廠區、DataFrame）。
這就是 `agent/main.py` 中 `_current_df`、`_current_factory` 的做法。

**特點**：程式結束後消失，不跨 session。

---

### 3.3 Long-Term Memory（向量資料庫）

把重要資訊轉成 embedding 向量儲存，下次對話時透過語意搜尋取回相關記憶。

```
存入：  "TY 廠良率與爐溫偏差的相關係數為 -0.61"  →  embed  →  存進 VectorDB
取出：  新對話問到 "TY 廠良率"  →  搜尋語意相似的記憶  →  注入 context
```

常用工具：`Chroma`、`Pinecone`、`FAISS`、`Azure AI Search`

---

### 3.4 External Storage（結構化外部儲存）

直接讀寫資料庫、檔案系統、Redis 等。
本專案的 `analyses/*.md` 就是一種簡易的外部長期記憶。

---

## 4. Tool / Function Calling 機制

### 4.1 基本流程

```
1. 開發者定義 Tool 的 JSON Schema（名稱、參數、描述）
2. 把 Tools 清單連同使用者訊息一起送給 LLM
3. LLM 回傳 tool_use / function_call 請求（不直接執行）
4. 開發者程式碼執行工具，取得結果
5. 把結果以 tool_result 的形式回傳給 LLM
6. LLM 根據結果繼續思考或給出最終回答
```

### 4.2 Tool 定義範例（Anthropic 格式）

```python
{
    "name": "analyze_correlation",
    "description": "計算兩個數值欄位之間的相關係數",
    "input_schema": {
        "type": "object",
        "properties": {
            "col_a": {"type": "string", "description": "第一個欄位名稱"},
            "col_b": {"type": "string", "description": "第二個欄位名稱"},
            "method": {
                "type": "string",
                "enum": ["pearson", "spearman", "kendall"],
                "description": "相關係數計算方法"
            }
        },
        "required": ["col_a", "col_b"]
    }
}
```

### 4.3 OpenAI 格式（Function Calling）

```python
{
    "type": "function",
    "function": {
        "name": "analyze_correlation",
        "description": "計算兩個數值欄位之間的相關係數",
        "parameters": {
            "type": "object",
            "properties": {
                "col_a": {"type": "string"},
                "col_b": {"type": "string"},
                "method": {"type": "string", "enum": ["pearson", "spearman"]}
            },
            "required": ["col_a", "col_b"]
        }
    }
}
```

> **重要**：描述 (`description`) 寫得越清楚，LLM 越能在正確的時機呼叫正確的工具。
> 把它想成給 LLM 看的「工具說明書」。

---

## 5. 常見 Agent 推理模式

### 5.1 ReAct（Reasoning + Acting）

目前最主流的 Agent 模式，LLM 反覆執行「思考 → 行動 → 觀察」：

```
Thought:  我需要先載入 TY 廠的數據
Action:   load_factory_data(factory_code="TY")
Observation: 載入成功，共 1842 筆，欄位有 yield_pct, furnace_dev...

Thought:  使用者問的是相關性，我應該用 analyze_correlation
Action:   analyze_correlation(col_a="yield_pct", col_b="furnace_dev")
Observation: r=-0.61, p<0.001

Thought:  結果出來了，我可以生成散點圖並回答使用者
Action:   plot_scatter(col_a="yield_pct", col_b="furnace_dev")
Observation: 圖片已儲存至 outputs/scatter_...png

Final Answer: TY 廠的良率與爐溫偏差呈中度負相關（r=−0.61），...
```

---

### 5.2 Plan-and-Execute

先整體規劃，再逐步執行。適合任務複雜度高、步驟數多的情境。

```
Plan:
  Step 1: 載入 TY 廠數據
  Step 2: 分析所有欄位的相關性矩陣
  Step 3: 找出相關係數 > 0.5 的欄位對
  Step 4: 為每個高相關欄位對畫散點圖

Execute:
  → 執行 Step 1...
  → 執行 Step 2...
  → (若 Step 3 失敗，可重新規劃)
```

**優點**：更有條理，不容易在中途迷失方向
**缺點**：規劃一旦錯誤，後續步驟都受影響

---

### 5.3 Reflexion（反思模式）

執行完成後，讓 LLM 反思結果是否正確，若有問題則重試。

```
執行 → 觀察結果 → 自我評估（這個結果合理嗎？） → 若不合理 → 修正後重試
```

適合對正確性要求高的任務（如程式碼生成、數值計算）。

---

## 6. 一般 Agent vs OpenAI Assistants API

這是兩種截然不同的實作方式，初學者最容易混淆。

### 6.1 一般自製 Agent（Manual Agentic Loop）

你自己寫 while 迴圈，管理 `messages` 陣列，手動執行工具。

```python
# 本專案 main.py 的做法
while True:
    response = client.messages.create(model=..., messages=conversation, tools=TOOLS)

    if response.stop_reason == "tool_use":
        # 手動執行工具，把結果塞回 messages
        conversation.append({"role": "assistant", "content": response.content})
        conversation.append({"role": "user", "content": tool_results})
    else:
        break  # 任務完成
```

**優點**：
- 完全掌控每一步
- 可以用任何 LLM（OpenAI、Anthropic、Azure、本地模型）
- 方便 debug

**缺點**：
- 需要自己管理對話狀態
- 需要自己實作工具執行邏輯
- 跨 session 的記憶需要自己實作

---

### 6.2 OpenAI Assistants API

OpenAI 提供的「託管式 Agent」，由 OpenAI 的伺服器幫你管理對話狀態。

**核心概念：**

```
Assistant  →  定義 Agent 的角色、工具、模型（一次設定，重複使用）
Thread     →  一段對話的容器（像一個聊天室）
Message    →  Thread 中的單條訊息
Run        →  「讓 Assistant 在此 Thread 中執行一次」的動作
```

**流程：**
```
1. 建立 Assistant（只需一次）
2. 建立 Thread（每次新對話）
3. 在 Thread 中加入 Message
4. 建立 Run（觸發 LLM 推理）
5. 輪詢 Run 狀態，若需要工具 → 執行 → 提交結果
6. Run 完成 → 從 Thread 讀取最新 Message
```

---

## 7. OpenAI Assistants — Thread / Run 詳解

### 7.1 Thread 是什麼？

Thread 是一段對話的「持久化容器」，儲存在 OpenAI 的伺服器上。

```python
import openai
client = openai.OpenAI()

# 建立 Thread（類似「開一個聊天室」）
thread = client.beta.threads.create()
print(thread.id)  # thread_abc123

# 下次對話可以直接用同一個 thread_id 繼續
# → 不需要自己維護 messages 陣列！
```

**Thread 的特性：**
- 對話歷史由 OpenAI 伺服器保存，不受 context window 限制
- 超過 context window 時，OpenAI 自動幫你做摘要截斷
- 可以無限期保留（除非主動刪除）

---

### 7.2 Run 是什麼？

Run 是「啟動一次推理」的動作，有自己的生命週期：

```
created → queued → in_progress → requires_action（需要工具）
                                       ↓
                              submit_tool_outputs
                                       ↓
                       completed / failed / expired / cancelled
```

```python
# 在 Thread 中加入使用者訊息
client.beta.threads.messages.create(
    thread_id=thread.id,
    role="user",
    content="TY 廠的良率分佈如何？"
)

# 建立 Run（讓 Assistant 開始思考）
run = client.beta.threads.runs.create(
    thread_id=thread.id,
    assistant_id="asst_xyz"
)

# 輪詢狀態
import time
while run.status in ("queued", "in_progress"):
    time.sleep(1)
    run = client.beta.threads.runs.retrieve(thread_id=thread.id, run_id=run.id)

# 若需要工具
if run.status == "requires_action":
    tool_calls = run.required_action.submit_tool_outputs.tool_calls
    outputs = []
    for tc in tool_calls:
        result = execute_tool(tc.function.name, json.loads(tc.function.arguments))
        outputs.append({"tool_call_id": tc.id, "output": result})

    # 提交工具結果
    run = client.beta.threads.runs.submit_tool_outputs(
        thread_id=thread.id,
        run_id=run.id,
        tool_outputs=outputs
    )
```

---

### 7.3 Assistant 的內建工具

| 工具名稱 | 功能 |
|----------|------|
| `code_interpreter` | 在沙箱中執行 Python，可畫圖、分析數據 |
| `file_search` | 搜尋上傳的文件（PDF、TXT 等），自動做 RAG |
| 自訂 `function` | 呼叫你自己定義的工具（同 function calling） |

---

### 7.4 自製 Agent vs Assistants API 比較

| 面向 | 自製 Agent | Assistants API |
|------|-----------|----------------|
| 對話狀態管理 | 自己維護 | OpenAI 伺服器管理 |
| 跨 session 記憶 | 需自行實作 | Thread 自動保存 |
| 支援的 LLM | 任意 | 僅 OpenAI 模型 |
| Context 截斷 | 自己處理 | 自動摘要 |
| 內建工具 | 無 | code_interpreter、file_search |
| 除錯難度 | 容易（程式碼透明） | 較難（黑箱） |
| 成本控制 | 精確 | 較難預測（背景操作） |
| 適合情境 | 需要靈活性或使用非 OpenAI 模型 | 快速建立 prototype |

---

## 8. Azure AI Agent Service

Azure 提供了兩種主要的 Agent 建構方式：

### 8.1 Azure OpenAI Assistants API

與 OpenAI Assistants API 幾乎相同，但部署在 Azure 上。
適合企業有資料主權、合規需求（如不能把資料送到 OpenAI 美國伺服器）。

```python
from openai import AzureOpenAI

client = AzureOpenAI(
    azure_endpoint="https://<your-resource>.openai.azure.com",
    api_key="<your-azure-key>",
    api_version="2024-05-01-preview"
)

# 之後的用法與 OpenAI Assistants 完全相同
assistant = client.beta.assistants.create(
    name="工廠分析助手",
    model="gpt-4o",  # 此處填 Azure 部署名稱
    tools=[{"type": "code_interpreter"}]
)
```

---

### 8.2 Azure AI Foundry Agent Service

Azure 推出的新一代 Agent 平台（2024 年底 GA），整合了更多企業功能：

```
Azure AI Foundry Agent
├── 支援模型：GPT-4o、GPT-4o mini（更多模型陸續加入）
├── 內建工具：
│   ├── Bing Search（網路搜尋）
│   ├── Azure AI Search（企業知識庫搜尋）
│   ├── Code Interpreter
│   ├── File Search
│   └── Azure Functions（呼叫自訂邏輯）
├── 安全性：Azure RBAC、VNet、Private Endpoint
└── 監控：Azure Monitor、Application Insights 整合
```

```python
from azure.ai.projects import AIProjectClient
from azure.identity import DefaultAzureCredential

client = AIProjectClient.from_connection_string(
    credential=DefaultAzureCredential(),
    conn_str="<your-connection-string>"
)

# 建立 Agent
agent = client.agents.create_agent(
    model="gpt-4o",
    name="工廠分析助手",
    instructions="你是一個工廠數據分析專家",
    tools=[{"type": "code_interpreter"}]
)

# 後續使用方式與 OpenAI Assistants 相同（Thread / Run 概念）
thread = client.agents.create_thread()
```

---

### 8.3 Azure vs OpenAI 選擇建議

| 需求 | 建議 |
|------|------|
| 快速 prototype | OpenAI Assistants API |
| 企業合規、資料在台灣/亞洲 | Azure OpenAI |
| 需要 Bing Search、Azure Search 整合 | Azure AI Foundry |
| 需要搭配 Azure Functions / Logic Apps | Azure AI Foundry |
| 需要使用非 OpenAI 模型 | 自製 Agent（本專案架構） |

---

## 9. LangChain Agent 生態系

LangChain 是目前最流行的 Agent 框架，提供大量預建元件。

### 9.1 LangChain 核心元件

```
LangChain
├── LLMs / Chat Models      → 封裝各家 LLM API
├── Prompts                 → 提示詞模板管理
├── Chains                  → 將多個步驟串連成流水線
├── Agents                  → 自主決策 + 工具呼叫
├── Tools                   → 預建工具庫
├── Memory                  → 多種記憶體實作
├── Retrievers / VectorDB   → RAG 相關
└── Callbacks               → 監控、logging
```

---

### 9.2 LangChain 常用的 Agent 類型

#### `create_tool_calling_agent`（最推薦，現代寫法）

```python
from langchain.agents import create_tool_calling_agent, AgentExecutor
from langchain_core.prompts import ChatPromptTemplate

prompt = ChatPromptTemplate.from_messages([
    ("system", "你是工廠數據分析助手"),
    ("placeholder", "{chat_history}"),
    ("human", "{input}"),
    ("placeholder", "{agent_scratchpad}"),  # ← 放工具呼叫過程
])

agent = create_tool_calling_agent(llm, tools, prompt)
executor = AgentExecutor(agent=agent, tools=tools, verbose=True)

result = executor.invoke({"input": "TY 廠良率分佈如何？"})
```

#### `create_react_agent`（ReAct 模式）

```python
from langchain.agents import create_react_agent
# 使用 ReAct 格式的 prompt（Thought/Action/Observation）
agent = create_react_agent(llm, tools, react_prompt)
```

---

### 9.3 LangChain Memory 實作

```python
from langchain.memory import ConversationBufferMemory        # 完整歷史
from langchain.memory import ConversationSummaryMemory       # 自動摘要
from langchain.memory import ConversationBufferWindowMemory  # 只保留最近 K 輪
from langchain.memory import VectorStoreRetrieverMemory      # 向量資料庫記憶
```

```python
# 最常用：ConversationBufferWindowMemory
memory = ConversationBufferWindowMemory(
    k=5,  # 保留最近 5 輪對話
    memory_key="chat_history",
    return_messages=True
)
```

---

### 9.4 LangChain 常用 Tools

```python
from langchain_community.tools import DuckDuckGoSearchRun    # 網路搜尋
from langchain_community.tools import WikipediaQueryRun      # 維基百科
from langchain_experimental.tools import PythonREPLTool      # 執行 Python
from langchain_community.tools.sql_database.tool import (
    QuerySQLDataBaseTool,                                     # 查詢 SQL
    ListSQLDatabaseTool,
)
```

**自訂 Tool（推薦用 `@tool` 裝飾器）：**

```python
from langchain.tools import tool

@tool
def analyze_correlation(col_a: str, col_b: str) -> str:
    """計算兩個欄位之間的 Pearson 相關係數。"""
    # 你的分析邏輯
    return f"相關係數 r = ..."
```

---

### 9.5 LangGraph（新一代推薦）

LangGraph 是 LangChain 推出的圖形化 Agent 框架，適合複雜的多步驟、多 Agent 任務。

```
傳統 Chain:  A → B → C → D（線性）

LangGraph:   可以有條件分支、迴圈、多 Agent 協作（圖形）
             A → B → (條件判斷) → C 或 D
                        ↑___迴圈___↓
```

```python
from langgraph.graph import StateGraph, END

# 定義狀態
class AgentState(TypedDict):
    messages: list
    current_factory: str

# 建立圖形
graph = StateGraph(AgentState)
graph.add_node("agent", call_llm)
graph.add_node("tools", execute_tools)
graph.add_conditional_edges("agent", should_continue, {
    "continue": "tools",
    "end": END
})
graph.add_edge("tools", "agent")
```

---

## 10. 各框架比較速查表

| 面向 | 自製 Agent | LangChain | LangGraph | OpenAI Assistants | Azure AI Foundry |
|------|-----------|-----------|-----------|-------------------|-----------------|
| 學習曲線 | 中 | 中 | 高 | 低 | 低 |
| 靈活性 | 最高 | 高 | 高 | 低 | 低 |
| 支援多家 LLM | ✅ | ✅ | ✅ | ❌ (僅 OpenAI) | ❌ (限 Azure) |
| 對話狀態管理 | 手動 | 半自動 | 半自動 | 全自動 (Thread) | 全自動 (Thread) |
| 內建 RAG | ❌ | ✅ | ✅ | ✅ (file_search) | ✅ (AI Search) |
| 內建程式碼執行 | ❌ | ✅ (REPL) | ✅ | ✅ (沙箱) | ✅ (沙箱) |
| 企業合規支援 | 自行處理 | 自行處理 | 自行處理 | 有限 | ✅ |
| 監控 / Tracing | 需整合 | LangSmith | LangSmith | OpenAI Dashboard | Azure Monitor |
| 適合情境 | 學習理解原理 | 快速開發 | 複雜流程 | 簡單 prototype | 企業生產環境 |

---

## 11. 設計 Agent 的常見陷阱

### 陷阱 1：工具描述寫得太模糊

```python
# ❌ 不好
{"name": "analyze", "description": "分析資料"}

# ✅ 好
{"name": "analyze_correlation",
 "description": "計算兩個數值欄位之間的線性相關係數（Pearson）。"
                "適用於探索兩個連續變數是否有線性關係。"
                "注意：兩個欄位都必須是數值型別。"}
```

---

### 陷阱 2：沒有限制 Agent 的最大迭代次數

```python
# ❌ 無限迴圈風險
while True:
    response = call_llm()
    ...

# ✅ 設定最大步驟
MAX_STEPS = 15
for step in range(MAX_STEPS):
    response = call_llm()
    if is_done(response):
        break
else:
    return "已達最大步驟數，任務未完成。"
```

---

### 陷阱 3：工具錯誤沒有好好處理

Agent 在工具出錯時，如果只收到空字串或 exception traceback，可能會陷入困惑或無限重試。

```python
# ✅ 回傳結構化的錯誤訊息
try:
    result = execute_tool(name, inputs)
except ValueError as e:
    result = f"工具執行失敗：{e}。請檢查參數是否正確。"
except Exception as e:
    result = f"發生未預期的錯誤：{type(e).__name__}: {e}"
```

---

### 陷阱 4：System Prompt 沒有給夠背景資訊

```python
# ❌ 不好
system = "你是分析助手"

# ✅ 好
system = """你是工廠數據分析助手。
可用廠區代碼：TY（桃園廠）、GL（高雄廠）
分析前必須先呼叫 load_factory_data 載入數據。
欄位說明請呼叫 describe_columns 確認後再進行分析。
圖表會儲存到 outputs/ 目錄，分析完成後請告知檔案路徑。"""
```

---

### 陷阱 5：對話歷史無限增長

長時間對話後，context 會撐爆 token 上限。

```python
# 簡易對策：只保留最近 N 輪
def trim_messages(messages, max_turns=10):
    system = [m for m in messages if m["role"] == "system"]
    others = [m for m in messages if m["role"] != "system"]
    return system + others[-(max_turns * 2):]  # 每輪 = user + assistant
```

---

## 12. 進階架構：Multi-Agent

當任務太複雜，單一 Agent 難以勝任時，可以設計多個 Agent 協作。

### 常見模式

#### Orchestrator + Workers

```
             ┌─────────────────────┐
             │   Orchestrator      │ ← 負責規劃、分配任務
             │   (主 Agent)        │
             └──────┬──────────────┘
                    │ 分配子任務
        ┌───────────┼───────────┐
        ▼           ▼           ▼
   ┌─────────┐ ┌─────────┐ ┌─────────┐
   │ 資料    │ │ 分析    │ │ 報告    │
   │ Agent   │ │ Agent   │ │ Agent   │
   └─────────┘ └─────────┘ └─────────┘
```

#### Critic + Executor（自我審查）

```
Executor Agent → 產生結果 → Critic Agent → 審查是否正確
                                  ↓
                           若不通過 → 回饋給 Executor 重做
                           若通過 → 輸出最終結果
```

---

### 本專案的擴充方向

```
未來可以將 main.py 拆成：

DataAgent     → 負責 load_factory_data, describe_columns
AnalysisAgent → 負責 analyze_correlation, analyze_distribution
VizAgent      → 負責所有 plot_* 工具
MemoryAgent   → 負責 list/load previous analyses

由 OrchestratorAgent 統一接收使用者需求並協調上述 Agent
```

---

## 附錄：快速參考

### 常用 Python SDK

```bash
pip install anthropic          # Anthropic / Claude
pip install openai             # OpenAI / Azure OpenAI
pip install langchain          # LangChain 核心
pip install langchain-openai   # LangChain × OpenAI
pip install langgraph          # LangGraph
pip install azure-ai-projects  # Azure AI Foundry
```

### 環境變數設定

```bash
export ANTHROPIC_API_KEY=sk-ant-...
export OPENAI_API_KEY=sk-...
export AZURE_OPENAI_ENDPOINT=https://<resource>.openai.azure.com
export AZURE_OPENAI_API_KEY=...
```

### 決策流程圖：我該用哪種方式？

```
需要使用非 OpenAI 模型？
├── Yes → 自製 Agent 或 LangChain
└── No
    ├── 企業合規 / 資料主權要求？
    │   ├── Yes → Azure OpenAI 或 Azure AI Foundry
    │   └── No
    │       ├── 任務流程複雜（多分支/迴圈）？
    │       │   ├── Yes → LangGraph
    │       │   └── No
    │       │       ├── 需要 code_interpreter 或 file_search？
    │       │       │   ├── Yes → OpenAI Assistants API
    │       │       │   └── No → 自製 Agent 或 LangChain
```
