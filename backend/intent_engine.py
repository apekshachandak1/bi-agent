"""
Intent Engine — Classifies user queries into structured intents.
Uses regex patterns + fuzzy spelling correction (no external deps needed).
Returns: intent, sector, timeframe, confidence, clarification_needed
"""
import re
from typing import Optional
from bi_engine import normalize_sector, SECTOR_MAP

# ── Spelling correction (simple distance-based, no external libs) ─────────────

KNOWN_WORDS = [
    "revenue","pipeline","sector","mining","energy","renewables","railways","powerline",
    "construction","deals","billing","collection","receivables","outstanding","invoice",
    "funnel","stage","conversion","win","rate","forecast","probability","closing","owner",
    "performance","analysis","breakdown","compare","stalled","overdue","product","cross",
    "board","summary","overview","health","status","team","best","top","largest","high",
    "value","deals","work","orders","executed","completion","pending","billed","collected",
    # NEW WORDS ADDED
    "client","customer","account","velocity","speed","duration","risk","danger","threat",
    "growth","trend","momentum","target","goal","quota","quality","confidence","execution",
    "delivery","progress","milestone","cash","flow","liquidity","payment","bottleneck",
    "blocker","obstacle","age","recent","fresh","stale","competitive","competitor","market",
    "benchmark","leakage","drop","funnel","convert","tracking","kpi","metric","achieving",
]

def _edit_distance(a: str, b: str) -> int:
    m, n = len(a), len(b)
    dp = list(range(n + 1))
    for i in range(1, m + 1):
        prev = dp[0]
        dp[0] = i
        for j in range(1, n + 1):
            temp = dp[j]
            dp[j] = prev if a[i-1] == b[j-1] else 1 + min(prev, dp[j], dp[j-1])
            prev = temp
    return dp[n]

def correct_spelling(query: str) -> tuple[str, list[str]]:
    """Fix common typos. Returns (corrected_query, list_of_corrections)."""
    words = query.split()
    corrected, fixes = [], []
    for word in words:
        clean = re.sub(r'[^a-zA-Z]', '', word.lower())
        if len(clean) < 4 or clean in KNOWN_WORDS:
            corrected.append(word)
            continue
        best_word, best_dist = word, 3  # max edit distance to trigger correction
        for known in KNOWN_WORDS:
            if abs(len(clean) - len(known)) > 3: continue
            d = _edit_distance(clean, known)
            if d < best_dist:
                best_dist = d
                best_word = known
        if best_word != word:
            fixes.append(f"'{word}' → '{best_word}'")
            corrected.append(best_word)
        else:
            corrected.append(word)
    return " ".join(corrected), fixes


# ── Intent patterns ───────────────────────────────────────────────────────────

