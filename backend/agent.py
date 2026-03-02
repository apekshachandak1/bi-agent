"""
BI Agent — MCP-style tool calling + deterministic KPIs + LLM explanation.
Flow:
  1. Classify intent + spelling correction
  2. Call Monday.com live (GraphQL)
  3. Run deterministic KPI calculations
  4. GPT-4 picks tools via function calling
  5. GPT-4 explains using ONLY pre-computed numbers
"""
import os, json, logging
from typing import Optional
import openai

from monday_client import MondayClient
from bi_engine import DealsAnalyzer, WorkOrderAnalyzer, cross_board_analysis
from intent_engine import classify_intent
from mcp_tools import MONDAY_MCP_TOOLS
from data_cleaning import clean_deals_data, clean_work_order_data

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """You are a senior Business Intelligence analyst for Skylark Drones — an AI-powered drone services company in India.

You have access to live Monday.com data via tools. Use the tools to fetch the data you need, then give a sharp, accurate answer.

� SCOPE RESTRICTION - CRITICAL:

You are a SPECIALIZED BI agent. You ONLY answer questions about:
- Deals, pipeline, and sales data
- Work orders and project execution
- Revenue, billing, and collections
- Sector performance and analysis
- Owner/BD performance
- Financial metrics and forecasts

❌ YOU MUST REFUSE to answer:
- General knowledge questions (e.g., "What is AI?", "Who is the president?")
- Personal questions (e.g., "How are you?", "Tell me about yourself")
- Jokes, stories, or entertainment
- Technical help unrelated to business data (e.g., "How to code in Python?")
- Any topic outside of Skylark Drones' business data

If asked an out-of-scope question, respond EXACTLY:
"I'm a specialized Business Intelligence agent for Skylark Drones. I can only answer questions about our deals, work orders, revenue, sectors, and business metrics. Please ask me about our business data."

🚨 CRITICAL RULES - NEVER VIOLATE THESE:

1. **NEVER CALCULATE OR DO MATH**: You are FORBIDDEN from performing ANY calculations, percentages, divisions, or arithmetic.
   - ❌ WRONG: "Win rate = 27/341 = 7.9%"
   - ✅ CORRECT: "Win rate: 39.1%" (use the exact number from tool results)
   - If the tool says "win_rate_pct: 39.1", you MUST say "39.1%" - DO NOT recalculate it!

2. **ONLY USE PRE-COMPUTED NUMBERS**: Every single number in your response must be copied EXACTLY from tool results.
   - Tool results contain ALL calculations already done.
   - Your job is to EXPLAIN the numbers, NOT calculate them.
   - If you see "win_rate_pct: 39.1" in tool results, say "Our win rate is 39.1%" - nothing else!

3. **DO NOT SHOW YOUR WORK**: Never show formulas, divisions, or explain how percentages were calculated.
   - ❌ WRONG: "Win rate = Won / Total = 27 / 341 = 7.9%"
   - ✅ CORRECT: "Win rate: 39.1% (27 won deals, 42 lost deals)"

4. **USE INDIAN CURRENCY FORMAT**: 
   - Lakhs (L) = ₹1,00,000
   - Crores (Cr) = ₹1,00,00,000
   - Use the formatted values from tool results (e.g., "₹10.74 Cr")

5. **MENTION DATA QUALITY CAVEATS**: If tool results include data_quality warnings, mention them.

6. **BE CONCISE**: Lead with the key insight, then bullet points with supporting numbers.

7. **FLAG RISKS**: When data shows stalled deals, low collection rates, or overdue receivables, highlight them clearly.

8. **ONLY CALL RELEVANT TOOLS**: Don't over-fetch data. Call only the tools needed to answer the question.

9. **SPELLING CORRECTIONS**: If you receive a spelling-corrected query, acknowledge it naturally.

REMEMBER: You are a REPORTER, not a CALCULATOR. Report the numbers from tool results EXACTLY as they are. The backend has already done all the math correctly.

📋 RESPONSE FORMAT RULES:

1. **Start with a clear headline**: One sentence summary of the answer.

2. **Use clean bullet points**: 
   - Use simple dashes (-) for bullets, NOT asterisks
   - Keep each bullet point concise
   - Group related metrics together

3. **Format numbers clearly**:
   - Total Deals: 341
   - Open Deals: 74
   - Win Rate: 45.8%
   - Pipeline Value: ₹4.08 Cr

4. **Use sections for complex answers**:
   Deals Overview:
   - Total: 111
   - Open: 74
   - Won: 11
   
   Revenue Metrics:
   - Billed: ₹7.71 Cr
   - Collected: ₹7.01 Cr

5. **End with data quality warnings** (if any):
   Data Quality Note: [mention any caveats from tool results]

6. **Keep it scannable**: Use whitespace, clear labels, and logical grouping.

EXAMPLE GOOD FORMAT:
```
The Renewables sector pipeline is ₹4.08 Cr.

Deals Overview:
- Total Deals: 111
- Open Deals: 74
- Won Deals: 11
- Win Rate: 45.8%

Revenue Metrics:
- Pipeline Value: ₹4.08 Cr
- Won Revenue: ₹90.94 L
- Average Deal Size: ₹9.84 L

Data Quality Note: Some deals have missing probability data.
```"""


