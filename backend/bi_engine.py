"""
BI Engine - Deterministic KPI calculations only.
LLM never computes numbers. This layer does ALL math.
"""
import re, math, logging
from typing import Optional
from datetime import datetime, date
from collections import defaultdict

logger = logging.getLogger(__name__)

# ── Helpers ──────────────────────────────────────────────────────────────────

def safe_float(val, default=0.0) -> float:
    if val is None or str(val).strip() in ("", "Unknown", "nan", "None", "NaN"):
        return default
    try:
        r = float(re.sub(r"[₹,\s]", "", str(val)))
        return r if math.isfinite(r) else default
    except Exception:
        return default

def safe_str(val, default="Unknown") -> str:
    s = str(val).strip() if val is not None else ""
    return s if s not in ("", "nan", "None", "NaN") else default

def safe_date(val) -> Optional[date]:
    if not val or str(val).strip() in ("", "Unknown", "nan"):
        return None
    for fmt in ["%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y"]:
        try:
            return datetime.strptime(str(val)[:10], fmt).date()
        except Exception:
            pass
    return None

def fmt(amount: float) -> str:
    if amount >= 1e7:   return f"₹{amount/1e7:.2f} Cr"
    elif amount >= 1e5: return f"₹{amount/1e5:.2f} L"
    else:               return f"₹{amount:,.0f}"

SECTOR_MAP = {
    "mining":"Mining","coal":"Mining",
    "energy":"Renewables","renewable":"Renewables","renewables":"Renewables","solar":"Renewables","wind":"Renewables",
    "railway":"Railways","railways":"Railways","rail":"Railways","metro":"Railways",
    "powerline":"Powerline","power line":"Powerline","transmission":"Powerline",
    "construction":"Construction","infra":"Construction",
    "dsp":"DSP","digital sky":"DSP",
    "tender":"Tender",
    "aviation":"Aviation","airport":"Aviation",
    "manufacturing":"Manufacturing",
    "security":"Security and Surveillance","surveillance":"Security and Surveillance",
    "others":"Others",
}

def normalize_sector(s: str) -> str:
    if not s or str(s).strip() in ("","Unknown","nan"): return "Unknown"
    sl = s.strip().lower()
    for k, v in SECTOR_MAP.items():
        if k in sl: return v
    return s.strip().title()

def normalize_status(s: str) -> str:
    if not s: return "Unknown"
    sl = s.strip().lower()
    for k,v in [("won","Won"),("project won","Won"),("dead","Dead"),("lost","Dead"),
                ("not relevant","Dead"),("open","Open"),("active","Open"),
                ("on hold","On Hold"),("hold","On Hold")]:
        if k in sl: return v
    return s.strip().title()

STAGE_ORDER = [
    "A. Lead Generated","B. Sales Qualified Leads","C. Demo Done",
    "D. Feasibility","E. Proposal/Commercials Sent","F. Negotiations",
    "G. Project Won","H. Work Order Received","I. POC",
    "J. Invoice sent","K. Amount Accrued","L. Project Lost",
    "M. Projects On Hold","N. Not relevant at the moment",
    "O. Not Relevant at all","Project Completed",
]
STAGE_HEALTH = {
    "A. Lead Generated":"early","B. Sales Qualified Leads":"early",
    "C. Demo Done":"mid","D. Feasibility":"mid",
    "E. Proposal/Commercials Sent":"late","F. Negotiations":"late",
    "G. Project Won":"won","H. Work Order Received":"won",
    "I. POC":"mid","J. Invoice sent":"won","K. Amount Accrued":"won",
    "L. Project Lost":"lost","M. Projects On Hold":"stalled",
    "N. Not relevant at the moment":"lost","O. Not Relevant at all":"lost",
    "Project Completed":"won",
}

# ── Deals Analyzer ────────────────────────────────────────────────────────────

