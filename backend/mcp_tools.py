"""
MCP Tool Definitions for Monday.com BI Agent.
These are the tool schemas passed to Claude via tool_use (MCP-style).
Claude decides WHICH tool(s) to call based on the query — not hardcoded logic.
"""

MONDAY_MCP_TOOLS = [
    {
        "name": "get_pipeline_kpis",
        "description": (
            "Fetch live Deal Funnel board from Monday.com and compute pipeline KPIs. "
            "Returns: total deals, open/won/dead counts, win rate, open pipeline value, "
            "won revenue, avg deal size, high-probability pipeline, weighted revenue forecast, "
            "deals closing soon, and data quality metrics. "
            "Use for: pipeline health, overview, win rate, forecast queries."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "days_window": {
                    "type": "integer",
                    "description": "Days ahead to look for closing deals (default: 30).",
                    "default": 30
                }
            },
            "required": []
        }
    },
    {
        "name": "get_sector_analysis",
        "description": (
            "Fetch deals + work orders for a specific sector from Monday.com boards. "
            "Returns: deal count, win rate, open pipeline, won revenue, WO execution status, "
            "revenue collected, receivables, top open deals for that sector. "
            "Use for: sector-specific queries like 'Mining sector', 'Renewables pipeline', 'Railways performance'."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "sector": {
                    "type": "string",
                    "description": "Sector name to analyse. Examples: Mining, Renewables, Railways, Powerline, Construction, DSP."
                }
            },
            "required": ["sector"]
        }
    },
    {
        "name": "compare_sectors",
        "description": (
            "Compare two sectors side-by-side across deals and work orders. "
            "Returns deal counts, win rates, pipeline values, revenue collected for both sectors. "
            "Use for: 'Mining vs Renewables', 'which sector is performing better', sector comparison queries."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "sector_1": {"type": "string", "description": "First sector to compare."},
                "sector_2": {"type": "string", "description": "Second sector to compare."}
            },
            "required": ["sector_1", "sector_2"]
        }
    },
    {
        "name": "get_revenue_status",
        "description": (
            "Fetch Work Order Tracker board from Monday.com and compute revenue KPIs. "
            "Returns: total contract value, billed amount, collected amount, outstanding receivables, "
            "pending billing (unbilled work), collection rate %, billing rate %, top outstanding clients. "
            "Use for: revenue, billing, collection, receivables, outstanding payment queries."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "include_sector_breakdown": {
                    "type": "boolean",
                    "description": "If true, also return per-sector revenue breakdown.",
                    "default": False
                },
                "top_receivables_n": {
                    "type": "integer",
                    "description": "How many top outstanding receivable WOs to return (default: 10).",
                    "default": 10
                }
            },
            "required": []
        }
    },
    {
        "name": "get_closing_deals",
        "description": (
            "Fetch open deals from Monday.com and find deals closing within a time window. "
            "Returns: overdue deals (past close date), deals closing soon with days remaining, "
            "total value at stake, closure probability breakdown for open deals. "
            "Use for: 'deals closing this month', 'what's due soon', urgency/deadline queries."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "days": {
                    "type": "integer",
                    "description": "Number of days ahead to look for closing deals.",
                    "default": 30
                }
            },
            "required": []
        }
    },
    {
        "name": "get_owner_performance",
        "description": (
            "Fetch deals + work orders from Monday.com and compute per-owner performance. "
            "Returns: deals won, open pipeline, win rate per owner from Deals board; "
            "WO count, contract value, collection rate per owner from Work Orders board. "
            "Use for: 'who is top BD', 'team performance', 'OWNER_003 performance', owner/KAM queries."
        ),
        "input_schema": {
            "type": "object",
            "properties": {},
            "required": []
        }
    },
    {
        "name": "get_deal_funnel",
        "description": (
            "Fetch deals and compute stage-by-stage funnel from Monday.com. "
            "Returns: deal count and value at each stage, funnel conversion rates "
            "(early→late, late→won), stalled deals, stage health labels. "
            "Use for: funnel analysis, stage breakdown, conversion rates, stuck deals queries."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "include_stalled": {
                    "type": "boolean",
                    "description": "If true, include list of stalled/on-hold deals.",
                    "default": True
                }
            },
            "required": []
        }
    },
    {
        "name": "get_cross_board_analysis",
        "description": (
            "Fetch BOTH Monday.com boards and perform end-to-end cross-board analysis. "
            "Joins deals and work orders by deal name to find conversion pipeline. "
            "Returns: deals converted to WOs, sector-level deal-vs-WO comparison, "
            "pipeline vs revenue comparison, full business lifecycle view. "
            "Use for: 'end-to-end analysis', 'deals vs work orders', 'pipeline to revenue', cross-board queries."
        ),
        "input_schema": {
            "type": "object",
            "properties": {},
            "required": []
        }
    },
    {
        "name": "get_forecast",
        "description": (
            "Compute probability-weighted revenue forecast from open deals on Monday.com. "
            "Returns: expected revenue by probability tier (High=80%, Medium=50%, Low=20%), "
            "total weighted forecast, breakdown by sector, top high-confidence deals. "
            "Use for: forecast, expected revenue, probability-weighted pipeline queries."
        ),
        "input_schema": {
            "type": "object",
            "properties": {},
            "required": []
        }
    },
    {
        "name": "get_win_loss_analysis",
        "description": (
            "Fetch deals and compute win/loss breakdown from Monday.com. "
            "Returns: win rate overall, win rate by sector, win rate by owner, "
            "sample of won and lost deals, value won vs lost. "
            "Use for: win rate, loss analysis, 'why are we losing', success rate queries."
        ),
        "input_schema": {
            "type": "object",
            "properties": {},
            "required": []
        }
    },
]
