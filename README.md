# 🚁 Skylark Monday.com BI Agent

An AI-powered Business Intelligence agent that provides real-time insights from Monday.com boards. Built for founders and executives who need quick, accurate answers about deals, revenue, and business metrics.

[![Live Demo](https://img.shields.io/badge/Live-Demo-blue)](http://localhost:8000/ui)
[![Python](https://img.shields.io/badge/Python-3.11+-green)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.109+-red)](https://fastapi.tiangolo.com/)
[![License](https://img.shields.io/badge/License-MIT-yellow)](LICENSE)

---

## 📋 Table of Contents

- [Overview](#overview)
- [Key Features](#key-features)
- [Architecture](#architecture)
- [Live API Integration](#live-api-integration)
- [Folder Structure](#folder-structure)
- [Setup Instructions](#setup-instructions)
- [Example Queries](#example-queries)
- [Data Validation](#data-validation)
- [Monday.com Boards](#mondaycom-boards)
- [Tech Stack](#tech-stack)

---

## 🎯 Overview

This BI agent solves a critical problem: **founders need instant answers to business questions without manually pulling data, cleaning inconsistencies, and creating ad-hoc analyses.**

Instead of spending hours in spreadsheets, ask natural language questions like:
- "What's our win rate?"
- "Show me Mining sector breakdown"
- "Which clients owe us the most?"

The agent fetches live data from Monday.com, cleans it, calculates KPIs deterministically, and explains results in plain English.

---

## ✨ Key Features

### 1. **Live Monday.com Integration**
- Every query triggers real-time API calls
- No caching or pre-loaded data
- Always shows current business state

### 2. **Intelligent Query Understanding**
- Natural language processing with spelling correction
- Intent classification (pipeline, revenue, sector analysis, etc.)
- Contextual follow-up support

### 3. **Data Resilience**
- Handles missing/null values gracefully
- Normalizes inconsistent formats
- Communicates data quality caveats

### 4. **Visible Action Traces**
- Live progress display: "Fetching Deals Board..." → "Cleaning data..." → "Calculating KPIs..."
- Timestamps for each action
- Shows data fetched count (341 deals, 176 work orders)

### 5. **Chat History Sidebar**
- Persistent chat history (last 20 queries)
- Click any previous query to reuse it
- Stored in browser localStorage

### 6. **Proper Formatting**
- Clean, scannable responses
- Bold text, bullet points, sections
- Indian currency format (₹ Lakhs/Crores)

### 7. **Scope Validation**
- **ONLY answers business data questions**
- Rejects out-of-scope queries:
  - ❌ "Who is the president of India?" → Rejected
  - ❌ "Tell me a joke" → Rejected
  - ✅ "What's our win rate?" → Answered

---

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                         USER QUERY                          │
│              "What's our Mining sector win rate?"           │
└────────────────────────┬────────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────────┐
│                    INTENT ENGINE                            │
│  • Spelling correction (minning → mining)                   │
│  • Intent classification (sector_performance)               │
│  • Out-of-scope detection (rejects non-business queries)    │
└────────────────────────┬────────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────────┐
│                 MONDAY.COM API (LIVE)                       │
│  • Fetch Deals Board (GraphQL)                              │
│  • Fetch Work Orders Board (GraphQL)                        │
│  • Returns raw, messy data                                  │
└────────────────────────┬────────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────────┐
│                  DATA CLEANING LAYER                        │
│  • Remove duplicate headers                                 │
│  • Normalize column names                                   │
│  • Handle missing values                                    │
│  • Convert data types                                       │
│  • Map positional columns to proper names                   │
└────────────────────────┬────────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────────┐
│              DETERMINISTIC BI ENGINE                        │
│  • Calculate win rate: 27 won / (27+42 lost) = 39.1%       │
│  • Sector breakdowns                                        │
│  • Revenue metrics                                          │
│  • Pipeline health                                          │
│  • ALL math done here (LLM never calculates)                │
└────────────────────────┬────────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────────┐
│                    GPT-4o-mini (LLM)                        │
│  • Receives pre-computed KPIs                               │
│  • Explains results in natural language                     │
│  • NEVER does calculations                                  │
│  • Formats response with proper structure                   │
└────────────────────────┬────────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────────┐
│                    FORMATTED RESPONSE                       │
│  Mining Sector Performance:                                 │
│  - Total Deals: 104                                         │
│  - Win Rate: 26.7%                                          │
│  - Pipeline Value: ₹3.01 Cr                                 │
└─────────────────────────────────────────────────────────────┘
```

### Why This Architecture?

1. **Separation of Concerns**: LLM explains, backend calculates
2. **Accuracy**: Deterministic math ensures correct numbers
3. **Transparency**: Live traces show every step
4. **Resilience**: Data cleaning handles real-world messiness

---

## 🔄 Live API Integration

### How It Works

Every query follows this flow:

```python
# 1. User asks question
query = "What's our win rate?"

# 2. Intent classification
intent = classify_intent(query)  # → "win_loss_analysis"

# 3. Live API calls (NO CACHING)
deals = await monday_client.get_flat_items(DEALS_BOARD_ID)
work_orders = await monday_client.get_flat_items(WO_BOARD_ID)

# 4. Runtime data cleaning
cleaned_deals = clean_deals_data(deals)  # 341 deals
cleaned_wos = clean_work_order_data(work_orders)  # 176 WOs

# 5. Deterministic KPI calculation
analyzer = DealsAnalyzer(cleaned_deals)
kpis = analyzer.pipeline_kpis()
# → {"win_rate_pct": 39.1, "won_deals": 27, "dead_deals": 42}

# 6. LLM explanation (using pre-computed numbers)
response = gpt.explain(kpis)
# → "Our win rate is 39.1% (27 won, 42 lost)"
```

### Key Points

- ✅ **Every query = Fresh API call** (no stale data)
- ✅ **Data cleaned at runtime** (handles inconsistencies)
- ✅ **Math done deterministically** (100% accurate)
- ✅ **LLM only explains** (never calculates)

---

## � Folder Structure

```
monday-bi-agent/
├── backend/
│   ├── main.py              # FastAPI server
│   ├── agent.py             # Main BI agent logic
│   ├── monday_client.py     # Monday.com GraphQL client
│   ├── data_cleaning.py     # Runtime data normalization
│   ├── bi_engine.py         # Deterministic KPI calculations
│   ├── intent_engine.py     # Query classification + validation
│   ├── mcp_tools.py         # Tool definitions for LLM
│   └── requirements.txt     # Python dependencies
│
├── frontend/
│   └── index.html           # Web UI with live traces & chat history
│
├── .env                     # API keys (NOT in git)
├── .env.example             # Template for API keys
├── .gitignore               # Excludes .env, __pycache__, etc.
└── README.md                # This file
```

### Key Files Explained

| File | Purpose |
|------|---------|
| `agent.py` | Orchestrates the entire flow: intent → fetch → clean → calculate → explain |
| `bi_engine.py` | Pure Python calculations (win rate, revenue, sectors) - NO LLM |
| `data_cleaning.py` | Handles messy Monday.com data (missing values, wrong formats) |
| `intent_engine.py` | Classifies queries + rejects out-of-scope questions |
| `monday_client.py` | GraphQL API wrapper for Monday.com |
| `main.py` | FastAPI endpoints: `/chat`, `/health`, `/ui` |

---

## 🚀 Setup Instructions

### Prerequisites

- Python 3.11+
- Monday.com account with API key
- OpenAI API key (gpt-4o-mini)

### Step 1: Clone Repository

```bash
git clone <your-repo-url>
cd monday-bi-agent
```

### Step 2: Install Dependencies

```bash
pip install -r backend/requirements.txt
```

### Step 3: Configure Environment

```bash
cp .env.example .env
```

Edit `.env` and add your keys:

```env
MONDAY_API_KEY=your_monday_api_key_here
DEALS_BOARD_ID=5026908296
WO_BOARD_ID=5026908324
OPENAI_API_KEY=your_openai_api_key_here
```

### Step 4: Run Server

```bash
cd backend
python main.py
```

Server starts at: http://localhost:8000

### Step 5: Open UI

Navigate to: http://localhost:8000/ui

---

## 💬 Example Queries

### Pipeline & Deals

```
✅ "What's our total pipeline value?"
✅ "What's our win rate?"
✅ "Which deals are closing this month?"
✅ "Show me stalled deals"
```

### Sector Analysis

```
✅ "Show me Mining sector breakdown"
✅ "Compare Mining vs Renewables"
✅ "Which sector has highest win rate?"
✅ "How is the energy sector performing?"
```

### Revenue & Collections

```
✅ "What is total billed and collected?"
✅ "Which clients owe us the most?"
✅ "How much is pending billing?"
✅ "Show me outstanding receivables"
```

### Execution Status

```
✅ "Execution status breakdown?"
✅ "How many projects are completed?"
✅ "Show me ongoing work orders"
```

### Owner Performance

```
✅ "Show me top performing owners"
✅ "Which BD has most deals?"
✅ "Owner-wise revenue breakdown"
```

### Out-of-Scope (Rejected)

```
❌ "Who is the president of India?"
   → "I'm a specialized BI agent. I can only answer questions about our business data."

❌ "Tell me a joke"
   → "I'm a specialized BI agent. I can only answer questions about our business data."

❌ "What is AI?"
   → "I'm a specialized BI agent. I can only answer questions about our business data."
```

---

## 🛡️ Scope Validation & Data Quality

### Why Validation Matters

Without validation, users could ask anything ("Tell me a joke", "Who is the president?"), wasting API calls and confusing the agent's purpose. Our validation ensures the agent stays focused on business intelligence.

### Multi-Layer Validation System

The agent uses **3 layers of protection** to reject out-of-scope queries:

#### Layer 1: Pattern Matching (Intent Engine)

Fast regex-based detection catches obvious non-business queries before any processing:

```python
OUT_OF_SCOPE_PATTERNS = [
    r"\b(what is|define|explain)\s+(ai|python|programming|machine learning)\b",
    r"\b(who is|biography|history of)\b",
    r"\b(joke|story|poem|riddle|game|song)\b",
    r"\b(weather|news|politics|sports|cricket)\b",
    r"\b(how are you|good morning|hello|hi there)\b",
    r"\b(tell me about|teach me|explain)\s+(?!.*\b(deal|revenue|sector|pipeline)\b)",
]

# Example rejections:
"Who is the president of India?" → OUT_OF_SCOPE
"Tell me a joke" → OUT_OF_SCOPE
"What is AI?" → OUT_OF_SCOPE
"How's the weather?" → OUT_OF_SCOPE
```

**File**: `backend/intent_engine.py`

#### Layer 2: System Prompt (LLM Instructions)

The LLM is explicitly instructed to refuse non-business questions:

```
SCOPE RESTRICTION:
You are a SPECIALIZED Business Intelligence agent for Skylark Drones.

YOU ONLY ANSWER questions about:
✅ Deals, pipeline, sales data
✅ Work orders, project execution
✅ Revenue, billing, collections, receivables
✅ Sector performance (Mining, Renewables, Railways, etc.)
✅ Owner/team performance
✅ Business metrics and KPIs

YOU MUST REFUSE to answer:
❌ General knowledge questions (What is AI? Who is X?)
❌ Personal questions (How are you? Tell me about yourself)
❌ Entertainment (Jokes, stories, poems, games)
❌ Current events (News, weather, politics, sports)
❌ Technical tutorials (How to code? Explain Python)
❌ ANY topic outside business data

If asked out-of-scope question, respond:
"I'm a specialized Business Intelligence agent for Skylark Drones. 
I can only answer questions about our deals, work orders, revenue, 
sectors, and business metrics. Please ask me about our business data."
```

**File**: `backend/agent.py`

#### Layer 3: Early Rejection (No API Calls)

If a query is detected as out-of-scope, the agent returns immediately without making any Monday.com API calls:

```python
async def answer(query: str):
    # Check scope FIRST
    intent = classify_intent(query)
    
    if intent == "out_of_scope":
        return {
            "answer": "I'm a specialized BI agent. Please ask about business data.",
            "intent": "out_of_scope",
            "data_fetched": 0  # No API calls made
        }
    
    # Only fetch data for valid business queries
    deals = await monday_client.get_flat_items(DEALS_BOARD_ID)
    work_orders = await monday_client.get_flat_items(WO_BOARD_ID)
    # ... continue processing
```

**File**: `backend/agent.py`

### Validation Results

| Query Type | Example | Result |
|------------|---------|--------|
| ✅ Business | "What's our win rate?" | Answered with live data |
| ✅ Business | "Show me Mining sector" | Answered with live data |
| ✅ Business | "Which clients owe us?" | Answered with live data |
| ❌ General Knowledge | "Who is the president?" | Rejected (Layer 1) |
| ❌ Entertainment | "Tell me a joke" | Rejected (Layer 1) |
| ❌ Personal | "How are you?" | Rejected (Layer 1) |
| ❌ Technical | "What is AI?" | Rejected (Layer 1) |
| ❌ Current Events | "What's the weather?" | Rejected (Layer 1) |

### Benefits

- ✅ **100% focused** on business intelligence
- ✅ **No wasted API calls** for irrelevant queries
- ✅ **Clear boundaries** for users
- ✅ **Fast rejection** (pattern matching is instant)
- ✅ **Consistent behavior** across all layers

### Data Quality Validation

Beyond scope validation, the agent also validates data quality:

#### Missing Data Handling

```python
# Example: 53.1% of deals have missing values
if pd.isna(value):
    value = 0  # Default to 0 for numeric fields
    
if pd.isna(sector):
    sector = "Unknown"  # Default category
```

#### Format Normalization

```python
# Currency: "₹1,50,000" → 150000.0
# Dates: "2024-03-15" → datetime object
# Sectors: "energy" → "Renewables" (standardized)
```

#### Data Quality Reporting

The agent communicates data issues to users:

```
"Note: 53.1% of deals have missing data. Results are based on available information."
```

**File**: `backend/data_cleaning.py`

---

## 📊 Monday.com Boards

### Deals Board
- **Board ID**: `5026908296`
- **Total Items**: 341 deals
- **Columns**: Deal Name, Owner, Client, Status, Value, Sector, Stage, etc.
- **Link**: [View Deals Board](https://skylarkdrones.monday.com/boards/5026908296)

### Work Orders Board
- **Board ID**: `5026908324`
- **Total Items**: 176 work orders
- **Columns**: Deal Name, Customer, Execution Status, Sector, Billed, Collected, etc.
- **Link**: [View Work Orders Board](https://skylarkdrones.monday.com/boards/5026908324)

### Data Quality

The agent handles real-world data issues:
- ✅ Missing values (53.1% of deals have missing data)
- ✅ Inconsistent formats (dates, currency, text)
- ✅ Duplicate headers
- ✅ Wrong column names (values as headers)

All issues are cleaned at runtime and communicated to users.

---

## 🛠️ Tech Stack

### Backend
- **FastAPI** - Modern Python web framework
- **OpenAI GPT-4o-mini** - Natural language understanding
- **httpx** - Async HTTP client for Monday.com API
- **pandas** - Data manipulation and cleaning
- **python-dotenv** - Environment variable management

### Frontend
- **Vanilla JavaScript** - No frameworks, pure JS
- **HTML5/CSS3** - Modern, responsive UI
- **LocalStorage** - Persistent chat history

### APIs
- **Monday.com GraphQL API** - Live data fetching
- **OpenAI Chat Completions API** - LLM explanations


## 🎯 Assignment Compliance

This project meets all assignment requirements:

✅ **Monday.com Integration (Live)**
- Every query triggers live API calls
- No pre-loading or caching

✅ **Data Resilience**
- Handles missing/null values
- Normalizes inconsistent formats
- Communicates data quality caveats

✅ **Query Understanding**
- Interprets founder-level questions
- Asks clarifying questions when needed
- Supports follow-up context

✅ **Business Intelligence**
- Insights across revenue, pipeline, sectors
- Queries across both boards
- Cross-board analysis

✅ **Agent Action Visibility**
- Live action traces with timestamps
- Shows: "Fetching..." → "Cleaning..." → "Calculating..." → "Generating..."
- Displays data fetched count

---

## 📝 License

MIT License - See LICENSE file for details

---

## 👥 Author

Built for Skylark Drones BI Agent Assignment

---

## 🙏 Acknowledgments

- Monday.com for the excellent GraphQL API
- OpenAI for GPT-4o-mini
- FastAPI for the amazing framework

---

**Ready to explore your business data? Start asking questions!** 🚀