class DealsAnalyzer:
    def __init__(self, items: list[dict]):
        self.deals = self._parse(items)
        self.quality = self._quality()

    def _parse(self, items):
        out = []
        for item in items:
            try:
                out.append({
                    "id":           safe_str(item.get("id")),
                    "name":         safe_str(item.get("deal_name") or item.get("name"), "Unnamed"),
                    "owner":        safe_str(item.get("owner_code") or item.get("Owner code")),
                    "client":       safe_str(item.get("client_code") or item.get("Client Code")),
                    "status":       normalize_status(safe_str(item.get("deal_status") or item.get("Deal Status"))),
                    "closure_prob": safe_str(item.get("closure_probability") or item.get("Closure Probability"), "Unknown"),
                    "value":        safe_float(item.get("deal_value") or item.get("Masked Deal value")),
                    "tentative_close": safe_str(item.get("tentative_close_date") or item.get("Tentative Close Date")),
                    "close_actual": safe_str(item.get("close_date_actual") or item.get("Close Date (A)")),
                    "stage":        safe_str(item.get("deal_stage") or item.get("Deal Stage")),
                    "product":      safe_str(item.get("product") or item.get("Product deal")),
                    "sector":       normalize_sector(safe_str(item.get("sector") or item.get("Sector/service"))),
                    "created":      safe_str(item.get("created_date") or item.get("Created Date")),
                    "stage_health": STAGE_HEALTH.get(safe_str(item.get("deal_stage") or item.get("Deal Stage")), "unknown"),
                })
            except Exception as e:
                logger.warning(f"Deal parse error: {e}")
        return out

    def _quality(self):
        total = len(self.deals)
        if not total: return {}
        miss_val   = sum(1 for d in self.deals if d["value"] == 0) / total
        miss_prob  = sum(1 for d in self.deals if d["closure_prob"] == "Unknown") / total
        miss_close = sum(1 for d in self.deals if d["tentative_close"] == "Unknown" and d["close_actual"] == "Unknown") / total
        return {
            "total": total,
            "missing_value_pct":      round(miss_val * 100, 1),
            "missing_prob_pct":       round(miss_prob * 100, 1),
            "missing_close_date_pct": round(miss_close * 100, 1),
            "has_warning":            miss_val > 0.3 or miss_prob > 0.3,
        }

    # ── KPIs ─────────────────────────────────────────────────────────────────

    def pipeline_kpis(self) -> dict:
        open_d  = [d for d in self.deals if d["status"] == "Open"]
        won_d   = [d for d in self.deals if d["status"] == "Won"]
        dead_d  = [d for d in self.deals if d["status"] == "Dead"]
        hold_d  = [d for d in self.deals if d["status"] == "On Hold"]
        valued  = [d for d in self.deals if d["value"] > 0]
        closed  = len(won_d) + len(dead_d)

        high_prob = [d for d in open_d if d["closure_prob"] == "High"]
        med_prob  = [d for d in open_d if d["closure_prob"] == "Medium"]
        stalled   = [d for d in self.deals if d["stage_health"] == "stalled"]

        open_val = sum(d["value"] for d in open_d)
        won_val  = sum(d["value"] for d in won_d)
        dead_val = sum(d["value"] for d in dead_d)
        avg_val  = sum(d["value"] for d in valued) / max(len(valued), 1)

        # Probability-weighted forecast
        weights = {"High":0.80,"Medium":0.50,"Low":0.20,"Unknown":0.30}
        forecast = sum(d["value"] * weights.get(d["closure_prob"], 0.30) for d in open_d)

        return {
            "total_deals":          len(self.deals),
            "open_deals":           len(open_d),
            "won_deals":            len(won_d),
            "dead_deals":           len(dead_d),
            "on_hold_deals":        len(hold_d),
            "stalled_deals":        len(stalled),
            "win_rate_pct":         round(len(won_d) / max(closed, 1) * 100, 1),
            "open_pipeline":        open_val,
            "open_pipeline_fmt":    fmt(open_val),
            "won_revenue":          won_val,
            "won_revenue_fmt":      fmt(won_val),
            "dead_value_lost":      dead_val,
            "dead_value_lost_fmt":  fmt(dead_val),
            "avg_deal_value_fmt":   fmt(avg_val),
            "high_prob_count":      len(high_prob),
            "high_prob_value_fmt":  fmt(sum(d["value"] for d in high_prob)),
            "med_prob_count":       len(med_prob),
            "forecast_revenue":     forecast,
            "forecast_revenue_fmt": fmt(forecast),
            "data_quality":         self.quality,
        }

    def sector_breakdown(self) -> list[dict]:
        sec = defaultdict(lambda: {"count":0,"value":0,"won":0,"open":0,"dead":0})
        for d in self.deals:
            s = d["sector"]
            sec[s]["count"] += 1
            sec[s]["value"] += d["value"]
            if d["status"] in ("Won","Open","Dead"):
                sec[s][d["status"].lower()] += 1
        result = []
        for sector, data in sec.items():
            closed = data["won"] + data["dead"]
            result.append({
                "sector":        sector,
                "total_deals":   data["count"],
                "total_value_fmt": fmt(data["value"]),
                "total_value":   data["value"],
                "won":           data["won"],
                "open":          data["open"],
                "dead":          data["dead"],
                "win_rate_pct":  round(data["won"] / max(closed, 1) * 100, 1),
            })
        return sorted(result, key=lambda x: x["total_value"], reverse=True)

    def stage_funnel(self) -> list[dict]:
        sd = defaultdict(lambda: {"count":0,"value":0})
        for d in self.deals:
            sd[d["stage"]]["count"] += 1
            sd[d["stage"]]["value"] += d["value"]
        result = []
        for stage, data in sd.items():
            result.append({
                "stage":      stage,
                "count":      data["count"],
                "value_fmt":  fmt(data["value"]),
                "health":     STAGE_HEALTH.get(stage, "unknown"),
            })
        def sort_key(x):
            try: return STAGE_ORDER.index(x["stage"])
            except: return 999
        return sorted(result, key=sort_key)

    def funnel_conversion(self) -> dict:
        counts = defaultdict(int)
        for d in self.deals:
            counts[d["stage_health"]] += 1
        total = len(self.deals)
        early = counts["early"]
        late  = counts["late"]
        won   = counts["won"]
        lost  = counts["lost"]
        return {
            "early_stage_count":  early,
            "mid_stage_count":    counts["mid"],
            "late_stage_count":   late,
            "won_count":          won,
            "lost_count":         lost,
            "stalled_count":      counts["stalled"],
            "early_to_late_conv": round(late / max(early, 1) * 100, 1),
            "late_to_win_conv":   round(won / max(late + won + lost, 1) * 100, 1),
            "overall_win_rate":   round(won / max(total, 1) * 100, 1),
        }

    def closing_soon(self, days: int = 30) -> dict:
        today = date.today()
        overdue, soon = [], []
        for d in self.deals:
            if d["status"] != "Open": continue
            dt = safe_date(d["tentative_close"]) or safe_date(d["close_actual"])
            if not dt: continue
            delta = (dt - today).days
            entry = {**d, "days_to_close": delta, "close_date": str(dt), "value_fmt": fmt(d["value"])}
            if delta < 0: overdue.append(entry)
            elif delta <= days: soon.append(entry)
        return {
            "window_days":     days,
            "overdue":         sorted(overdue, key=lambda x: x["days_to_close"]),
            "closing_soon":    sorted(soon, key=lambda x: x["days_to_close"]),
            "overdue_count":   len(overdue),
            "soon_count":      len(soon),
            "overdue_value":   fmt(sum(d["value"] for d in overdue)),
            "soon_value":      fmt(sum(d["value"] for d in soon)),
        }

    def closure_prob_breakdown(self) -> dict:
        out = defaultdict(lambda: {"count":0,"value":0,"samples":[]})
        for d in self.deals:
            if d["status"] != "Open": continue
            p = d["closure_prob"]
            out[p]["count"] += 1
            out[p]["value"] += d["value"]
            if len(out[p]["samples"]) < 3:
                out[p]["samples"].append({"name":d["name"],"sector":d["sector"],"value_fmt":fmt(d["value"])})
        return {k: {"count":v["count"],"value_fmt":fmt(v["value"]),"samples":v["samples"]} for k,v in out.items()}

    def owner_deal_performance(self) -> list[dict]:
        perf = defaultdict(lambda: {"won":0,"open":0,"dead":0,"won_val":0,"open_val":0,"sectors":set()})
        for d in self.deals:
            o = d["owner"]
            s = d["status"].lower()
            if s in ("won","open","dead"):
                perf[o][s] += 1
            if d["status"] == "Won":   perf[o]["won_val"] += d["value"]
            elif d["status"] == "Open": perf[o]["open_val"] += d["value"]
            perf[o]["sectors"].add(d["sector"])
        result = []
        for owner, data in perf.items():
            closed = data["won"] + data["dead"]
            result.append({
                "owner":           owner,
                "won":             data["won"],
                "open":            data["open"],
                "dead":            data["dead"],
                "win_rate_pct":    round(data["won"] / max(closed, 1) * 100, 1),
                "won_revenue_fmt": fmt(data["won_val"]),
                "open_pipeline_fmt": fmt(data["open_val"]),
                "sectors":         list(data["sectors"] - {"Unknown"}),
            })
        return sorted(result, key=lambda x: x["won"], reverse=True)

    def high_value_deals(self, n=10, status=None) -> list[dict]:
        deals = self.deals if not status else [d for d in self.deals if d["status"].lower() == status.lower()]
        top = sorted([d for d in deals if d["value"] > 0], key=lambda x: x["value"], reverse=True)[:n]
        return [{**d, "value_fmt": fmt(d["value"])} for d in top]

    def stalled_deals(self) -> list[dict]:
        return [{**d, "value_fmt": fmt(d["value"])} for d in self.deals
                if d["stage_health"] == "stalled" or d["status"] == "On Hold"]

    def product_performance(self) -> list[dict]:
        prod = defaultdict(lambda: {"count":0,"value":0,"won":0})
        for d in self.deals:
            p = d["product"]
            if p == "Unknown": continue
            prod[p]["count"] += 1
            prod[p]["value"] += d["value"]
            if d["status"] == "Won": prod[p]["won"] += 1
        result = []
        for product, data in prod.items():
            result.append({
                "product":      product,
                "total_deals":  data["count"],
                "won_deals":    data["won"],
                "total_value_fmt": fmt(data["value"]),
                "win_rate_pct": round(data["won"] / max(data["count"], 1) * 100, 1),
            })
        return sorted(result, key=lambda x: x["total_deals"], reverse=True)

    def sector_deep_dive(self, sector: str) -> dict:
        norm = normalize_sector(sector)
        deals = [d for d in self.deals if d["sector"] == norm]
        if not deals:
            return {"error": f"No deals found for sector '{norm}'", "sector": norm}
        open_d  = [d for d in deals if d["status"] == "Open"]
        won_d   = [d for d in deals if d["status"] == "Won"]
        dead_d  = [d for d in deals if d["status"] == "Dead"]
        stage_dist = defaultdict(int)
        for d in deals: stage_dist[d["stage"]] += 1
        return {
            "sector":           norm,
            "total_deals":      len(deals),
            "open":             len(open_d),
            "won":              len(won_d),
            "dead":             len(dead_d),
            "win_rate_pct":     round(len(won_d) / max(len(won_d)+len(dead_d), 1) * 100, 1),
            "open_pipeline_fmt":fmt(sum(d["value"] for d in open_d)),
            "won_revenue_fmt":  fmt(sum(d["value"] for d in won_d)),
            "avg_deal_fmt":     fmt(sum(d["value"] for d in deals) / max(len(deals), 1)),
            "top_open_deals":   sorted(open_d, key=lambda x: x["value"], reverse=True)[:5],
            "stage_distribution": dict(stage_dist),
            "high_prob_open":   [d for d in open_d if d["closure_prob"] == "High"],
        }

    def filter_by_sector(self, sector: str) -> list[dict]:
        norm = normalize_sector(sector)
        return [d for d in self.deals if d["sector"] == norm]

    def compare_sectors(self, s1: str, s2: str) -> dict:
        n1, n2 = normalize_sector(s1), normalize_sector(s2)
        d1 = self.sector_deep_dive(s1)
        d2 = self.sector_deep_dive(s2)
        return {"sector_1": d1, "sector_2": d2,
                "comparison_note": f"Comparing {n1} vs {n2}"}