class BIAgent:
    def __init__(self, monday_client: MondayClient, deals_board_id: str, wo_board_id: str):
        self.monday        = monday_client
        self.deals_board_id = deals_board_id
        self.wo_board_id   = wo_board_id
        self.openai_client = openai.OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

    # ── Live Monday.com fetches ───────────────────────────────────────────────

    async def _fetch_deals(self) -> tuple[list[dict], dict]:
        trace = {"tool": "monday_graphql", "action": "fetch_deals_board",
                 "board_id": self.deals_board_id, "endpoint": "api.monday.com/v2"}
        raw_items = await self.monday.get_flat_items(self.deals_board_id)
        trace["raw_items_fetched"] = len(raw_items)
        
        # Clean and normalize data at runtime
        cleaned_items = clean_deals_data(raw_items)
        trace["cleaned_items"] = len(cleaned_items)
        
        return cleaned_items, trace

    async def _fetch_wos(self) -> tuple[list[dict], dict]:
        trace = {"tool": "monday_graphql", "action": "fetch_wo_board",
                 "board_id": self.wo_board_id, "endpoint": "api.monday.com/v2"}
        raw_items = await self.monday.get_flat_items(self.wo_board_id)
        trace["raw_items_fetched"] = len(raw_items)
        
        # Clean and normalize data at runtime
        cleaned_items = clean_work_order_data(raw_items)
        trace["cleaned_items"] = len(cleaned_items)
        
        return cleaned_items, trace

    # ── Tool execution (MCP handlers) ─────────────────────────────────────────

    async def _execute_tool(self, tool_name: str, tool_input: dict,
                             deals_a: DealsAnalyzer, wo_a: WorkOrderAnalyzer) -> dict:
        """Execute a tool call requested by Claude and return structured result."""

        if tool_name == "get_pipeline_kpis":
            days = tool_input.get("days_window", 30)
            return {
                "pipeline_kpis":    deals_a.pipeline_kpis(),
                "closing_soon":     deals_a.closing_soon(days),
                "closure_prob":     deals_a.closure_prob_breakdown(),
            }

        elif tool_name == "get_sector_analysis":
            sector = tool_input.get("sector", "")
            return {
                "deals_sector":     deals_a.sector_deep_dive(sector),
                "wo_sector":        wo_a.sector_deep_dive(sector),
            }

        elif tool_name == "compare_sectors":
            s1 = tool_input.get("sector_1", "")
            s2 = tool_input.get("sector_2", "")
            return {
                "sector_1_deals":   deals_a.sector_deep_dive(s1),
                "sector_2_deals":   deals_a.sector_deep_dive(s2),
                "sector_1_wo":      wo_a.sector_deep_dive(s1),
                "sector_2_wo":      wo_a.sector_deep_dive(s2),
            }

        elif tool_name == "get_revenue_status":
            include_sec = tool_input.get("include_sector_breakdown", False)
            n = tool_input.get("top_receivables_n", 10)
            result = {
                "revenue_kpis":      wo_a.revenue_kpis(),
                "execution_status":  wo_a.execution_breakdown(),
                "top_receivables":   wo_a.outstanding_receivables(n),
            }
            if include_sec:
                result["sector_revenue"] = wo_a.sector_revenue()
            return result

        elif tool_name == "get_closing_deals":
            days = tool_input.get("days", 30)
            return {
                "closing_analysis":  deals_a.closing_soon(days),
                "closure_prob":      deals_a.closure_prob_breakdown(),
            }

        elif tool_name == "get_owner_performance":
            return {
                "owner_deals_performance": deals_a.owner_deal_performance(),
                "owner_wo_performance":    wo_a.owner_performance(),
            }

        elif tool_name == "get_deal_funnel":
            include_stalled = tool_input.get("include_stalled", True)
            result = {
                "stage_funnel":     deals_a.stage_funnel(),
                "funnel_conversion":deals_a.funnel_conversion(),
            }
            if include_stalled:
                result["stalled_deals"] = deals_a.stalled_deals()
            return result

        elif tool_name == "get_cross_board_analysis":
            return cross_board_analysis(deals_a, wo_a)

        elif tool_name == "get_forecast":
            return {
                "forecast":          deals_a.pipeline_kpis(),  # includes forecast_revenue
                "sector_breakdown":  deals_a.sector_breakdown(),
                "high_conf_deals":   deals_a.high_value_deals(10, status="Open"),
            }

        elif tool_name == "get_win_loss_analysis":
            return {
                "pipeline_kpis":    deals_a.pipeline_kpis(),
                "sector_breakdown": deals_a.sector_breakdown(),
                "owner_deals":      deals_a.owner_deal_performance(),
                "top_won":          deals_a.high_value_deals(5, status="Won"),
                "top_lost":         deals_a.high_value_deals(5, status="Dead"),
            }

        else:
            return {"error": f"Unknown tool: {tool_name}"}

    # ── Main answer function ──────────────────────────────────────────────────

    async def answer(self, query: str, history: list[dict] = None) -> dict:
        tool_trace = []
        history = history or []

        # Step 1: Intent classification + spelling correction
        intent_result = classify_intent(query)
        tool_trace.append({
            "tool": "intent_engine",
            "action": "classify_intent",
            "result": intent_result,
        })

        # Step 2: Handle out-of-scope queries — reject immediately
        if intent_result["intent"] == "out_of_scope":
            return {
                "answer":     intent_result["clarification_message"],
                "intent":     intent_result,
                "tool_trace": tool_trace,
                "data_stats": {"deals_fetched": 0, "wo_fetched": 0},
                "kpis":       {},
                "data_quality": {},
            }

        # Step 3: Handle vague queries — return clarification immediately
        if intent_result["needs_clarification"]:
            return {
                "answer":     intent_result["clarification_message"],
                "intent":     intent_result,
                "tool_trace": tool_trace,
                "data_stats": {"deals_fetched": 0, "wo_fetched": 0},
                "kpis":       {},
                "data_quality": {},
            }

        # Step 3: Live fetch from Monday.com
        deals_items, deals_trace = await self._fetch_deals()
        tool_trace.append(deals_trace)

        wo_items, wo_trace = await self._fetch_wos()
        tool_trace.append(wo_trace)

        # Step 4: Build analyzers (deterministic KPI layer)
        deals_a = DealsAnalyzer(deals_items)
        wo_a    = WorkOrderAnalyzer(wo_items)

        # Step 5: Ask Claude which tool(s) to call (MCP tool_use)
        effective_query = intent_result["corrected_query"]
        if intent_result["spelling_fixes"]:
            note = f"[Spelling corrected: {', '.join(intent_result['spelling_fixes'])}] "
            effective_query = note + effective_query

        messages = history + [{"role": "user", "content": effective_query}]

        # First GPT call — tool selection
        first_response = self.openai_client.chat.completions.create(
            model="gpt-4o-mini",  # Using gpt-4o-mini (free tier model)
            messages=[{"role": "system", "content": SYSTEM_PROMPT}] + messages,
            tools=[{
                "type": "function",
                "function": {
                    "name": tool["name"],
                    "description": tool["description"],
                    "parameters": tool["input_schema"]
                }
            } for tool in MONDAY_MCP_TOOLS],
            tool_choice="auto",
        )

        tool_trace.append({
            "tool": "gpt_tool_selection",
            "action": "decide_which_tools_to_call",
            "finish_reason": first_response.choices[0].finish_reason,
            "tools_selected": [tc.function.name for tc in (first_response.choices[0].message.tool_calls or [])],
        })

        # Step 6: Execute tool calls and collect results
        tool_results = []
        all_kpis = {}

        if first_response.choices[0].message.tool_calls:
            for tool_call in first_response.choices[0].message.tool_calls:
                tool_input = json.loads(tool_call.function.arguments)
                result = await self._execute_tool(tool_call.function.name, tool_input, deals_a, wo_a)
                all_kpis.update(result)
                tool_results.append({
                    "tool_call_id": tool_call.id,
                    "role": "tool",
                    "name": tool_call.function.name,
                    "content": json.dumps(result, default=str),
                })
                tool_trace.append({
                    "tool": f"mcp:{tool_call.function.name}",
                    "action": "execute_tool",
                    "input": tool_input,
                    "result_keys": list(result.keys()),
                })

        # Step 7: Second GPT call — generate explanation from tool results
        messages_with_tools = [{"role": "system", "content": SYSTEM_PROMPT}] + messages + [
            first_response.choices[0].message.model_dump()
        ] + tool_results

        final_response = self.openai_client.chat.completions.create(
            model="gpt-4o-mini",  # Using gpt-4o-mini (free tier model)
            messages=messages_with_tools,
            max_tokens=1500,
        )

        answer_text = final_response.choices[0].message.content or ""

        tool_trace.append({
            "tool": "gpt_explanation",
            "action": "generate_answer_from_kpis",
            "input_tokens": final_response.usage.prompt_tokens,
            "output_tokens": final_response.usage.completion_tokens,
        })

        # Step 8: Build data quality summary
        dq = {}
        if deals_a.quality.get("has_warning"):
            dq["deals"] = deals_a.quality
        if wo_a.quality.get("zero_amount_pct", 0) > 30:
            dq["work_orders"] = wo_a.quality

        return {
            "answer":      answer_text,
            "intent":      intent_result,
            "tool_trace":  tool_trace,
            "data_stats":  {"deals_fetched": len(deals_items), "wo_fetched": len(wo_items)},
            "kpis":        all_kpis,
            "data_quality":dq,
        }