INTENT_RULES = [
    # intent_name, patterns, priority
    ("revenue_analysis",    [r"\b(revenue|billing|billed|invoice|collect|collection|collected|cash)\b"], 10),
    ("receivables_analysis",[r"\b(receivable|outstanding|owe|unpaid|pending.collection|ar\b)\b"], 11),
    ("pipeline_health",     [r"\b(pipeline|funnel|stage|stages|stuck|conversion|qualified)\b",
                              r"how.*(deal|pipeline|funnel)",r"deal.*(stage|status|health)"], 8),
    ("sector_performance",  [r"\b(mining|energy|renewables?|solar|railways?|powerline|construction|dsp|aviation|manufacturing|security|surveillance)\b",
                              r"(sector|industry|segment|vertical).*(perform|analys|breakdown|status|how)"], 9),
    ("sector_comparison",   [r"(compare|vs\.?|versus|against).*\b(sector|mining|energy|renewables?|railways?|powerline)\b",
                              r"\b(mining|energy|renewables?|railways?)\b.*\b(vs\.?|versus|compare|against)\b",
                              r"which.*sector.*(best|better|top|worst|highest|more)"], 12),
    ("win_loss_analysis",   [r"\b(win.?rate|won|loss|lost|dead|churn|why.*lost)\b",
                              r"success.?rate",r"conversion.?rate",r"closed.*deal"], 9),
    ("closing_soon",        [r"\b(closing|closure|close)\b.{0,20}\b(soon|this|next|\d+\s*day|week|month|quarter)\b",
                              r"\b(deadline|due|expir|urgent)\b",r"when.*close"], 10),
    ("owner_performance",   [r"\b(owner|bd|kam|team|person|rep|manager)\b",
                              r"(owner|bd|kam|team).{0,10}(perform|top|best|who)",
                              r"who.*(bring|clos|manag|handle)"], 8),
    ("top_deals",           [r"\b(top|biggest|largest|highest|major|key|strategic)\b.{0,15}\b(deal|account|client|opportunity)\b",
                              r"high.?value.{0,10}deal",r"largest.*deal",r"biggest.*deal"], 9),
    ("cross_board_analysis",[r"\b(both|across|correlat|end.to.end|end to end)\b",
                              r"deal.{0,10}work.?order",r"pipeline.{0,10}revenue",
                              r"won.{0,10}executed",r"compare.*board"], 11),
    ("forecast",            [r"\b(forecast|predict|expect|project)\b",
                              r"probability.{0,10}(weight|pipeline|revenue)",
                              r"expected.{0,10}(revenue|close|income)",
                              r"likely.{0,10}close",r"weighted.*pipeline"], 10),
    ("stalled_deals",       [r"\b(stall|stuck|hold|paused|inactive|dormant|no.?progress|not.moving)\b"], 9),
    ("product_analysis",    [r"\b(product|service|offering|spectra|platform|hardware|software)\b",
                              r"what.*(selling|performing|winning)",r"best.*product"], 8),
    ("summary_overview",    [r"\b(overview|summary|snapshot|overall|general|health|status|report|how.*doing|where.*stand)\b",
                              r"business.*status",r"give.*picture",r"what.*look like"], 7),
    
    # NEW INTENTS ADDED BELOW
    ("client_analysis",     [r"\b(client|customer|account|company).*(analys|breakdown|list|top|major)\b",
                              r"which.*(client|customer|account)",r"show.*client",r"customer.*base"], 9),
    ("deal_velocity",       [r"\b(velocity|speed|fast|slow|time.to.close|cycle.time|duration)\b",
                              r"how.*(long|quick|fast).*close",r"average.*time",r"deal.*duration"], 9),
    ("risk_analysis",       [r"\b(risk|danger|threat|concern|problem|issue|warning|alert)\b",
                              r"what.*(risk|wrong|concern)",r"potential.*problem",r"at.risk"], 10),
    ("growth_trends",       [r"\b(growth|trend|growing|increasing|decreasing|momentum|trajectory)\b",
                              r"(month.over.month|mom|yoy|year.over.year)",
                              r"compare.*(last|previous).*(month|quarter|year)"], 9),
    ("target_tracking",     [r"\b(target|goal|quota|objective|kpi|metric)\b",
                              r"are.we.*(meeting|hitting|achieving)",r"on.track",r"behind.*target"], 10),
    ("deal_quality",        [r"\b(quality|probability|confidence|likelihood|chance)\b",
                              r"high.*(probability|confidence|quality)",r"deal.*quality"], 8),
    ("execution_analysis",  [r"\b(execution|delivery|completion|progress|milestone)\b",
                              r"project.*(status|progress|completion)",r"work.order.*(status|progress)"], 9),
    ("cash_flow",           [r"\b(cash.?flow|liquidity|working.capital|payment|payout)\b",
                              r"when.*(paid|receive|collect)",r"payment.*schedule"], 10),
    ("bottleneck_analysis", [r"\b(bottleneck|blocker|obstacle|impediment|constraint)\b",
                              r"what.*(blocking|slowing|preventing)",r"why.*stuck"], 9),
    ("deal_age",            [r"\b(age|old|new|recent|fresh|stale)\b.{0,10}\b(deal|pipeline)\b",
                              r"how.long.*(pipeline|open)",r"oldest.*deal"], 8),
    ("conversion_funnel",   [r"\b(conversion|convert|funnel|drop.?off|leakage)\b",
                              r"stage.to.stage",r"funnel.*(analysis|breakdown)"], 9),
    ("competitive_analysis",[r"\b(competitor|competition|competitive|market.share|benchmark)\b",
                              r"compare.*(market|industry)",r"how.do.we.*(compare|stack)"], 8),
]

# ── Timeframe detection ───────────────────────────────────────────────────────

TIMEFRAME_PATTERNS = [
    (r"\bthis week\b", "this_week", 7),
    (r"\bthis month\b", "this_month", 30),
    (r"\bnext month\b", "next_month", 60),
    (r"\bthis quarter\b|q[1-4]\b", "this_quarter", 90),
    (r"\bnext quarter\b", "next_quarter", 120),
    (r"\bthis year\b|fy\s*\d{2}", "this_year", 365),
    (r"\b(\d+)\s*days?\b", "custom_days", None),
    (r"\b30\s*days?\b", "30_days", 30),
    (r"\b60\s*days?\b", "60_days", 60),
    (r"\b90\s*days?\b", "90_days", 90),
]

def detect_timeframe(query: str) -> tuple[str, int]:
    ql = query.lower()
    for pattern, label, days in TIMEFRAME_PATTERNS:
        m = re.search(pattern, ql)
        if m:
            if days is None:  # custom days like "45 days"
                try:
                    days = int(m.group(1))
                except Exception:
                    days = 30
            return label, days
    return "default", 30


# ── Vague query detection ─────────────────────────────────────────────────────

VAGUE_PATTERNS = [
    r"^how are we\b",
    r"^how('s| is) (it|everything|things|business)\b",
    r"^what('s| is) (up|going on|happening|new)\b",
    r"^give me (something|anything|info)\b",
    r"^status\s*$",
    r"^update\s*$",
    r"^tell me (something|anything)\b",
    r"^what.*doing\s*\??$",
]

