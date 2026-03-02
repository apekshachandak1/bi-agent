"""
Runtime Data Cleaning & Normalization
Handles messy Monday.com data and normalizes it for BI calculations.

This module processes raw data fetched from Monday.com boards:
- Removes duplicate header rows
- Normalizes column names
- Cleans and standardizes values
- Handles missing data
- Converts data types
"""

import re
import pandas as pd
from datetime import datetime
from typing import Any, Optional
import logging

logger = logging.getLogger(__name__)


# ── Column Name Mapping ──────────────────────────────────────────────────────

DEALS_COLUMN_MAP = {
    "deal name masked": "deal_name",
    "deal name": "deal_name",
    "owner code": "owner_code",
    "client code": "client_code",
    "deal status": "deal_status",
    "close date (a)": "close_date_actual",
    "closure probability": "closure_probability",
    "masked deal value": "deal_value",
    "deal value": "deal_value",
    "tentative close date": "tentative_close_date",
    "deal stage": "deal_stage",
    "product deal": "product",
    "product": "product",
    "sector/service": "sector",
    "sector": "sector",
    "created date": "created_date",
}

WO_COLUMN_MAP = {
    "deal name masked": "deal_name",
    "deal name": "deal_name",
    "customer name code": "customer_code",
    "customer code": "customer_code",
    "serial #": "serial_no",
    "nature of work": "nature_of_work",
    "execution status": "execution_status",
    "data delivery date": "delivery_date",
    "delivery date": "delivery_date",
    "date of po/loi": "po_date",
    "probable start date": "start_date",
    "probable end date": "end_date",
    "bd/kam personnel code": "owner_code",
    "owner code": "owner_code",
    "sector": "sector",
    "type of work": "type_of_work",
    "amount in rupees (excl of gst) (masked)": "amount_excl_gst",
    "amount excl gst": "amount_excl_gst",
    "amount in rupees (incl of gst) (masked)": "amount_incl_gst",
    "amount incl gst": "amount_incl_gst",
    "billed value in rupees (excl of gst.) (masked)": "billed_excl_gst",
    "billed excl gst": "billed_excl_gst",
    "collected amount in rupees (incl of gst.) (masked)": "collected_amount",
    "collected amount": "collected_amount",
    "amount to be billed in rs. (exl. of gst) (masked)": "pending_billing_excl_gst",
    "pending billing excl gst": "pending_billing_excl_gst",
    "amount receivable (masked)": "amount_receivable",
    "amount receivable": "amount_receivable",
    "wo status (billed)": "wo_status",
    "wo status": "wo_status",
    "billing status": "billing_status",
    "collection status": "collection_status",
}


# ── Helper Functions ─────────────────────────────────────────────────────────

def normalize_column_name(col: str) -> str:
    """Normalize column names to lowercase and remove extra spaces."""
    if not col or pd.isna(col):
        return ""
    return str(col).strip().lower()


def is_header_row(row: pd.Series, column_names: list[str]) -> bool:
    """Detect if a row is actually a duplicate header row."""
    row_values = [str(v).strip().lower() for v in row.values if not pd.isna(v)]
    if not row_values:
        return False
    
    # Check if row values match column names
    matches = sum(1 for val in row_values if val in column_names)
    return matches >= len(row_values) * 0.5  # 50% match threshold


def clean_currency_value(val: Any) -> Optional[float]:
    """Extract numeric value from currency strings."""
    if val is None or pd.isna(val):
        return None
    
    try:
        # Remove currency symbols, commas, spaces
        cleaned = re.sub(r'[₹,\s]', '', str(val))
        if cleaned.strip() in ('', 'nan', 'None', 'Unknown'):
            return None
        return float(cleaned)
    except (ValueError, TypeError):
        return None


def clean_date_value(val: Any) -> Optional[str]:
    """Normalize date values to YYYY-MM-DD format."""
    if val is None or pd.isna(val) or str(val).strip() in ('', 'nan', 'None', 'Unknown'):
        return None
    
    # Try multiple date formats
    for fmt in ['%Y-%m-%d', '%d-%m-%Y', '%d/%m/%Y', '%m/%d/%Y', '%Y/%m/%d']:
        try:
            dt = datetime.strptime(str(val)[:10], fmt)
            return dt.strftime('%Y-%m-%d')
        except (ValueError, TypeError):
            continue
    
    # Try pandas date parser as fallback
    try:
        dt = pd.to_datetime(val, errors='coerce')
        if not pd.isna(dt):
            return dt.strftime('%Y-%m-%d')
    except Exception:
        pass
    
    return None