# ── Work Order Analyzer ───────────────────────────────────────────────────────

class WorkOrderAnalyzer:
    def __init__(self, items: list[dict]):
        self.wos = self._parse(items)
        self.quality = self._quality()

    def _parse(self, items):
        out = []
        for item in items:
            try:
                out.append({
                    "id":               safe_str(item.get("id")),
                    "name":             safe_str(item.get("deal_name") or item.get("Deal name masked") or item.get("name"), "Unnamed"),
                    "customer":         safe_str(item.get("customer_code") or item.get("Customer Name Code")),
                    "serial":           safe_str(item.get("serial_no") or item.get("Serial #")),
                    "nature":           safe_str(item.get("nature_of_work") or item.get("Nature of Work")),
                    "execution_status": safe_str(item.get("execution_status") or item.get("Execution Status")),
                    "delivery_date":    safe_str(item.get("delivery_date") or item.get("Data Delivery Date")),
                    "po_date":          safe_str(item.get("po_date") or item.get("Date of PO/LOI")),
                    "start_date":       safe_str(item.get("start_date") or item.get("Probable Start Date")),
                    "end_date":         safe_str(item.get("end_date") or item.get("Probable End Date")),
                    "owner":            safe_str(item.get("owner_code") or item.get("BD/KAM Personnel code")),
                    "sector":           normalize_sector(safe_str(item.get("sector") or item.get("Sector"))),
                    "type_of_work":     safe_str(item.get("type_of_work") or item.get("Type of Work")),
                    "amount_excl":      safe_float(item.get("amount_excl_gst") or item.get("Amount in Rupees (Excl of GST) (Masked)")),
                    "billed_excl":      safe_float(item.get("billed_excl_gst") or item.get("Billed Value in Rupees (Excl of GST.) (Masked)")),
                    "collected":        safe_float(item.get("collected_amount") or item.get("Collected Amount in Rupees (Incl of GST.) (Masked)")),
                    "pending_billing":  safe_float(item.get("pending_billing_excl_gst") or item.get("Amount to be billed in Rs. (Exl. of GST) (Masked)")),
                    "receivable":       safe_float(item.get("amount_receivable") or item.get("Amount Receivable (Masked)")),
                    "wo_status":        safe_str(item.get("wo_status") or item.get("WO Status (billed)")),
                    "billing_status":   safe_str(item.get("billing_status") or item.get("Billing Status")),
                    "collection_status":safe_str(item.get("collection_status") or item.get("Collection status")),
                })
            except Exception as e:
                logger.warning(f"WO parse error: {e}")
        return out

    def _quality(self):
        total = len(self.wos)
        if not total: return {}
        return {
            "total": total,
            "zero_amount_pct":   round(sum(1 for w in self.wos if w["amount_excl"]==0)/total*100, 1),
            "zero_billed_pct":   round(sum(1 for w in self.wos if w["billed_excl"]==0)/total*100, 1),
            "zero_collected_pct":round(sum(1 for w in self.wos if w["collected"]==0)/total*100, 1),
        }

    def revenue_kpis(self) -> dict:
        total_contract = sum(w["amount_excl"] for w in self.wos)
        total_billed   = sum(w["billed_excl"] for w in self.wos)
        total_collected= sum(w["collected"] for w in self.wos)
        total_receivable= sum(w["receivable"] for w in self.wos)
        total_pending  = sum(w["pending_billing"] for w in self.wos)
        return {
            "total_work_orders":     len(self.wos),
            "total_contract":        total_contract,
            "total_contract_fmt":    fmt(total_contract),
            "total_billed_fmt":      fmt(total_billed),
            "total_collected_fmt":   fmt(total_collected),
            "total_receivable":      total_receivable,
            "total_receivable_fmt":  fmt(total_receivable),
            "total_pending_billing_fmt": fmt(total_pending),
            "collection_rate_pct":   round(total_collected / max(total_billed, 1) * 100, 1),
            "billing_rate_pct":      round(total_billed / max(total_contract, 1) * 100, 1),
            "data_quality":          self.quality,
        }

    def execution_breakdown(self) -> list[dict]:
        bd = defaultdict(lambda: {"count":0,"value":0})
        for w in self.wos:
            bd[w["execution_status"]]["count"] += 1
            bd[w["execution_status"]]["value"] += w["amount_excl"]
        return [{"status":s,"count":d["count"],"value_fmt":fmt(d["value"])} for s,d in bd.items()]

    def sector_revenue(self) -> list[dict]:
        sd = defaultdict(lambda: {"wos":0,"contract":0,"billed":0,"collected":0,"receivable":0,"pending":0})
        for w in self.wos:
            s = w["sector"]
            sd[s]["wos"] += 1
            sd[s]["contract"] += w["amount_excl"]
            sd[s]["billed"]   += w["billed_excl"]
            sd[s]["collected"]+= w["collected"]
            sd[s]["receivable"]+= w["receivable"]
            sd[s]["pending"]  += w["pending_billing"]
        result = []
        for sector, d in sd.items():
            result.append({
                "sector":             sector,
                "wo_count":           d["wos"],
                "contract_value_fmt": fmt(d["contract"]),
                "billed_fmt":         fmt(d["billed"]),
                "collected_fmt":      fmt(d["collected"]),
                "receivable_fmt":     fmt(d["receivable"]),
                "pending_billing_fmt":fmt(d["pending"]),
                "collection_rate_pct":round(d["collected"] / max(d["billed"], 1) * 100, 1),
                "billing_rate_pct":   round(d["billed"] / max(d["contract"], 1) * 100, 1),
            })
        return sorted(result, key=lambda x: x["wo_count"], reverse=True)

    def outstanding_receivables(self, n=10) -> list[dict]:
        out = sorted([w for w in self.wos if w["receivable"] > 0], key=lambda x: x["receivable"], reverse=True)[:n]
        return [{**w, "receivable_fmt": fmt(w["receivable"]), "contract_fmt": fmt(w["amount_excl"])} for w in out]

    def owner_performance(self) -> list[dict]:
        perf = defaultdict(lambda: {"wos":0,"contract":0,"billed":0,"collected":0,"sectors":set()})
        for w in self.wos:
            o = w["owner"]
            perf[o]["wos"] += 1
            perf[o]["contract"] += w["amount_excl"]
            perf[o]["billed"]   += w["billed_excl"]
            perf[o]["collected"]+= w["collected"]
            perf[o]["sectors"].add(w["sector"])
        result = []
        for owner, d in perf.items():
            result.append({
                "owner":              owner,
                "wo_count":           d["wos"],
                "contract_value_fmt": fmt(d["contract"]),
                "billed_fmt":         fmt(d["billed"]),
                "collected_fmt":      fmt(d["collected"]),
                "collection_rate_pct":round(d["collected"] / max(d["billed"], 1) * 100, 1),
                "sectors":            list(d["sectors"] - {"Unknown"}),
            })
        return sorted(result, key=lambda x: x["wo_count"], reverse=True)

    def filter_by_sector(self, sector: str) -> list[dict]:
        norm = normalize_sector(sector)
        return [w for w in self.wos if w["sector"] == norm]

    def sector_deep_dive(self, sector: str) -> dict:
        norm = normalize_sector(sector)
        wos = [w for w in self.wos if w["sector"] == norm]
        if not wos: return {"error": f"No WOs for sector '{norm}'"}
        completed = [w for w in wos if "completed" in w["execution_status"].lower()]
        ongoing   = [w for w in wos if any(k in w["execution_status"].lower() for k in ["ongoing","progress","current month"])]
        return {
            "sector":            norm,
            "total_wos":         len(wos),
            "completed":         len(completed),
            "ongoing":           len(ongoing),
            "not_started":       sum(1 for w in wos if "not started" in w["execution_status"].lower()),
            "total_contract_fmt":fmt(sum(w["amount_excl"] for w in wos)),
            "total_billed_fmt":  fmt(sum(w["billed_excl"] for w in wos)),
            "total_collected_fmt":fmt(sum(w["collected"] for w in wos)),
            "total_receivable_fmt":fmt(sum(w["receivable"] for w in wos)),
            "collection_rate_pct": round(sum(w["collected"] for w in wos) / max(sum(w["billed_excl"] for w in wos), 1) * 100, 1),
            "top_clients":       list(set(w["customer"] for w in wos if w["customer"] != "Unknown"))[:5],
        }