# ── Out-of-scope detection ────────────────────────────────────────────────────

OUT_OF_SCOPE_PATTERNS = [
    # General knowledge
    r"\b(what is|define|explain|tell me about)\s+(ai|artificial intelligence|machine learning|python|javascript|programming)\b",
    r"\b(who is|who was|biography|history of)\b",
    r"\b(capital of|president of|prime minister|government)\b",
    
    # Personal/casual
    r"^(hi|hello|hey|good morning|good evening)\s*$",
    r"^(how are you|what's up|wassup)\b",
    r"^(thank you|thanks|bye|goodbye)\s*$",
    
    # Entertainment
    r"\b(joke|story|poem|song|game|play)\b",
    r"tell me (a joke|something funny|a story)",
    
    # Technical help (non-business)
    r"\b(how to code|how to program|write code|debug|syntax error)\b",
    r"\b(install|setup|configure|download)\s+(python|node|npm|software)\b",
    
    # Math/homework
    r"^(solve|calculate|compute)\s+\d+",
    r"\b(homework|assignment|exam|test)\b",
    
    # Weather/news
    r"\b(weather|temperature|forecast|rain|sunny)\b",
    r"\b(news|current events|politics|sports)\b",
]

OUT_OF_SCOPE_MESSAGE = "I'm a specialized Business Intelligence agent for Skylark Drones. I can only answer questions about our deals, work orders, revenue, sectors, and business metrics. Please ask me about our business data."

def is_out_of_scope(query: str) -> bool:
    """Check if query is outside business data scope"""
    ql = query.strip().lower()
    for pattern in OUT_OF_SCOPE_PATTERNS:
        if re.search(pattern, ql):
            return True
    return False

CLARIFICATION_OPTIONS = "Would you like to see:\n• Pipeline health & deal stages\n• Revenue & collection status\n• Sector performance breakdown\n• Deals closing soon"

def is_vague(query: str) -> bool:
    ql = query.strip().lower()
    for pattern in VAGUE_PATTERNS:
        if re.search(pattern, ql):
            return True
    return False


# ── Main classify function ────────────────────────────────────────────────────

def classify_intent(query: str) -> dict:
    """
    Returns:
    {
        "original_query": str,
        "corrected_query": str,
        "spelling_fixes": list,
        "intent": str,
        "sector": str | None,
        "timeframe_label": str,
        "days_window": int,
        "confidence": float,
        "needs_clarification": bool,
        "clarification_message": str | None,
        "all_intents": list,
    }
    """
    corrected, fixes = correct_spelling(query)
    ql = corrected.lower()

    # Check out-of-scope FIRST
    if is_out_of_scope(query):
        return {
            "original_query": query,
            "corrected_query": corrected,
            "spelling_fixes": fixes,
            "intent": "out_of_scope",
            "sector": None,
            "timeframe_label": "default",
            "days_window": 30,
            "confidence": 1.0,
            "needs_clarification": False,
            "clarification_message": OUT_OF_SCOPE_MESSAGE,
            "all_intents": [],
        }

    # Check vague
    if is_vague(query):
        return {
            "original_query": query,
            "corrected_query": corrected,
            "spelling_fixes": fixes,
            "intent": "clarification_needed",
            "sector": None,
            "timeframe_label": "default",
            "days_window": 30,
            "confidence": 1.0,
            "needs_clarification": True,
            "clarification_message": CLARIFICATION_OPTIONS,
            "all_intents": [],
        }

    # Score each intent
    scores = {}
    for intent_name, patterns, priority in INTENT_RULES:
        score = 0
        for pattern in patterns:
            if re.search(pattern, ql):
                score += priority
        if score > 0:
            scores[intent_name] = score

    if not scores:
        scores["summary_overview"] = 7  # fallback

    # Sort by score
    sorted_intents = sorted(scores.items(), key=lambda x: x[1], reverse=True)
    top_intent = sorted_intents[0][0]
    top_score  = sorted_intents[0][1]
    max_possible = 12
    confidence = min(round(top_score / max_possible, 2), 1.0)

    # Detect sector
    sector = None
    for alias, canonical in SECTOR_MAP.items():
        if re.search(r'\b' + re.escape(alias) + r'\b', ql):
            sector = canonical
            break

    # Detect timeframe
    timeframe_label, days_window = detect_timeframe(corrected)

    return {
        "original_query":     query,
        "corrected_query":    corrected,
        "spelling_fixes":     fixes,
        "intent":             top_intent,
        "sector":             sector,
        "timeframe_label":    timeframe_label,
        "days_window":        days_window,
        "confidence":         confidence,
        "needs_clarification":False,
        "clarification_message": None,
        "all_intents":        [i for i, _ in sorted_intents[:3]],
    }