def clean_text_value(val: Any) -> str:
    """Clean and normalize text values."""
    if val is None or pd.isna(val):
        return "Unknown"
    
    cleaned = str(val).strip()
    if cleaned.lower() in ('', 'nan', 'none', 'null', 'n/a', '#n/a'):
        return "Unknown"
    
    return cleaned


# ── Main Cleaning Functions ──────────────────────────────────────────────────

def clean_deals_data(raw_items: list[dict]) -> list[dict]:
    """
    Clean and normalize raw deals data from Monday.com.
    
    Args:
        raw_items: List of raw item dicts from Monday.com API
        
    Returns:
        List of cleaned and normalized deal dicts
    """
    if not raw_items:
        return []
    
    cleaned_items = []
    for item in raw_items:
        try:
            # Monday.com is returning data with positional columns, not named columns
            # Extract by position based on the structure we see
            keys = list(item.keys())
            
            # Position mapping based on actual Monday.com structure:
            # 0: id, 1: name, 2: owner, 3: client, 4: status, 5: ?, 6: value, 
            # 7: close_date, 8: stage, 9: ?, 10: sector, 11: created_date
            
            deal_name = item.get('name', 'Unknown')
            
            # Find owner code (starts with OWNER_)
            owner_code = "Unknown"
            for key, val in item.items():
                if str(val).startswith('OWNER_'):
                    owner_code = str(val)
                    break
            
            # Find client code (starts with COMPANY)
            client_code = "Unknown"
            for key, val in item.items():
                if str(val).startswith('COMPANY') or str(val).startswith('WOCOMPANY'):
                    client_code = str(val)
                    break
            
            # Find status (Open, Won, Dead, On Hold)
            # NOTE: We ignore the "status" column and derive status from STAGE instead
            # because the Excel file uses stage-based won/lost tracking
            deal_status = "Open"  # Default to Open, will be overridden by stage
            
            # Find closure probability (High, Medium, Low)
            closure_prob = "Unknown"
            for key, val in item.items():
                if str(val) in ['High', 'Medium', 'Low']:
                    closure_prob = str(val)
                    break
            
            # Find deal value (numeric)
            deal_value = 0.0
            for key, val in item.items():
                try:
                    if key not in ['id', 'name'] and str(val).replace('.', '').isdigit():
                        num_val = float(val)
                        if num_val > 1000:  # Likely a deal value
                            deal_value = num_val
                            break
                except:
                    continue
            
            # Find sector
            sector = "Unknown"
            sectors = ['Mining', 'Renewables', 'Railways', 'Powerline', 'DSP', 'Construction', 'Aviation']
            for key, val in item.items():
                if str(val) in sectors:
                    sector = str(val)
                    break
            
            # Find stage (this is the CRITICAL field for won/lost determination)
            deal_stage = "Unknown"
            for key, val in item.items():
                val_str = str(val)
                # Match stage patterns: A. Lead, B. Sales, etc.
                if any(pattern in val_str for pattern in ['Lead', 'Sales', 'Demo', 'Feasibility', 
                                                           'Proposal', 'Commercials', 'Negotiations',
                                                           'Project Won', 'Work Order', 'POC', 'Invoice',
                                                           'Amount Accrued', 'Project Lost', 'Projects On Hold',
                                                           'Not relevant', 'Not Relevant', 'Project Completed']):
                    deal_stage = val_str
                    break
            
            # Derive status from stage (this is the correct logic per Excel)
            # CRITICAL: Only "G. Project Won" counts as Won
            # CRITICAL: Only "L. Project Lost" counts as Dead (not "Not relevant")
            if 'G. Project Won' in deal_stage:
                deal_status = "Won"
            elif 'L. Project Lost' in deal_stage:
                deal_status = "Dead"
            elif 'Projects On Hold' in deal_stage:
                deal_status = "On Hold"
            else:
                # Everything else is Open (including "Not relevant", Work Order, Completed, etc.)
                deal_status = "Open"
            
            # Find dates (YYYY-MM-DD format)
            tentative_close = None
            close_actual = None
            created_date = None
            date_count = 0
            for key, val in item.items():
                if str(val).count('-') == 2 and len(str(val)) == 10:
                    if date_count == 0:
                        tentative_close = str(val)
                    elif date_count == 1:
                        created_date = str(val)
                    date_count += 1
            
            cleaned_items.append({
                'id': clean_text_value(item.get('id')),
                'deal_name': deal_name,
                'owner_code': owner_code,
                'client_code': client_code,
                'deal_status': deal_status,
                'close_date_actual': close_actual,
                'closure_probability': closure_prob,
                'deal_value': deal_value,
                'tentative_close_date': tentative_close,
                'deal_stage': deal_stage,
                'product': "Unknown",
                'sector': sector,
                'created_date': created_date,
            })
        except Exception as e:
            logger.warning(f"Error cleaning deal row: {e}")
            continue
    
    logger.info(f"Cleaned {len(cleaned_items)} deals from {len(raw_items)} raw items")
    return cleaned_items