# ── Cross-Board Analytics ─────────────────────────────────────────────────────

def cross_board_analysis(deals_a: DealsAnalyzer, wo_a: WorkOrderAnalyzer) -> dict:
    """Join deals and WOs by masked name to find end-to-end lifecycle."""
    wo_names = {w["name"].lower() for w in wo_a.wos}
    converted = [d for d in deals_a.deals if d["name"].lower() in wo_names and d["status"] == "Won"]

    deal_sectors = defaultdict(lambda: {"deals":0,"deal_value":0})
    for d in deals_a.deals:
        deal_sectors[d["sector"]]["deals"] += 1
        deal_sectors[d["sector"]]["deal_value"] += d["value"]

    wo_sectors = defaultdict(lambda: {"wos":0,"wo_value":0,"collected":0})
    for w in wo_a.wos:
        wo_sectors[w["sector"]]["wos"] += 1
        wo_sectors[w["sector"]]["wo_value"] += w["amount_excl"]
        wo_sectors[w["sector"]]["collected"] += w["collected"]

    all_sectors = (set(deal_sectors.keys()) | set(wo_sectors.keys())) - {"Unknown"}
    cross = []
    for s in all_sectors:
        cross.append({
            "sector":            s,
            "deals_in_pipeline": deal_sectors[s]["deals"],
            "deal_value_fmt":    fmt(deal_sectors[s]["deal_value"]),
            "wos_executed":      wo_sectors[s]["wos"],
            "wo_contract_fmt":   fmt(wo_sectors[s]["wo_value"]),
            "collected_fmt":     fmt(wo_sectors[s]["collected"]),
        })

    total_recs = wo_a.revenue_kpis()
    total_pipe = deals_a.pipeline_kpis()

    return {
        "converted_deals":          len(converted),
        "conversion_examples":      [{"name":d["name"],"sector":d["sector"],"value_fmt":fmt(d["value"])} for d in converted[:5]],
        "open_pipeline_fmt":        total_pipe["open_pipeline_fmt"],
        "won_revenue_fmt":          total_pipe["won_revenue_fmt"],
        "total_wo_contract_fmt":    total_recs["total_contract_fmt"],
        "total_collected_fmt":      total_recs["total_collected_fmt"],
        "sector_cross_table":       sorted(cross, key=lambda x: x["deals_in_pipeline"], reverse=True),
    }