def clean_work_order_data(raw_items: list[dict]) -> list[dict]:
    """
    Clean and normalize raw work order data from Monday.com.
    
    Args:
        raw_items: List of raw item dicts from Monday.com API
        
    Returns:
        List of cleaned and normalized work order dicts
    """
    if not raw_items:
        return []
    
    # Convert to DataFrame for easier processing
    df = pd.DataFrame(raw_items)
    
    # Normalize column names
    df.columns = [normalize_column_name(col) for col in df.columns]
    
    # Remove duplicate header rows
    column_names = df.columns.tolist()
    df = df[~df.apply(lambda row: is_header_row(row, column_names), axis=1)]
    
    # Map columns to standard names
    df = df.rename(columns=WO_COLUMN_MAP)
    
    # Ensure required columns exist
    required_cols = ['deal_name', 'customer_code', 'execution_status', 
                     'sector', 'amount_excl_gst']
    for col in required_cols:
        if col not in df.columns:
            df[col] = "Unknown" if col != 'amount_excl_gst' else 0.0
    
    cleaned_items = []
    for _, row in df.iterrows():
        try:
            cleaned_items.append({
                'id': clean_text_value(row.get('id')),
                'deal_name': clean_text_value(row.get('deal_name')),
                'customer_code': clean_text_value(row.get('customer_code')),
                'serial_no': clean_text_value(row.get('serial_no')),
                'nature_of_work': clean_text_value(row.get('nature_of_work')),
                'execution_status': clean_text_value(row.get('execution_status')),
                'delivery_date': clean_date_value(row.get('delivery_date')),
                'po_date': clean_date_value(row.get('po_date')),
                'start_date': clean_date_value(row.get('start_date')),
                'end_date': clean_date_value(row.get('end_date')),
                'owner_code': clean_text_value(row.get('owner_code')),
                'sector': clean_text_value(row.get('sector')),
                'type_of_work': clean_text_value(row.get('type_of_work')),
                'amount_excl_gst': clean_currency_value(row.get('amount_excl_gst')) or 0.0,
                'amount_incl_gst': clean_currency_value(row.get('amount_incl_gst')) or 0.0,
                'billed_excl_gst': clean_currency_value(row.get('billed_excl_gst')) or 0.0,
                'collected_amount': clean_currency_value(row.get('collected_amount')) or 0.0,
                'pending_billing_excl_gst': clean_currency_value(row.get('pending_billing_excl_gst')) or 0.0,
                'amount_receivable': clean_currency_value(row.get('amount_receivable')) or 0.0,
                'wo_status': clean_text_value(row.get('wo_status')),
                'billing_status': clean_text_value(row.get('billing_status')),
                'collection_status': clean_text_value(row.get('collection_status')),
            })
        except Exception as e:
            logger.warning(f"Error cleaning work order row: {e}")
            continue
    
    logger.info(f"Cleaned {len(cleaned_items)} work orders from {len(raw_items)} raw items")
    return cleaned_items
