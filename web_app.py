import sys
import os
import datetime
from datetime import timedelta
from typing import Optional, Any, Tuple
from dotenv import load_dotenv
load_dotenv()

import urllib.request
import urllib.parse
import xml.etree.ElementTree as ET
import pandas as pd
import yfinance as yf
from flask import Flask, jsonify, request, render_template, session, redirect, url_for
from functools import wraps
import modules.auth as auth
from dateutil import parser as date_parser
import re
import json
import google.generativeai as genai
import requests
import logging
from logging_config import setup_logging

setup_logging()
logger = logging.getLogger("scanner.web_app")

# Setup Gemini API Key
api_key = os.environ.get("GEMINI_API_KEY")
if api_key:
    genai.configure(api_key=api_key)

# Setup Claude API Key
claude_api_key = os.environ.get("CLAUDE_API_KEY")
if not claude_api_key:
    logger.warning("CLAUDE_API_KEY tidak ditemukan. Fitur AI berbasis Claude dinonaktifkan.")

# Pastikan directory root masuk sys.path agar modul bisa diimport
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from cache import LocalCache
analysis_cache = LocalCache()

from modules.fundamental import calculate_fundamental
from modules.technical import calculate_technical
from modules.risk import calculate_risk
from modules.scoring import calculate_final_score
from modules.recommendation import generate_recommendation
from modules.fair_value import calculate_fair_value
from modules.support_resistance import calculate_support_resistance
from modules.scanner import scan_watchlist
from modules.ai_explanation import generate_explanation
from modules.historical import calculate_historical_trends
from modules.market_regime import calculate_market_regime
from modules.market_intelligence import generate_market_intelligence
from modules.watchlist_manager import get_watchlist, add_ticker, remove_ticker, scan_and_alert
from modules.portfolio_manager import (
    get_portfolio, save_portfolio, calculate_portfolio_stats,
    get_historical_equity_curve, generate_ai_portfolio_summary
)

# W-V10 Portfolio Core Engine Imports
from database.db import init_portfolio_db
from modules.portfolio_core.account import create_account, get_user_accounts, get_account_by_id, update_cash_balance
from modules.portfolio_core.asset import get_or_create_asset, update_asset_price
from modules.transactions.models import record_transaction, get_account_transactions
from modules.portfolio_core.holdings_engine import update_account_holdings, get_account_holdings, edit_holding_position, mark_holding_valued, PHYSICAL_ASSET_CLASSES
from modules.portfolio_core.pnl_engine import calculate_user_portfolio_summary, calculate_account_pnl
from modules.portfolio_core.snapshot_engine import create_portfolio_snapshot, get_portfolio_snapshots
from modules.portfolio_core.equity_enricher import enrich_holdings_list
from modules.portfolio_core.price_refresh import refresh_portfolio_prices
from modules.performance.benchmark import compare_portfolio_vs_benchmark, compare_holdings_vs_benchmark
from modules.performance.return_metrics import calculate_user_return_metrics
from modules.portfolio_core.rebalancer import (
    get_user_target_allocation,
    set_user_target_allocation,
    calculate_rebalancing_simulation
)
from modules.performance.income_calendar import get_user_income_calendar
from modules.performance.tax_summary import get_annual_tax_cost_breakdown

# W-V11.5 AI Portfolio Advisor Engine Imports
from modules.advisor.portfolio_analyzer import analyze_user_portfolio
from modules.advisor.recommendation_engine import generate_portfolio_recommendations
from modules.advisor.report_generator import generate_portfolio_report_json, export_portfolio_report_pdf
from modules.agents.portfolio_advisor_agent import PortfolioAdvisorAgent
from modules.agents.base_agent import get_user_rate_limit_info

# W-V12 Risk Management Engine Imports
from modules.risk_management.var_engine import calculate_portfolio_var
from modules.risk_management.stress_scenarios import run_macro_stress_tests, run_historical_stress_tests
from modules.risk_management.drawdown_analysis import analyze_portfolio_drawdown
from modules.risk_management.correlation_risk import calculate_correlation_risk_metrics
from modules.risk_management.risk_attribution import calculate_risk_factor_attribution
from modules.risk_management.alerts import check_risk_alerts

# W-V15 Macro Economic Context Layer Imports
from modules.macro.indonesia_macro import get_indonesia_macro_context

# W-V20 Future Value Projection Engine Imports
from modules.portfolio_core.future_value_engine import (
    get_holding_projection,
    set_custom_growth_rate,
    get_portfolio_net_worth_projection,
)

advisor_agent = PortfolioAdvisorAgent()

# Initialize Portfolio Core DB schema
try:
    init_portfolio_db()
except Exception as _db_err:
    logger.warning(f"Portfolio DB init warning: {_db_err}")

def fetch_google_news(ticker, company_name):
    # Clean company name: remove "PT", "(Persero)", "Tbk", etc.
    clean_name = company_name.replace("PT ", "").replace("(Persero)", "").replace(" Tbk", "").replace(" Tbk.", "").strip()
    base_ticker = ticker.upper().replace(".JK", "")
    
    # List of tickers that are common words and require financial context in search
    COMMON_TICKER_WORDS = {
        "FIRE", "BUMI", "WOOD", "ALTO", "NASA", "KINI", "MAMI", "ASRI", "IKAN", "ROTI", 
        "EMAS", "BABY", "CASH", "WIFI", "ZINC", "TOWR", "SODA", "BEER", "WINE", "HEAL", 
        "CENT", "COAL", "FADE", "MINT", "SAFE", "STAR", "ZONE", "LUCK", "WAVE", "PSSI",
        "GOOD", "PRAY", "GLOW", "BEST", "LIFE", "TRUE", "FAST", "WINS"
    }
    
    # Build a specific search query to avoid generic word noise
    if base_ticker in COMMON_TICKER_WORDS or len(base_ticker) <= 3:
        query = f'("{base_ticker}" AND (saham OR stock OR idx OR emiten OR bursa OR dividend OR investasi)) OR "{clean_name}"'
    else:
        query = f'("{base_ticker}" OR "{clean_name}")'
        
    encoded_query = urllib.parse.quote(query)
    url = f"https://news.google.com/rss/search?q={encoded_query}&hl=id&gl=ID&ceid=ID:id"
    
    try:
        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req, timeout=10) as response:
            xml_data = response.read()
            
        root = ET.fromstring(xml_data)
        items = []
        for item in root.findall('.//item'):
            title = item.find('title').text if item.find('title') is not None else ""
            link = item.find('link').text if item.find('link') is not None else ""
            pub_date = item.find('pubDate').text if item.find('pubDate') is not None else ""
            
            source_el = item.find('source')
            source = source_el.text if source_el is not None else "Google News"
            
            clean_title = title
            if " - " in title:
                parts = title.rsplit(" - ", 1)
                clean_title = parts[0]
                if source == "Google News" or not source:
                    source = parts[1]
                    
            items.append({
                "title": clean_title,
                "url": link,
                "pub_date": pub_date,
                "provider": source,
                "summary": "Klik tautan untuk membaca berita lengkap di portal berita.",
                "thumbnail": None
            })
        return items
    except Exception as e:
        logger.error(f"Error fetching Google News: {str(e)}", exc_info=True)
        return []

def build_relevance_keywords(ticker_input, ticker, company_name):
    """
    Bangun set keyword yang relevan dengan emiten:
    - kode saham (misal: BBCA, BBCA.JK)
    - nama perusahaan lengkap dan singkatan
    - turunan nama (hapus PT, Tbk, Persero, dll)
    """
    keywords = set()

    # Ticker tanpa .JK
    base_ticker = ticker_input.upper().replace(".JK", "")
    keywords.add(base_ticker)
    keywords.add(ticker.upper())

    # Nama perusahaan lengkap
    if company_name:
        keywords.add(company_name.lower())

        # Bersihkan nama dari kata generik
        clean = company_name
        for token in ["PT ", "(Persero)", " Tbk.", " Tbk", " Indonesia", " Tbk,"]:
            clean = clean.replace(token, "")
        clean = clean.strip()
        if clean:
            keywords.add(clean.lower())

            # Tambahkan setiap kata penting (> 3 karakter) dari nama bersih
            for word in clean.split():
                if len(word) > 3:
                    keywords.add(word.lower())

    return keywords


def is_news_relevant(title, summary, ticker_input, company_name):
    """
    Periksa apakah berita relevan dengan emiten menggunakan pencocokan kata utuh (whole-word matching),
    penyaringan kata negatif (negative keywords), dan pemastian konteks finansial untuk kata umum.
    """
    text = f"{title} {summary}".lower()
    base_ticker = ticker_input.upper().replace(".JK", "")
    
    # 1. Penyaringan Kata Negatif (Negative Keywords / Noise Exclusions)
    negative_patterns = {
        "free fire", "on fire", "fire strike", "fire extinguisher", "firefighter", "kebakaran", 
        "pemadam", "piala dunia", "world cup", "sepak bola", "match", "belgia", "spanyol", 
        "turnamen", "booyah", "ffns", "esport", "gaming", "gameplay", "game", "toyota calya",
        "gempa bumi", "bencana alam", "permukaan bumi", "luar angkasa", "planet bumi", "bumi dan",
        "selamatkan bumi", "sains", "geologi", "astronomi", "tata surya", "woodworking", 
        "kayu", "wooden", "alto sax", "alto voice", "altocumulus", "nasa space", "nasa telescope"
    }
    
    for pattern in negative_patterns:
        if pattern in text:
            return False
            
    # 2. Persiapkan kata kunci pencocokan
    ticker_matched = False
    
    # Regex pencocokan kata utuh untuk base_ticker
    if re.search(rf"\b{re.escape(base_ticker)}\b", text, re.IGNORECASE):
        ticker_matched = True
        
    # 3. Validasi Konteks Finansial untuk Ticker Kata Umum (Common Words)
    COMMON_TICKER_WORDS = {
        "FIRE", "BUMI", "WOOD", "ALTO", "NASA", "KINI", "MAMI", "ASRI", "IKAN", "ROTI", 
        "EMAS", "BABY", "CASH", "WIFI", "ZINC", "TOWR", "SODA", "BEER", "WINE", "HEAL", 
        "CENT", "COAL", "FADE", "MINT", "SAFE", "STAR", "ZONE", "LUCK", "WAVE", "PSSI",
        "GOOD", "PRAY", "GLOW", "BEST", "LIFE", "TRUE", "FAST", "WINS"
    }
    
    if ticker_matched and base_ticker in COMMON_TICKER_WORDS:
        financial_keywords = [
            "saham", "emiten", "bursa", "idx", "dividen", "investasi", "keuangan", 
            "laba", "rugi", "ihsg", "obligasi", "kuartal", "ipo", "akuisisi", 
            "korporasi", "sekuritas", "investor", "stock", "shares", "dividend", 
            "earnings", "revenue", "profit", "loss", "market", "trading"
        ]
        has_financial_context = any(fk in text for fk in financial_keywords)
        if not has_financial_context:
            ticker_matched = False
            
    # 4. Pencocokan Nama Perusahaan
    company_matched = False
    if company_name:
        clean_name = company_name.lower()
        for token in ["pt ", "(persero)", " tbk.", " tbk", " indonesia", " tbk,", " corp", " corporation", " inc", " inc."]:
            clean_name = clean_name.replace(token, "")
        clean_name = clean_name.strip()
        
        if clean_name and clean_name in text:
            company_matched = True
        else:
            words = [w for w in clean_name.split() if len(w) > 4]
            if words:
                matches = sum(1 for w in words if w in text)
                if matches >= max(1, len(words) // 2):
                    company_matched = True
                    
    return ticker_matched or company_matched


def analyze_sentiment(title, summary):
    text = f"{title} {summary}".lower()
    
    pos_words = [
        'buy', 'growth', 'undervalued', 'profit', 'rise', 'gain', 'increase', 'bullish', 
        'higher', 'exceed', 'beat', 'dividend', 'upside', 'rebound', 'recovery', 
        'improvement', 'success', 'strong', 'accumulate', 'beli', 'untung', 'naik', 
        'tumbuh', 'positif', 'rekomendasi buy', 'kinerja baik', 'laba'
    ]
    
    neg_words = [
        'sell', 'avoid', 'risk', 'loss', 'fall', 'drop', 'decline', 'decrease', 'bearish', 
        'lower', 'miss', 'fail', 'debt', 'penalty', 'down', 'weak', 'crash', 'sell-off', 
        'caution', 'uncertainty', 'worst', 'jual', 'rugi', 'turun', 'anjlok', 'negatif', 
        'risiko', 'lemah', 'merosot', 'jatuh', 'hindari'
    ]
    
    pos_score = sum(text.count(word) for word in pos_words)
    neg_score = sum(text.count(word) for word in neg_words)
    
    if pos_score > neg_score:
        return "POSITIVE", pos_score - neg_score
    elif neg_score > pos_score:
        return "NEGATIVE", neg_score - pos_score
    else:
        return "NEUTRAL", 0

app = Flask(__name__)

# Session & Auth Security Config
app.secret_key = os.getenv("FLASK_SECRET_KEY", "ai-stock-analyst-secure-production-secret-key-2026")
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'
app.config['PERMANENT_SESSION_LIFETIME'] = datetime.timedelta(days=30)
app.config['SEND_FILE_MAX_AGE_DEFAULT'] = 0

def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        user_id = session.get('user_id') or (session.get('user', {}).get('id') if isinstance(session.get('user'), dict) else None)
        if not user_id:
            if request.path.startswith('/api/'):
                return jsonify({"error": "Unauthorized. Silakan login terlebih dahulu."}), 401
            return redirect(url_for('login', next=request.url))
        return f(*args, **kwargs)
    return decorated_function

# ==============================================================================
# AUTHENTICATION ROUTES
# ==============================================================================

@app.route('/')
@login_required
def index():
    return render_template('dashboard.html')

@app.route('/analysis')
@login_required
def stock_analysis_page():
    return render_template('stock_analysis.html')

@app.route('/market-intelligence')
@login_required
def market_intelligence_page():
    return render_template('market_intelligence.html')

@app.route('/login')
def login():
    if session.get('user_id'):
        return redirect(url_for('index'))
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

@app.route('/portfolio')
@login_required
def portfolio():
    return render_template('portfolio.html')

@app.route('/profile')
@login_required
def profile_page():
    return render_template('profile.html')

@app.route('/watchlist')
@login_required
def watchlist_page():
    return render_template('watchlist.html')

@app.route('/api/auth/register', methods=['POST'])
def api_register():
    data = request.json or {}
    email = data.get('email', '')
    password = data.get('password', '')
    full_name = data.get('full_name', '')
    
    user, err = auth.register_user(email, password, full_name)
    if err:
        return jsonify({"error": err}), 400
    
    return jsonify({
        "success": True,
        "message": "Registrasi berhasil! Silakan masukkan kode verifikasi email.",
        "email": user["email"],
        "verification_code": user["verification_code"]
    })

@app.route('/api/auth/login', methods=['POST'])
def api_login():
    data = request.json or {}
    email = data.get('email', '')
    password = data.get('password', '')
    remember_me = data.get('remember_me', False)

    user, err = auth.authenticate_user(email, password)
    if err:
        return jsonify({"error": err}), 400

    session.permanent = True
    session['user_id'] = user['id']
    session['user_email'] = user['email']
    session['user_name'] = user['full_name']
    session['user_role'] = user['role']
    session['user'] = {
        'id': user['id'],
        'email': user['email'],
        'full_name': user['full_name'],
        'role': user['role']
    }

    return jsonify({
        "success": True,
        "message": "Login berhasil!",
        "user": {
            "id": user['id'],
            "email": user['email'],
            "full_name": user['full_name'],
            "role": user['role'],
            "email_verified": bool(user['email_verified'])
        }
    })

@app.route('/api/auth/verify-email', methods=['POST'])
def api_verify_email():
    data = request.json or {}
    email = data.get('email', '')
    code = data.get('code', '')

    success, msg = auth.verify_email_code(email, code)
    if not success:
        return jsonify({"error": msg}), 400

    return jsonify({"success": True, "message": msg})

@app.route('/api/auth/forgot-password', methods=['POST'])
def api_forgot_password():
    data = request.json or {}
    email = data.get('email', '')

    token, err = auth.create_forgot_password_token(email)
    if err:
        return jsonify({"error": err}), 400

    reset_link = url_for('login', reset_token=token, _external=True)
    return jsonify({
        "success": True,
        "message": "Tautan reset password telah dibuat.",
        "reset_token": token,
        "reset_link": reset_link
    })

@app.route('/api/auth/reset-password', methods=['POST'])
def api_reset_password():
    data = request.json or {}
    token = data.get('token', '')
    new_password = data.get('new_password', '')

    success, msg = auth.reset_password_with_token(token, new_password)
    if not success:
        return jsonify({"error": msg}), 400

    return jsonify({"success": True, "message": msg})

@app.route('/api/auth/me')
@login_required
def api_auth_me():
    user = auth.get_user_by_id(session.get('user_id'))
    if not user:
        return jsonify({"error": "User tidak ditemukan."}), 404
    return jsonify({
        "id": user['id'],
        "email": user['email'],
        "full_name": user['full_name'],
        "role": user['role'],
        "provider": user['provider'],
        "email_verified": bool(user['email_verified'])
    })

@app.route('/auth/google')
def auth_google():
    client_id = os.getenv("GOOGLE_CLIENT_ID")
    if client_id and client_id != "YOUR_GOOGLE_CLIENT_ID":
        redirect_uri = url_for('auth_google_callback', _external=True)
        scope = "https://www.googleapis.com/auth/userinfo.email https://www.googleapis.com/auth/userinfo.profile"
        google_url = (
            f"https://accounts.google.com/o/oauth2/v2/auth?"
            f"response_type=code&client_id={client_id}&redirect_uri={urllib.parse.quote(redirect_uri)}&scope={urllib.parse.quote(scope)}"
        )
        return redirect(google_url)
    else:
        # Fallback test mode
        demo_email = request.args.get('email', 'alex.quant@gmail.com')
        demo_name = request.args.get('name', 'Alex Quant')
        user = auth.upsert_google_user(demo_email, demo_name)
        session.permanent = True
        session['user_id'] = user['id']
        session['user_email'] = user['email']
        session['user_name'] = user['full_name']
        session['user_role'] = user['role']
        session['user'] = {
            'id': user['id'],
            'email': user['email'],
            'full_name': user['full_name'],
            'role': user['role']
        }
        return redirect(url_for('index'))

@app.route('/auth/google/callback')
def auth_google_callback():
    code = request.args.get('code')
    client_id = os.getenv("GOOGLE_CLIENT_ID")
    client_secret = os.getenv("GOOGLE_CLIENT_SECRET")
    
    if not code or not client_id or not client_secret:
        return redirect(url_for('login'))

    try:
        redirect_uri = url_for('auth_google_callback', _external=True)
        token_res = requests.post(
            "https://oauth2.googleapis.com/token",
            data={
                "code": code,
                "client_id": client_id,
                "client_secret": client_secret,
                "redirect_uri": redirect_uri,
                "grant_type": "authorization_code"
            },
            timeout=10
        ).json()
        
        access_token = token_res.get("access_token")
        if not access_token:
            return redirect(url_for('login'))

        user_info = requests.get(
            "https://www.googleapis.com/oauth2/v2/userinfo",
            headers={"Authorization": f"Bearer {access_token}"},
            timeout=10
        ).json()

        email = user_info.get("email")
        full_name = user_info.get("name", "")

        if email:
            user = auth.upsert_google_user(email, full_name)
            session.permanent = True
            session['user_id'] = user['id']
            session['user_email'] = user['email']
            session['user_name'] = user['full_name']
            session['user_role'] = user['role']
            session['user'] = {
                'id': user['id'],
                'email': user['email'],
                'full_name': user['full_name'],
                'role': user['role']
            }
            return redirect(url_for('index'))
    except Exception as e:
        logger.error(f"Google OAuth callback error: {e}")

    return redirect(url_for('login'))

# ==============================================================================
# W-V10 PORTFOLIO CORE API ENDPOINTS (WEALTH PLATFORM)
# ==============================================================================

@app.route('/api/portfolio/v10/overview')
@login_required
def api_v10_portfolio_overview():
    user_id = session.get('user_id')
    cost_method = request.args.get('method', 'AVERAGE')
    force_refresh = request.args.get('refresh', '').lower() in ['true', '1']
    try:
        refresh_portfolio_prices(user_id, force=force_refresh)
        summary = calculate_user_portfolio_summary(user_id, cost_method=cost_method)
        snapshots = get_portfolio_snapshots(user_id, limit=365)
        # Ensure chronological ordering (oldest -> newest) for accurate chart rendering
        summary["snapshots"] = list(reversed(snapshots))
        return jsonify(summary)
    except Exception as e:
        logger.error(f"Error fetching W-V10 portfolio overview for user {user_id}: {e}")
        return jsonify({"error": str(e)}), 500

@app.route('/api/portfolio/v10/benchmark', methods=['GET'])
@login_required
def api_v10_get_benchmark():
    user_id = session.get('user_id')
    try:
        summary = calculate_user_portfolio_summary(user_id)
        holdings = summary.get("all_holdings", [])
        equity_holdings = [h for h in holdings if h.get("asset_class") == "EQUITY"]
        if equity_holdings:
            comparison = compare_holdings_vs_benchmark(equity_holdings)
        else:
            port_ret = float(summary.get("total_unrealized_pnl_pct", 0.0))
            comparison = compare_portfolio_vs_benchmark(port_ret)
        return jsonify({"success": True, "benchmark": comparison})
    except Exception as e:
        logger.error(f"Error computing portfolio benchmark comparison for user {user_id}: {e}")
        return jsonify({"error": str(e)}), 500

@app.route('/api/portfolio/v10/returns', methods=['GET'])
@login_required
def api_v10_get_returns():
    user_id = session.get('user_id')
    try:
        metrics = calculate_user_return_metrics(user_id)
        return jsonify({"success": True, "metrics": metrics})
    except Exception as e:
        logger.error(f"Error computing TWR/XIRR returns for user {user_id}: {e}")
        return jsonify({"error": str(e)}), 500

@app.route('/api/portfolio/v10/target-allocation', methods=['GET', 'POST'])
@login_required
def api_v10_target_allocation():
    user_id = session.get('user_id')
    if request.method == 'POST':
        data = request.json or {}
        try:
            eq = float(data.get('equity_pct', 40.0))
            fx = float(data.get('forex_pct', 15.0))
            cr = float(data.get('crypto_pct', 5.0))
            dp = float(data.get('deposit_pct', 25.0))
            cs = float(data.get('cash_pct', 15.0))
            updated = set_user_target_allocation(
                user_id=user_id,
                equity_pct=eq,
                forex_pct=fx,
                crypto_pct=cr,
                deposit_pct=dp,
                cash_pct=cs
            )
            sim = calculate_rebalancing_simulation(user_id)
            return jsonify({"success": True, "target_allocation": updated, "simulation": sim})
        except Exception as e:
            logger.error(f"Error updating target allocation for user {user_id}: {e}")
            return jsonify({"error": str(e)}), 400
    else:
        try:
            target = get_user_target_allocation(user_id)
            sim = calculate_rebalancing_simulation(user_id)
            return jsonify({"success": True, "target_allocation": target, "simulation": sim})
        except Exception as e:
            logger.error(f"Error fetching target allocation/simulation for user {user_id}: {e}")
            return jsonify({"error": str(e)}), 500

@app.route('/api/portfolio/v10/income-calendar', methods=['GET'])
@login_required
def api_v10_income_calendar():
    user_id = session.get('user_id')
    months = int(request.args.get('months', 12))
    try:
        data = get_user_income_calendar(user_id, months_ahead=months)
        return jsonify({"success": True, "calendar": data})
    except Exception as e:
        logger.error(f"Error generating income calendar for user {user_id}: {e}")
        return jsonify({"error": str(e)}), 500

@app.route('/api/portfolio/v10/tax-summary', methods=['GET'])
@login_required
def api_v10_tax_summary():
    user_id = session.get('user_id')
    year_arg = request.args.get('year')
    year = int(year_arg) if year_arg and year_arg.isdigit() else None
    try:
        data = get_annual_tax_cost_breakdown(user_id, year=year)
        return jsonify({"success": True, "tax_summary": data})
    except Exception as e:
        logger.error(f"Error generating tax summary for user {user_id}: {e}")
        return jsonify({"error": str(e)}), 500

@app.route('/api/portfolio/v10/holdings')
@login_required
def api_v10_portfolio_holdings():
    user_id = session.get('user_id')
    cost_method = request.args.get('method', 'AVERAGE')
    force_refresh = request.args.get('refresh', '').lower() in ['true', '1']
    try:
        refresh_portfolio_prices(user_id, force=force_refresh)
        summary = calculate_user_portfolio_summary(user_id, cost_method=cost_method)
        raw_holdings = summary.get("all_holdings", [])
        enriched = enrich_holdings_list(raw_holdings)
        return jsonify({
            "user_id": user_id,
            "cost_method": cost_method,
            "count": len(enriched),
            "holdings": enriched
        })
    except Exception as e:
        logger.error(f"Error fetching W-V10 holdings for user {user_id}: {e}")
        return jsonify({"error": str(e)}), 500

@app.route('/api/portfolio/v10/holdings/edit', methods=['POST'])
@login_required
def api_v10_edit_holding():
    user_id = session.get('user_id')
    data = request.json or {}
    account_id = data.get('account_id')
    asset_id = data.get('asset_id')
    notes = data.get('notes')
    try:
        new_qty = float(data.get('quantity', 0.0))
        new_cost = float(data.get('average_cost', 0.0))
    except (ValueError, TypeError):
        return jsonify({"error": "Quantity dan Average Cost harus berupa angka valid."}), 400

    if not account_id or not asset_id or new_qty <= 0 or new_cost <= 0:
        return jsonify({"error": "Data edit tidak valid. Account ID, Asset ID, Quantity, dan Average Cost wajib diisi."}), 400

    acc_info = get_account_by_id(account_id)
    if not acc_info or acc_info.get("user_id") != user_id:
        return jsonify({"error": "Akses ditolak: Account ID tidak ditemukan atau bukan milik Anda."}), 403

    try:
        result = edit_holding_position(account_id, asset_id, new_qty, new_cost, notes=notes)
        return jsonify(result)
    except Exception as e:
        logger.error(f"Error editing W-V10 holding for user {user_id}: {e}")
        return jsonify({"error": str(e)}), 500


# W-V19: Liabilities & Beban Kepemilikan API Endpoints
def _check_user_owns_holding(user_id: int, holding_id: int) -> bool:
    from database.db import get_db_connection
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        """
        SELECT h.id FROM holdings h
        JOIN accounts a ON h.account_id = a.id
        WHERE h.id = ? AND a.user_id = ?
        """,
        (holding_id, user_id),
    )
    row = cursor.fetchone()
    conn.close()
    return bool(row)


def _check_user_owns_liability(user_id: int, liability_id: int) -> bool:
    from database.db import get_db_connection
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        """
        SELECT l.id FROM liabilities l
        JOIN holdings h ON l.holding_id = h.id
        JOIN accounts a ON h.account_id = a.id
        WHERE l.id = ? AND a.user_id = ?
        """,
        (liability_id, user_id),
    )
    row = cursor.fetchone()
    conn.close()
    return bool(row)


@app.route('/api/portfolio/v10/liabilities', methods=['GET'])
@login_required
def api_v10_get_liabilities():
    user_id = session.get('user_id')
    holding_id_arg = request.args.get('holding_id')
    if not holding_id_arg or not holding_id_arg.isdigit():
        return jsonify({"error": "holding_id parameter wajib diisi."}), 400
    holding_id = int(holding_id_arg)
    if not _check_user_owns_holding(user_id, holding_id):
        return jsonify({"error": "Akses ditolak: Holding ID tidak ditemukan atau bukan milik Anda."}), 403
    try:
        from modules.portfolio_core.liability_engine import get_liabilities_for_holding
        liabilities = get_liabilities_for_holding(holding_id)
        return jsonify({"success": True, "holding_id": holding_id, "liabilities": liabilities})
    except Exception as e:
        logger.error(f"Error fetching liabilities for holding {holding_id}: {e}")
        return jsonify({"error": str(e)}), 500


@app.route('/api/portfolio/v10/liabilities/add', methods=['POST'])
@login_required
def api_v10_add_liability():
    user_id = session.get('user_id')
    data = request.json or {}
    holding_id = data.get('holding_id')
    liability_type = data.get('liability_type')
    try:
        outstanding_balance = float(data.get('outstanding_balance', 0.0))
        monthly_payment = float(data.get('monthly_payment', 0.0))
        interest_rate = float(data.get('interest_rate')) if data.get('interest_rate') is not None and str(data.get('interest_rate')).strip() != '' else None
    except (ValueError, TypeError):
        return jsonify({"error": "Nilai numerik tidak valid."}), 400

    if not holding_id or not liability_type or outstanding_balance < 0:
        return jsonify({"error": "Data liability tidak valid. holding_id, liability_type, dan outstanding_balance (>= 0) wajib diisi."}), 400

    if not _check_user_owns_holding(user_id, holding_id):
        return jsonify({"error": "Akses ditolak: Holding ID tidak ditemukan atau bukan milik Anda."}), 403

    try:
        from modules.portfolio_core.liability_engine import add_liability
        liability_id = add_liability(
            holding_id=holding_id,
            liability_type=liability_type,
            outstanding_balance=outstanding_balance,
            monthly_payment=monthly_payment,
            interest_rate=interest_rate,
            due_date=data.get('due_date'),
            notes=data.get('notes'),
        )
        return jsonify({"success": True, "liability_id": liability_id})
    except Exception as e:
        logger.error(f"Error adding liability for user {user_id}: {e}")
        return jsonify({"error": str(e)}), 500


@app.route('/api/portfolio/v10/liabilities/update', methods=['POST'])
@login_required
def api_v10_update_liability():
    user_id = session.get('user_id')
    data = request.json or {}
    liability_id = data.get('liability_id')
    if not liability_id or not _check_user_owns_liability(user_id, liability_id):
        return jsonify({"error": "Akses ditolak: Liability ID tidak ditemukan atau bukan milik Anda."}), 403

    try:
        outstanding_balance = float(data.get('outstanding_balance')) if data.get('outstanding_balance') is not None else None
        monthly_payment = float(data.get('monthly_payment')) if data.get('monthly_payment') is not None else None
        interest_rate = float(data.get('interest_rate')) if data.get('interest_rate') is not None and str(data.get('interest_rate')).strip() != '' else None
    except (ValueError, TypeError):
        return jsonify({"error": "Nilai numerik tidak valid."}), 400

    try:
        from modules.portfolio_core.liability_engine import update_liability
        success = update_liability(
            liability_id=liability_id,
            outstanding_balance=outstanding_balance,
            monthly_payment=monthly_payment,
            interest_rate=interest_rate,
            due_date=data.get('due_date'),
            notes=data.get('notes'),
        )
        return jsonify({"success": success})
    except Exception as e:
        logger.error(f"Error updating liability {liability_id}: {e}")
        return jsonify({"error": str(e)}), 500


@app.route('/api/portfolio/v10/liabilities/delete', methods=['POST'])
@login_required
def api_v10_delete_liability():
    user_id = session.get('user_id')
    data = request.json or {}
    liability_id = data.get('liability_id')
    if not liability_id or not _check_user_owns_liability(user_id, liability_id):
        return jsonify({"error": "Akses ditolak: Liability ID tidak ditemukan atau bukan milik Anda."}), 403

    try:
        from modules.portfolio_core.liability_engine import delete_liability
        success = delete_liability(liability_id)
        return jsonify({"success": success})
    except Exception as e:
        logger.error(f"Error deleting liability {liability_id}: {e}")
        return jsonify({"error": str(e)}), 500


# W-V20: Future Value Projection Endpoints
@app.route('/api/portfolio/v10/holdings/<int:holding_id>/projection', methods=['GET'])
@login_required
def api_v10_get_holding_projection(holding_id: int):
    user_id = session.get('user_id')
    if not _check_user_owns_holding(user_id, holding_id):
        return jsonify({"error": "Akses ditolak: Holding ID tidak ditemukan atau bukan milik Anda."}), 403

    try:
        years_arg = request.args.get('years', default='1,5,10,20')
        years_list = [int(y.strip()) for y in years_arg.split(',') if y.strip().isdigit()]
        if not years_list:
            years_list = [1, 5, 10, 20]
        data = get_holding_projection(holding_id, years_list=years_list)
        return jsonify(data)
    except Exception as e:
        logger.error(f"Error fetching holding projection for holding {holding_id}: {e}")
        return jsonify({"error": str(e)}), 500


@app.route('/api/portfolio/v10/holdings/<int:holding_id>/growth-rate', methods=['POST'])
@login_required
def api_v10_set_holding_growth_rate(holding_id: int):
    user_id = session.get('user_id')
    if not _check_user_owns_holding(user_id, holding_id):
        return jsonify({"error": "Akses ditolak: Holding ID tidak ditemukan atau bukan milik Anda."}), 403

    data = request.json or {}
    raw_rate = data.get('growth_rate')
    try:
        if raw_rate is not None and str(raw_rate).strip() != '':
            rate = float(raw_rate)
            # If rate is passed as percentage (e.g. 5.0 for 5%), convert to decimal
            if abs(rate) > 1.0:
                rate = rate / 100.0
        else:
            rate = None
    except (ValueError, TypeError):
        return jsonify({"error": "Nilai growth_rate tidak valid."}), 400

    try:
        success = set_custom_growth_rate(holding_id, rate)
        proj = get_holding_projection(holding_id)
        return jsonify({"success": success, "projection": proj})
    except Exception as e:
        logger.error(f"Error setting custom growth rate for holding {holding_id}: {e}")
        return jsonify({"error": str(e)}), 500


@app.route('/api/portfolio/v10/projections/net-worth', methods=['GET'])
@login_required
def api_v10_get_net_worth_projection():
    user_id = session.get('user_id')
    years = request.args.get('years', default=10, type=int)
    if years <= 0:
        years = 10
    try:
        data = get_portfolio_net_worth_projection(user_id, years=years)
        return jsonify(data)
    except Exception as e:
        logger.error(f"Error calculating net worth projection for user {user_id}: {e}")
        return jsonify({"error": str(e)}), 500


@app.route('/api/portfolio/v10/accounts', methods=['GET'])
@login_required
def api_v10_get_accounts():
    user_id = session.get('user_id')
    try:
        accounts = get_user_accounts(user_id, active_only=True)
        return jsonify({"success": True, "accounts": accounts})
    except Exception as e:
        logger.error(f"Error fetching W-V10 accounts for user {user_id}: {e}")
        return jsonify({"error": str(e)}), 500

@app.route('/api/portfolio/v10/accounts/add', methods=['POST'])
@login_required
def api_v10_add_account():
    user_id = session.get('user_id')
    data = request.json or {}
    account_type = data.get('account_type', 'EQUITY_BROKER')
    institution_name = data.get('institution_name', '').strip()
    account_number = data.get('account_number', '').strip()
    currency = data.get('currency', 'IDR')

    if not institution_name:
        return jsonify({"error": "Nama institusi wajib diisi."}), 400

    try:
        acc = create_account(
            user_id=user_id,
            account_type=account_type,
            institution_name=institution_name,
            account_number=account_number,
            currency=currency
        )
        return jsonify({"success": True, "account": acc})
    except Exception as e:
        logger.error(f"Error adding W-V10 account: {e}")
        return jsonify({"error": str(e)}), 500

@app.route('/api/portfolio/v10/transactions', methods=['GET'])
@login_required
def api_v10_get_transactions():
    user_id = session.get('user_id')
    try:
        accounts = get_user_accounts(user_id, active_only=True)
        all_txs = []
        for acc in accounts:
            txs = get_account_transactions(acc["id"], limit=5000)
            for t in txs:
                t["institution_name"] = acc.get("institution_name", "")
                t["account_type"] = acc.get("account_type", "")
                all_txs.append(t)

        all_txs.sort(key=lambda x: str(x.get("transaction_date", "") or x.get("created_at", "")), reverse=True)
        return jsonify({"success": True, "count": len(all_txs), "transactions": all_txs})
    except Exception as e:
        logger.error(f"Error fetching W-V10 transactions for user {user_id}: {e}")
        return jsonify({"error": str(e)}), 500

@app.route('/api/portfolio/v10/transactions/add', methods=['POST'])
@login_required
def api_v10_add_transaction():
    user_id = session.get('user_id')
    data = request.json or {}
    account_id = data.get('account_id')
    tx_type = data.get('transaction_type', 'BUY').upper()
    symbol = data.get('symbol', '').strip().upper()
    asset_class = data.get('asset_class', 'EQUITY').upper()
    asset_name = data.get('asset_name', symbol)
    asset_id = data.get('asset_id')
    qty = float(data.get('quantity', 0.0))
    price = float(data.get('price', 0.0))
    amount = float(data.get('amount', qty * price))
    fee = float(data.get('fee', 0.0))
    tax = float(data.get('tax', 0.0))
    notes = data.get('notes', '')

    raw_tx_date = data.get('transaction_date')
    transaction_date = None
    if raw_tx_date is not None and str(raw_tx_date).strip():
        raw_tx_str = str(raw_tx_date).strip()
        try:
            if len(raw_tx_str) < 10:
                return jsonify({"error": "Format transaction_date tidak valid. Gunakan format YYYY-MM-DD."}), 400

            parsed_date = datetime.datetime.strptime(raw_tx_str[:10], "%Y-%m-%d").date()

            if len(raw_tx_str) > 10:
                time_delim = raw_tx_str[10]
                if time_delim in (' ', 'T'):
                    try:
                        dt_full = datetime.datetime.fromisoformat(raw_tx_str.replace("Z", ""))
                        parsed_date = dt_full.date()
                    except Exception:
                        return jsonify({"error": "Format transaction_date tidak valid. Gunakan format YYYY-MM-DD."}), 400
                else:
                    return jsonify({"error": "Format transaction_date tidak valid. Gunakan format YYYY-MM-DD."}), 400

            if parsed_date > datetime.date.today():
                return jsonify({"error": "Tanggal transaksi tidak boleh di masa depan."}), 400

            transaction_date = raw_tx_str
        except (ValueError, TypeError):
            return jsonify({"error": "Format transaction_date tidak valid. Gunakan format YYYY-MM-DD."}), 400

    if account_id:
        acc_info = get_account_by_id(account_id)
        if not acc_info or acc_info.get("user_id") != user_id:
            logger.warning(f"IDOR Attempt blocked: User {user_id} tried to modify Account {account_id}")
            return jsonify({"error": "Akses ditolak: Account ID tidak ditemukan atau bukan milik Anda."}), 403
    else:
        # Match user account by asset class or auto-create appropriate account type
        target_account_type = "EQUITY_BROKER"
        inst_name = "BCA Sekuritas"
        if asset_class == "CRYPTO":
            target_account_type = "CRYPTO_EXCHANGE"
            inst_name = "Indodax Exchange"
        elif asset_class in ["DEPOSIT", "FOREX"]:
            target_account_type = "BANK_DEPOSIT"
            inst_name = "BCA Wealth Management"
        elif asset_class in PHYSICAL_ASSET_CLASSES:
            target_account_type = "PHYSICAL_ASSET"
            inst_name = "Aset Fisik Pribadi"

        user_accs = get_user_accounts(user_id)
        matching = [a for a in user_accs if a.get("account_type") == target_account_type]
        if matching:
            account_id = matching[0]["id"]
        elif user_accs:
            account_id = user_accs[0]["id"]
        else:
            acc = create_account(user_id, target_account_type, inst_name)
            account_id = acc["id"]

    try:
        if not asset_id and symbol and tx_type in ['BUY', 'SELL', 'DIVIDEND', 'SPLIT', 'BONUS', 'CORPORATE_ACTION']:
            asset = get_or_create_asset(symbol, asset_class=asset_class, name=asset_name)
            asset_id = asset["id"]

        if asset_id and price > 0:
            update_asset_price(asset_id, price)

        # Validation for SELL: ensure user owns sufficient quantity
        if tx_type == "SELL" and asset_id and account_id:
            current_holdings = get_account_holdings(account_id)
            matching_h = [h for h in current_holdings if h.get("asset_id") == asset_id]
            current_qty = matching_h[0]["quantity"] if matching_h else 0.0
            if qty > (current_qty + 1e-6):
                return jsonify({
                    "error": f"Jumlah penjualan ({qty}) melebihi kepemilikan aset saat ini ({current_qty})."
                }), 400

        tx = record_transaction(
            account_id=account_id,
            transaction_type=tx_type,
            asset_id=asset_id,
            quantity=qty,
            price=price,
            amount=amount,
            fee=fee,
            tax=tax,
            transaction_date=transaction_date,
            notes=notes
        )

        # Update cash balance for cash inflows (DEPOSIT, DIVIDEND, INTEREST, COUPON) & outflows (WITHDRAWAL)
        if tx_type in ["DEPOSIT", "DIVIDEND", "INTEREST", "COUPON"]:
            acc_info = get_account_by_id(account_id)
            curr_cash = float(acc_info.get("cash_balance") or 0.0)
            update_cash_balance(account_id, curr_cash + amount)
        elif tx_type == "WITHDRAWAL":
            acc_info = get_account_by_id(account_id)
            curr_cash = float(acc_info.get("cash_balance") or 0.0)
            if amount > (curr_cash + 1e-6):
                return jsonify({"error": f"Jumlah penarikan (Rp {amount:,.0f}) melebihi saldo kas yang tersedia (Rp {curr_cash:,.0f})."}), 400
            update_cash_balance(account_id, max(0.0, curr_cash - amount))

        # Recalculate holdings
        update_account_holdings(account_id)

        # W-V18: stamp initial valuation timestamp for physical assets (no live price feed)
        if tx_type == "BUY" and asset_id and asset_class in PHYSICAL_ASSET_CLASSES:
            mark_holding_valued(account_id, asset_id)

        # Create portfolio snapshots: both account-specific and total portfolio (account_id=None)
        create_portfolio_snapshot(user_id, account_id=account_id)
        create_portfolio_snapshot(user_id, account_id=None)

        return jsonify({"success": True, "transaction": tx})
    except Exception as e:
        logger.error(f"Error recording W-V10 transaction: {e}")
        return jsonify({"error": str(e)}), 500

# ==============================================================================
# LEGACY PORTFOLIO API ENDPOINTS (DEPRECATED — Replaced by /api/portfolio/v10/*)
# Retained for backwards compatibility; do not delete until next phase review.
# ==============================================================================

@app.route('/api/portfolio/stats')
def api_portfolio_stats():
    # DEPRECATED: Use /api/portfolio/v10/overview instead
    try:
        stats = calculate_portfolio_stats()
        return jsonify(stats)
    except Exception as e:
        logger.error(f"Error calculating portfolio stats: {e}")
        return jsonify({"error": str(e)}), 500

@app.route('/api/portfolio/chart')
def api_portfolio_chart():
    period = request.args.get('period', '1M')
    try:
        chart_data = get_historical_equity_curve(period)
        return jsonify(chart_data)
    except Exception as e:
        logger.error(f"Error generating portfolio chart: {e}")
        return jsonify({"error": str(e)}), 500

@app.route('/api/portfolio/ai-summary')
def api_portfolio_ai_summary():
    try:
        summary = generate_ai_portfolio_summary()
        return jsonify({"summary": summary})
    except Exception as e:
        logger.error(f"Error generating AI portfolio summary: {e}")
        return jsonify({"summary": "AI summary currently unavailable."})

@app.route('/api/portfolio/update-cash', methods=['POST'])
def api_portfolio_update_cash():
    try:
        data = request.json or {}
        field = data.get('field')
        value = data.get('value')
        buy_date = data.get('buy_date', '').strip()
        
        if field not in ['rdn_balance', 'forex_usd_value', 'forex_usd'] or value is None:
            return jsonify({"error": "Invalid fields"}), 400
            
        p = get_portfolio()
        if field == 'rdn_balance':
            p['rdn_balance'] = float(value)
            if 'rdn_name' in data and data['rdn_name']:
                p['rdn_name'] = str(data['rdn_name']).strip()
            if 'rdn_yield' in data and data['rdn_yield'] is not None:
                p['rdn_yield'] = float(data['rdn_yield'])
            if buy_date:
                p['rdn_buy_date'] = buy_date
        elif field in ['forex_usd', 'forex_usd_value']:
            p['forex_usd_value'] = float(value)
            if buy_date:
                p['forex_buy_date'] = buy_date
        else:
            p[field] = float(value)
        save_portfolio(p)
        return jsonify({"success": True})
    except Exception as e:
        logger.error(f"Error updating cash balance: {e}")
        return jsonify({"error": str(e)}), 500

@app.route('/api/portfolio/add-asset', methods=['POST'])
def api_portfolio_add_asset():
    try:
        data = request.json or {}
        category = data.get('category', 'Equity').strip()
        name = data.get('name', '').strip().upper()
        qty = float(data.get('qty', 0))
        price = float(data.get('price', 0))
        apy = float(data.get('apy', 0))
        expiry = data.get('expiry', '').strip()
        buy_date = data.get('buy_date', '').strip() or datetime.now().strftime("%Y-%m-%d")
        
        if not name:
            return jsonify({"error": "Asset name is required"}), 400
            
        p = get_portfolio()
        
        if category == 'Equity':
            exists = False
            if "stocks" not in p: p["stocks"] = []
            for s in p.get("stocks", []):
                if s.get("ticker").upper() == name:
                    s["shares"] = qty
                    s["avg_price"] = price
                    if buy_date: s["buy_date"] = buy_date
                    exists = True
                    break
            if not exists:
                p["stocks"].append({"ticker": name, "shares": qty, "avg_price": price, "buy_date": buy_date})
                
        elif category == 'Crypto':
            exists = False
            if "crypto" not in p: p["crypto"] = []
            for c in p.get("crypto", []):
                if c.get("ticker").upper() == name:
                    c["shares"] = qty
                    c["avg_price"] = price
                    if buy_date: c["buy_date"] = buy_date
                    exists = True
                    break
            if not exists:
                p["crypto"].append({"ticker": name, "shares": qty, "avg_price": price, "buy_date": buy_date})
                
        elif category == 'Valas':
            p["forex_usd_value"] = qty
            if buy_date: p["forex_buy_date"] = buy_date
            
        elif category == 'RDN':
            rdn_name_val = name if name and name != 'RDN' else 'BCA RDN Cash'
            exists = False
            if "rdn_accounts" not in p: p["rdn_accounts"] = []
            for r in p.get("rdn_accounts", []):
                if r.get("name", "").strip().upper() == rdn_name_val.upper():
                    r["balance"] = qty
                    r["apy"] = price
                    if buy_date: r["buy_date"] = buy_date
                    exists = True
                    break
            if not exists:
                p["rdn_accounts"].append({
                    "name": rdn_name_val,
                    "balance": qty,
                    "apy": price,
                    "buy_date": buy_date
                })
            p["rdn_balance"] = sum(float(r.get("balance", 0)) for r in p.get("rdn_accounts", []))
            
        elif category == 'Sukuk':
            exists = False
            if "bonds" not in p: p["bonds"] = []
            for b in p.get("bonds", []):
                if b.get("name").upper() == name:
                    b["value"] = qty
                    b["coupon_rate"] = apy
                    b["expiry"] = expiry
                    if buy_date: b["buy_date"] = buy_date
                    exists = True
                    break
            if not exists:
                p["bonds"].append({"name": name, "value": qty, "coupon_rate": apy, "expiry": expiry, "buy_date": buy_date})
                
        elif category == 'Deposito':
            exists = False
            if "deposits" not in p: p["deposits"] = []
            for d in p.get("deposits", []):
                if d.get("bank").upper() == name:
                    d["value"] = qty
                    d["apy"] = apy
                    if buy_date: d["buy_date"] = buy_date
                    exists = True
                    break
            if not exists:
                p["deposits"].append({"bank": name, "value": qty, "apy": apy, "buy_date": buy_date})
                
        save_portfolio(p)
        return jsonify({"success": True})
    except Exception as e:
        logger.error(f"Error adding asset: {e}")
        return jsonify({"error": str(e)}), 500

@app.route('/api/portfolio/remove-asset', methods=['POST'])
def api_portfolio_remove_asset():
    try:
        data = request.json or {}
        category = data.get('category', '').strip()
        name = data.get('name', '').strip().upper()
        
        if not category or not name:
            return jsonify({"error": "Category and Name required"}), 400
            
        p = get_portfolio()
        
        if category == 'Equity':
            p["stocks"] = [s for s in p.get("stocks", []) if s.get("ticker").upper() != name]
        elif category == 'Crypto':
            p["crypto"] = [c for c in p.get("crypto", []) if c.get("ticker").upper() != name]
        elif category == 'Sukuk':
            p["bonds"] = [b for b in p.get("bonds", []) if b.get("name").upper() != name]
        elif category == 'Deposito':
            p["deposits"] = [d for d in p.get("deposits", []) if d.get("bank").upper() != name]
        elif category == 'RDN':
            if "rdn_accounts" in p and p["rdn_accounts"]:
                p["rdn_accounts"] = [r for r in p.get("rdn_accounts", []) if r.get("name", "").strip().upper() != name]
                p["rdn_balance"] = sum(float(r.get("balance", 0)) for r in p.get("rdn_accounts", []))
            else:
                p["rdn_balance"] = 0.0
        elif category == 'Valas':
            p["forex_usd_value"] = 0.0
            
        save_portfolio(p)
        return jsonify({"success": True})
    except Exception as e:
        logger.error(f"Error removing asset: {e}")
        return jsonify({"error": str(e)}), 500

@app.route('/api/portfolio/add-equity', methods=['POST'])
def api_portfolio_add_equity():
    # Backward compatibility redirect
    data = request.json or {}
    ticker = data.get('ticker', '').strip().upper()
    shares = data.get('shares', 0)
    avg_price = data.get('avg_price', 0)
    
    # Forward to unified handler
    request.json = {
        "category": "Equity",
        "name": ticker,
        "qty": float(shares),
        "price": float(avg_price)
    }
    return api_portfolio_add_asset()

@app.route('/api/portfolio/remove-equity', methods=['POST'])
def api_portfolio_remove_equity():
    # Backward compatibility redirect
    data = request.json or {}
    ticker = data.get('ticker', '').strip().upper()
    
    request.json = {
        "category": "Equity",
        "name": ticker
    }
    return api_portfolio_remove_asset()

def fetch_macro_market_news():
    query = "IHSG OR saham OR bursa efek indonesia OR perbankan"
    encoded_query = urllib.parse.quote(query)
    url = f"https://news.google.com/rss/search?q={encoded_query}&hl=id&gl=ID&ceid=ID:id"
    try:
        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req, timeout=6) as response:
            xml_data = response.read()
        root = ET.fromstring(xml_data)
        items = []
        for item in root.findall('.//item')[:3]:
            title = item.find('title').text if item.find('title') is not None else ""
            link = item.find('link').text if item.find('link') is not None else ""
            pub_date = item.find('pubDate').text if item.find('pubDate') is not None else ""
            source_el = item.find('source')
            source = source_el.text if source_el is not None else "Berita Pasar"
            clean_title = title
            if " - " in title:
                parts = title.rsplit(" - ", 1)
                clean_title = parts[0]
                if not source or source == "Google News":
                    source = parts[1]
            
            lower_t = clean_title.lower()
            if any(w in lower_t for w in ['bi', 'suku bunga', 'inflasi', 'fed', 'rupiah', 'ekonomi']):
                cat = "MACRO"
            elif any(w in lower_t for w in ['bank', 'bbca', 'bbri', 'bmri', 'bbni']):
                cat = "BANKING"
            elif any(w in lower_t for w in ['emas', 'minyak', 'batu bara', 'nikel', 'komoditas', 'adro', 'ptba', 'energi']):
                cat = "COMMODITY"
            elif any(w in lower_t for w in ['goto', 'tech', 'tlkm', 'bukalapak', 'digital']):
                cat = "TECH"
            else:
                cat = "MARKET"
                
            items.append({
                "title": clean_title,
                "url": link,
                "provider": source,
                "category": cat,
                "pub_date": "Hari ini"
            })
        return items if items else _get_fallback_macro_news()
    except Exception as e:
        logger.warning(f"Failed to fetch macro news: {e}")
        return _get_fallback_macro_news()

def _get_fallback_macro_news():
    return [
        {"title": "BI Tahan Suku Bunga Acuan, Sektor Perbankan Diprediksi Solid.", "url": "https://www.cnbcindonesia.com/market", "provider": "CNBC Indonesia", "category": "MACRO", "pub_date": "Hari ini"},
        {"title": "Harga Komoditas Global Naik, Emiten Energi Menjadi Incaran Asing.", "url": "https://investasi.kontan.co.id", "provider": "Kontan", "category": "COMMODITY", "pub_date": "Hari ini"},
        {"title": "Sentimen Pasar Positif, Aliran Dana Asing Mulai Masuk ke IHSG.", "url": "https://market.bisnis.com", "provider": "Bisnis.com", "category": "MARKET", "pub_date": "Hari ini"}
    ]

def get_dashboard_sector_performance():
    cache_key = "DASHBOARD_SECTORS"
    cached = analysis_cache.get_dict(cache_key)
    if cached and "sectors" in cached:
        return cached["sectors"]
    
    sectors = [
        {"name": "Financials", "change": "+1.2%", "val": 1.2, "trend": "BULLISH"},
        {"name": "Energy", "change": "+2.1%", "val": 2.1, "trend": "BULLISH"},
        {"name": "Basic Materials", "change": "+0.9%", "val": 0.9, "trend": "BULLISH"},
        {"name": "Consumer Non-Cyclical", "change": "+0.6%", "val": 0.6, "trend": "BULLISH"},
        {"name": "Technology", "change": "+0.4%", "val": 0.4, "trend": "BULLISH"},
        {"name": "Healthcare", "change": "-0.2%", "val": -0.2, "trend": "BEARISH"},
        {"name": "Industrials", "change": "+1.1%", "val": 1.1, "trend": "BULLISH"},
        {"name": "Infrastructures", "change": "+0.3%", "val": 0.3, "trend": "BULLISH"},
        {"name": "Properties & Real Estate", "change": "-0.5%", "val": -0.5, "trend": "BEARISH"},
        {"name": "Consumer Cyclical", "change": "-0.3%", "val": -0.3, "trend": "BEARISH"}
    ]
    
    try:
        sec_map = {
            "Financials": "BBCA.JK", "Energy": "ADRO.JK", "Basic Materials": "MDKA.JK",
            "Consumer Non-Cyclical": "ICBP.JK", "Technology": "GOTO.JK", "Healthcare": "KLBF.JK",
            "Industrials": "ASII.JK", "Infrastructures": "TLKM.JK", "Properties & Real Estate": "PWON.JK", "Consumer Cyclical": "ACES.JK"
        }
        df_sec = yf.download(list(sec_map.values()), period="5d", group_by="ticker", auto_adjust=True, progress=False)
        if not df_sec.empty:
            computed_sectors = []
            for s_name, s_ticker in sec_map.items():
                if s_ticker in df_sec and len(df_sec[s_ticker].dropna()) >= 2:
                    s_df = df_sec[s_ticker].dropna()
                    c_now = float(s_df["Close"].iloc[-1])
                    c_prev = float(s_df["Close"].iloc[-2])
                    ret_pct = round(((c_now - c_prev) / c_prev) * 100, 1)
                    chg_str = f"{'+' if ret_pct >= 0 else ''}{ret_pct}%"
                    computed_sectors.append({
                        "name": s_name,
                        "change": chg_str,
                        "val": ret_pct,
                        "trend": "BULLISH" if ret_pct >= 0 else "BEARISH"
                    })
            if computed_sectors:
                sectors = computed_sectors
    except Exception as e:
        logger.warning(f"Sector computation fallback: {e}")
        
    analysis_cache.set_dict(cache_key, {"sectors": sectors})
    return sectors

@app.route('/api/dashboard')
def dashboard():
    # Default top bluechips
    default_watchlist = [
        "BBCA", "BBRI", "BMRI", "BBNI", "ASII", 
        "TLKM", "ADRO", "BIRD", "AMMN", "ICBP", 
        "INDF", "PGAS", "UNVR", "GOTO", "MDKA"
    ]
    
    # Run multithreaded scanner
    top_picks = scan_watchlist(default_watchlist)
    market = calculate_market_regime(force_refresh=False)
    
    # Calculate Fear & Greed based on IHSG RSI and Market Score
    ihsg_rsi = market.get("ihsg_rsi", 50)
    market_score = market.get("market_score", 50)
    market_health = market.get("market_health", 75)
    
    fg_value = int((ihsg_rsi + market_score) / 2)
    if fg_value >= 80:
        fg_label = "EXTREME GREED"
    elif fg_value >= 60:
        fg_label = "GREED"
    elif fg_value <= 20:
        fg_label = "EXTREME FEAR"
    elif fg_value <= 40:
        fg_label = "FEAR"
    else:
        fg_label = "NEUTRAL"
        
    summary = {
        "STRONG BUY": 0,
        "BUY": 0,
        "ACCUMULATE": 0,
        "HOLD": 0,
        "WAIT": 0,
        "AVOID": 0
    }
    
    for pick in top_picks:
        rec = pick.get("recommendation", "WAIT")
        if rec in summary:
            summary[rec] += 1
            
    top_10 = top_picks[:10]
    
    sectors = get_dashboard_sector_performance()
    news = fetch_macro_market_news()
    
    regime = market.get("market_regime", "SIDEWAYS / RECOVERY")
    ihsg_price = market.get("ihsg_price", 7100.0)
    ihsg_1d = market.get("ihsg_1d", 0.0)
    top_sec = sectors[0]["name"] if sectors else "Financials"
    
    ai_narrative = (
        f"IHSG tercatat di level {ihsg_price:,.2f} ({'+' if ihsg_1d >= 0 else ''}{ihsg_1d}%) dalam fase {regime} "
        f"dengan Market Health Score {market_health}/100. Sektor {top_sec} memimpin pergerakan pasar. "
        f"Strategi institusional: prioritaskan akumulasi pada saham bernilai wajar dan perhatikan area support kunci."
    )
    
    return jsonify({
        "market_overview": {
            "ihsg_price": ihsg_price,
            "ihsg_change_pts": market.get("ihsg_change_pts", 0.0),
            "ihsg_1d": ihsg_1d,
            "ihsg_trend": "BULLISH" if market.get("market_strength", "") in ["STRONG", "VERY STRONG"] else ("SIDEWAYS" if market.get("market_strength", "") == "MODERATE" else "BEARISH"),
            "market_regime": regime,
            "market_health": market_health,
            "fear_and_greed_label": fg_label,
            "fear_and_greed_value": fg_value,
            "high_52w": market.get("ihsg_high_52w", 0),
            "low_52w": market.get("ihsg_low_52w", 0)
        },
        "sector_performance": sectors,
        "news": news,
        "ai_narrative": ai_narrative,
        "top_picks": top_10,
        "watchlist_summary": {
            "total": len(top_picks),
            "counts": summary
        }
    })

@app.route('/api/market-intelligence')
def market_intelligence():
    """
    Returns data for the Market Intelligence view.
    Cached for 10 minutes because this endpoint does a synchronous batch
    yfinance download of 36+ tickers, which is slow and prone to intermittent
    Yahoo Finance failures/rate-limiting on every click. On a fresh failure,
    stale cache (if any) is served instead of a hard 500.
    """
    import time
    cache_key = "MARKET_INTELLIGENCE"
    cached_data = analysis_cache.get_dict(cache_key)
    cache_is_fresh = False
    if cached_data:
        filepath = analysis_cache._get_path(cache_key, "json")
        if os.path.exists(filepath):
            file_age_hours = (time.time() - os.path.getmtime(filepath)) / 3600.0
            cache_is_fresh = file_age_hours <= (10 / 60.0)

    if cache_is_fresh and not request.args.get('cb'):
        return jsonify(cached_data)

    try:
        data = generate_market_intelligence()
        if "error" in data:
            if cached_data:
                logger.warning(f"Market intelligence generation returned error, serving stale cache: {data.get('error')}")
                return jsonify(cached_data)
            return jsonify(data), 500
        analysis_cache.set_dict(cache_key, data)
        return jsonify(data)
    except Exception as e:
        import traceback
        traceback.print_exc()
        if cached_data:
            logger.warning(f"Market intelligence generation raised an exception, serving stale cache: {e}")
            return jsonify(cached_data)
        return jsonify({"error": f"Failed to generate market intelligence: {str(e)}"}), 500

def _current_user_id():
    return session.get('user_id') or (session.get('user', {}).get('id') if isinstance(session.get('user'), dict) else None)

@app.route('/api/watchlist', methods=['GET'])
@login_required
def api_get_watchlist():
    return jsonify(get_watchlist(_current_user_id()))

@app.route('/api/watchlist/add', methods=['POST'])
@login_required
def api_add_watchlist():
    data = request.json
    ticker = data.get('ticker')
    if not ticker:
        return jsonify({"error": "Ticker required"}), 400
    return jsonify(add_ticker(_current_user_id(), ticker))

@app.route('/api/watchlist/remove', methods=['POST'])
@login_required
def api_remove_watchlist():
    data = request.json
    ticker = data.get('ticker')
    if not ticker:
        return jsonify({"error": "Ticker required"}), 400
    return jsonify(remove_ticker(_current_user_id(), ticker))

@app.route('/api/watchlist/scan', methods=['GET'])
@login_required
def api_scan_watchlist():
    try:
        return jsonify(scan_and_alert(_current_user_id()))
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({"error": f"Failed to scan watchlist: {str(e)}"}), 500

@app.route('/api/analyze')
def analyze():
    ticker_input = request.args.get('ticker', '').strip().upper()
    if not ticker_input:
        return jsonify({"error": "Ticker tidak boleh kosong"}), 400

    ticker = ticker_input
    if "." not in ticker_input:
        ticker = ticker_input + ".JK"

    # 15-minute TTL caching check
    cache_key = f"ANALYSIS_{ticker}"
    cached_data = analysis_cache.get_dict(cache_key)
    if cached_data and not request.args.get('cb'):
        filepath = analysis_cache._get_path(cache_key, "json")
        if os.path.exists(filepath):
            import time
            file_age_hours = (time.time() - os.path.getmtime(filepath)) / 3600.0
            if file_age_hours <= 0.25:
                logger.info(f"Returning cached analysis for {ticker}")
                return jsonify(cached_data)

    try:

        try:
            stock = yf.Ticker(ticker)
            
            # Download data 1 tahun
            df = yf.download(
                ticker,
                period="1y",
                auto_adjust=True,
                progress=False
            )

            # Fallback ke ticker asli jika yfinance kosong (mungkin ticker US seperti AAPL, TSLA)
            if df.empty and "." not in ticker_input:
                ticker = ticker_input
                stock = yf.Ticker(ticker)
                df = yf.download(
                    ticker,
                    period="1y",
                    auto_adjust=True,
                    progress=False
                )
        except Exception as download_err:
            logger.error(f"Error downloading data for ticker {ticker}: {str(download_err)}")
            return jsonify({"error": f"Gagal mengunduh data pasar dari Yahoo Finance: {str(download_err)}"}), 503

        if df.empty:
            return jsonify({"error": f"Data saham untuk ticker '{ticker_input}' tidak ditemukan."}), 404

        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)

        try:
            from providers import YahooProvider
            provider = YahooProvider(cache=analysis_cache)
            info = provider.get_fundamental_data(ticker)
        except Exception as info_err:
            logger.error(f"Error fetching info for ticker {ticker}: {str(info_err)}")
            return jsonify({"error": f"Gagal mengambil informasi fundamental dari Yahoo Finance: {str(info_err)}"}), 503

        # Run analytical modules
        fundamental = calculate_fundamental(info)
        technical = calculate_technical(df)
        market = calculate_market_regime()
        fair_value = calculate_fair_value(info, technical.price)

        # Support & Resistance (Adaptive Structural) via shared module
        sr_data = calculate_support_resistance(df, technical.price, technical.ema20)
        support_1 = sr_data["support_1"]
        support_2 = sr_data["support_2"]
        resistance_1 = sr_data["resistance_1"]
        resistance_2 = sr_data["resistance_2"]

        # Risk Module
        risk = calculate_risk(technical.price, support_1, resistance_1, support_2, resistance_2)

        # Liquidity Stats (Turnover & Volume)
        daily_turnover_avg = float((df["Close"] * df["Volume"]).rolling(20, min_periods=1).mean().iloc[-1]) if "Volume" in df and "Close" in df else 0.0
        daily_volume_avg = float(df["Volume"].rolling(20, min_periods=1).mean().iloc[-1]) if "Volume" in df else 0.0

        # Final Scoring (Rebalanced 35/15/25/20/5 + Growth & Data Completeness)
        growth_score = fundamental.growth_score
        data_completeness = fundamental.data_completeness

        score = calculate_final_score(
            value_score=fundamental.value_score,
            technical_score=technical.technical_score,
            risk_score=risk.risk_score,
            market_score=market.get("market_score", 50),
            growth_score=growth_score,
            sentiment_score=50.0,
            max_score_used=fundamental.max_score,
            data_completeness=data_completeness,
            valuation_bonus=fair_value.valuation_bonus
        )

        final_score_with_bonus = score.final_score

        # Recommendation (with Liquidity Check Override & Dynamic Market Penalty)
        recommendation = generate_recommendation(
            final_score=final_score_with_bonus,
            technical_score=technical.technical_score,
            rr_ratio=risk.rr_ratio,
            trend=technical.trend,
            market_regime=market["market_regime"],
            daily_turnover_avg=daily_turnover_avg,
            daily_volume_avg=daily_volume_avg,
            market_score=market.get("market_score")
        )

        # Prepare chart data (120 trading days)
        chart_df = df.tail(120)
        chart_data = []
        for idx, row in chart_df.iterrows():
            # Handle NaN values to avoid JSON encoding issues
            ema20_val = row["EMA20"] if "EMA20" in row and not pd.isna(row["EMA20"]) else None
            ema50_val = row["EMA50"] if "EMA50" in row and not pd.isna(row["EMA50"]) else None
            ema200_val = row["EMA200"] if "EMA200" in row and not pd.isna(row["EMA200"]) else None

            chart_data.append({
                "date": idx.strftime("%Y-%m-%d"),
                "open": round(float(row["Open"]), 2) if not pd.isna(row["Open"]) else 0.0,
                "high": round(float(row["High"]), 2) if not pd.isna(row["High"]) else 0.0,
                "low": round(float(row["Low"]), 2) if not pd.isna(row["Low"]) else 0.0,
                "close": round(float(row["Close"]), 2) if not pd.isna(row["Close"]) else 0.0,
                "volume": int(row["Volume"]) if not pd.isna(row["Volume"]) else 0,
                "ema20": round(float(ema20_val), 2) if ema20_val else None,
                "ema50": round(float(ema50_val), 2) if ema50_val else None,
                "ema200": round(float(ema200_val), 2) if ema200_val else None,
            })

        # Process news and sentiment
        raw_news = stock.news or []
        yfinance_news = []
        for item in raw_news:
            if not isinstance(item, dict):
                continue
            content = item.get("content")
            if not isinstance(content, dict):
                content = {}
                
            title = content.get("title", "")
            summary = content.get("summary", "")
            
            if not content:
                title = item.get("title", "")
                summary = item.get("summary", "")
                pub_date = item.get("publisherDate", item.get("pubDate", ""))
                provider = item.get("publisher", item.get("provider", {}))
                provider_name = provider.get("displayName", "Yahoo Finance") if isinstance(provider, dict) else str(provider)
                url = item.get("link", item.get("url", ""))
                thumbnail_url = None
            else:
                pub_date = content.get("pubDate", content.get("displayTime", ""))
                provider = content.get("provider")
                provider_name = provider.get("displayName", "Yahoo Finance") if isinstance(provider, dict) else "Yahoo Finance"
                
                canonical_url = content.get("canonicalUrl")
                canonical_url = canonical_url if isinstance(canonical_url, dict) else {}
                click_url = content.get("clickThroughUrl")
                click_url = click_url if isinstance(click_url, dict) else {}
                url = canonical_url.get("url", click_url.get("url", ""))
                
                thumbnail_url = None
                thumbnail = content.get("thumbnail")
                if isinstance(thumbnail, dict):
                    resolutions = thumbnail.get("resolutions", [])
                    if resolutions and isinstance(resolutions, list) and len(resolutions) > 0 and isinstance(resolutions[0], dict):
                        thumbnail_url = resolutions[0].get("url")
            
            if title:
                yfinance_news.append({
                    "title": title,
                    "summary": summary,
                    "pub_date": pub_date,
                    "provider": provider_name,
                    "url": url,
                    "thumbnail": thumbnail_url
                })

        # Fetch Google News (incorporating CNBC, IDX, and other news portals)
        comp_name = info.get("longName", info.get("shortName", ticker_input))
        google_news = fetch_google_news(ticker_input, comp_name)

        # Combine news lists
        combined_news = yfinance_news + google_news

        # Build relevance keywords untuk filter berita
        relevance_keywords = build_relevance_keywords(ticker_input, ticker, comp_name)

        # Filter: hanya berita yang relevan dengan emiten
        combined_news = [
            item for item in combined_news
            if is_news_relevant(item.get("title", ""), item.get("summary", ""), ticker_input, comp_name)
        ]

        # Parse dates and sort combined news (newest first)
        def get_pub_datetime(item):
            date_str = item.get("pub_date", "")
            try:
                return date_parser.parse(date_str)
            except Exception:
                import datetime
                return datetime.datetime.now(datetime.timezone.utc)

        combined_news.sort(key=get_pub_datetime, reverse=True)

        # Deduplicate news by URL or normalized Title
        seen_urls = set()
        seen_titles = set()
        unique_news = []
        for item in combined_news:
            url = item["url"]
            title_norm = item["title"].lower().strip()
            if url in seen_urls or title_norm in seen_titles:
                continue
            seen_urls.add(url)
            seen_titles.add(title_norm)
            unique_news.append(item)

        # Select top 15 latest news
        final_news_list = unique_news[:15]

        # Analyze sentiments
        processed_news = []
        pos_count = 0
        neg_count = 0
        neu_count = 0

        for item in final_news_list:
            title = item["title"]
            summary = item.get("summary", "")
            sentiment, sentiment_score = analyze_sentiment(title, summary)
            
            if sentiment == "POSITIVE":
                pos_count += 1
            elif sentiment == "NEGATIVE":
                neg_count += 1
            else:
                neu_count += 1

            processed_news.append({
                "title": title,
                "summary": summary,
                "pub_date": item["pub_date"],
                "provider": item["provider"],
                "url": item["url"],
                "sentiment": sentiment,
                "sentiment_score": sentiment_score,
                "thumbnail": item["thumbnail"]
            })

        total_news = len(processed_news)
        if total_news > 0:
            pos_pct = round((pos_count / total_news) * 100)
            neg_pct = round((neg_count / total_news) * 100)
            neu_pct = round((neu_count / total_news) * 100)
        else:
            pos_pct, neg_pct, neu_pct = 0, 0, 0

        # Determine overall news sentiment label
        if pos_count > neg_count:
            sentiment_label = "CENDERUNG POSITIF"
        elif neg_count > pos_count:
            sentiment_label = "CENDERUNG NEGATIF"
        else:
            sentiment_label = "NETRAL / SEIMBANG"

        # Historical Trends
        historical_trend = calculate_historical_trends(df, fundamental.value_score, risk, days=30)
        
        support_res_dict = {
            "support_1": support_1,
            "support_2": support_2,
            "resistance_1": resistance_1,
            "resistance_2": resistance_2
        }

        # AI Explanation
        ai_exp = generate_explanation(
            ticker=ticker, 
            company_name=info.get("longName", info.get("shortName", ticker_input)), 
            recommendation=recommendation, 
            technical=technical, 
            risk=risk, 
            fair_value=fair_value, 
            fundamental=fundamental, 
            market=market, 
            support_resistance=support_res_dict
        )


        # Construct response data
        response_data = {
            "success": True,
            "ticker": ticker_input,
            "full_ticker": ticker,
            "company_name": info.get("longName", info.get("shortName", ticker_input)),
            "sector": info.get("sector", "N/A"),
            "industry": info.get("industry", "N/A"),
            "currency": info.get("currency", "IDR"),
            "data_quality_warning": info.get("data_quality_warning"),
            "fundamental": {
                "per": fundamental.per,
                "pbv": fundamental.pbv,
                "roe": fundamental.roe * 100 if fundamental.roe is not None else None,
                "debt": fundamental.debt,
                "dividend_pct": fundamental.dividend_pct,
                "value_score": fundamental.value_score
            },
            "technical": {
                "price": technical.price,
                "ema20": technical.ema20,
                "ema50": technical.ema50,
                "ema200": technical.ema200,
                "rsi": technical.rsi,
                "macd": technical.macd,
                "macd_signal": technical.macd_signal,
                "macd_hist": technical.macd_hist,
                "volume": technical.volume,
                "volume_ma20": technical.volume_ma20,
                "technical_score": technical.technical_score,
                "trend": technical.trend
            },
            "market": market,
            "fair_value": {
                "eps": fair_value.eps,
                "book_value": fair_value.book_value,
                "graham_value": fair_value.graham_value,
                "pe_fair_value": fair_value.pe_fair_value,
                "intrinsic_value": fair_value.intrinsic_value,
                "margin_of_safety": fair_value.margin_of_safety,
                "valuation_status": fair_value.valuation_status,
                "valuation_bonus": fair_value.valuation_bonus
            },
            "trading_plan": {
                "support_1": support_1,
                "support_2": support_2,
                "resistance_1": resistance_1,
                "resistance_2": resistance_2,
                "buy_low": risk.buy_low,
                "buy_high": risk.buy_high,
                "stop_loss": risk.stop_loss,
                "tp1": risk.tp1,
                "tp2": resistance_2,
                "risk": risk.risk,
                "reward": risk.reward,
                "rr_ratio": risk.rr_ratio,
                "risk_score": risk.risk_score
            },
            "scoring": {
                "base_score": score.base_score,
                "valuation_bonus": fair_value.valuation_bonus,
                "final_score": final_score_with_bonus,
                "confidence": score.confidence,
                "value_score": fundamental.value_score,
                "technical_score": technical.technical_score,
                "risk_score": risk.risk_score,
                "market_score": market.get("market_score", 50),
                "growth_score": growth_score,
                "sentiment_score": 50.0,
                "capped_by_circuit_breaker": score.capped_by_circuit_breaker
            },
            "recommendation": recommendation,
            "chart_data": chart_data,
            "news": processed_news,
            "news_sentiment_summary": {
                "positive_count": pos_count,
                "negative_count": neg_count,
                "neutral_count": neu_count,
                "positive_pct": pos_pct,
                "negative_pct": neg_pct,
                "neutral_pct": neu_pct,
                "total_news": total_news,
                "sentiment_label": sentiment_label
            },
            "historical_trend": historical_trend,
            "ai_explanation": ai_exp
        }

        # Cache analysis results
        analysis_cache.set_dict(cache_key, response_data)

        return jsonify(response_data)

    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({"error": f"Terjadi kesalahan saat memproses data: {str(e)}"}), 500

# ====================================================
# PROFILE API ROUTES (MULTI-USER SECURED)
# ====================================================

@app.route('/api/profile', methods=['GET'])
@login_required
def get_profile():
    user_id = session.get('user_id') or (session.get('user', {}).get('id') if isinstance(session.get('user'), dict) else None)
    profile = auth.get_user_profile(user_id)
    if not profile:
        return jsonify({"error": "User tidak ditemukan."}), 404
    return jsonify(profile)


@app.route('/api/profile/update', methods=['POST'])
@login_required
def update_profile():
    user_id = session.get('user_id') or (session.get('user', {}).get('id') if isinstance(session.get('user'), dict) else None)
    data = request.json or {}
    updated_profile, error_msg = auth.update_user_profile(user_id, data)
    if error_msg:
        return jsonify({"success": False, "error": error_msg}), 400
    
    # Keep session cache synchronized if present
    if isinstance(session.get('user'), dict):
        if "display_name" in data:
            session['user']['full_name'] = updated_profile["display_name"]
        if "email" in data:
            session['user']['email'] = updated_profile["email"]
        session.modified = True

    return jsonify({"success": True, "profile": updated_profile, "message": "Profil berhasil diperbarui!"})



def extract_ticker_from_message(message):
    if not message:
        return None
    # Regex to find 4-letter uppercase words
    candidates = re.findall(r'\b([A-Z]{4})\b', message.upper())
    exclusions = {
        "IHSG", "RSI", "MACD", "GOLD", "BEAR", "BULL", "WAIT", "HOLD", "AVOID", "ROAD", 
        "NEWS", "PLAN", "RISK", "STOP", "LOSS", "NYSE", "AMQD", "INFO", "FREE", "DATA", 
        "CHAT", "USER", "ROLE", "TRUE", "NONE", "NULL"
    }
    for candidate in candidates:
        if candidate not in exclusions:
            return candidate
    return None

def _get_stock_analysis_context(ticker_input):
    ticker = ticker_input
    if "." not in ticker:
        ticker = ticker + ".JK"
    
    # Download stock info
    stock = yf.Ticker(ticker)
    df = yf.download(ticker, period="1y", auto_adjust=True, progress=False)
    
    if df.empty and "." not in ticker_input:
        ticker = ticker_input
        stock = yf.Ticker(ticker)
        df = yf.download(ticker, period="1y", auto_adjust=True, progress=False)
        
    if not df.empty:
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)
        
        from providers import YahooProvider
        provider = YahooProvider(cache=analysis_cache)
        info = provider.get_fundamental_data(ticker)

        fundamental = calculate_fundamental(info)
        technical = calculate_technical(df)
        market = calculate_market_regime()
        fair_value = calculate_fair_value(info, technical.price)
        sr_data = calculate_support_resistance(df, technical.price, technical.ema20)
        risk = calculate_risk(
            technical.price, 
            sr_data["support_1"], 
            sr_data["resistance_1"],
            sr_data.get("support_2", 0.0),
            sr_data.get("resistance_2", 0.0)
        )
        score = calculate_final_score(
            fundamental.value_score,
            technical.technical_score,
            risk.risk_score,
            max_score_used=fundamental.max_score,
            valuation_bonus=fair_value.valuation_bonus
        )
        final_score_with_bonus = score.final_score
        recommendation = generate_recommendation(
            final_score_with_bonus,
            technical.technical_score,
            risk.rr_ratio,
            technical.trend,
            market["market_regime"],
            market_score=market.get("market_score")
        )
        
        return {
            "ticker": ticker_input,
            "company_name": info.get("longName", info.get("shortName", ticker_input)),
            "sector": info.get("sector", "N/A"),
            "price": technical.price,
            "fundamental": {
                "per": fundamental.per,
                "pbv": fundamental.pbv,
                "roe": fundamental.roe * 100 if fundamental.roe is not None else None,
                "value_score": fundamental.value_score
            },
            "technical": {
                "trend": technical.trend,
                "rsi": technical.rsi,
                "score": technical.technical_score
            },
            "market_regime": market["market_regime"],
            "valuation": {
                "intrinsic_value": fair_value.intrinsic_value,
                "margin_of_safety": fair_value.margin_of_safety,
                "status": fair_value.valuation_status
            },
            "trading_plan": {
                "support_1": sr_data["support_1"],
                "resistance_1": sr_data["resistance_1"],
                "stop_loss": risk.stop_loss,
                "tp1": risk.tp1,
                "rr_ratio": risk.rr_ratio
            },
            "final_score": final_score_with_bonus,
            "recommendation": recommendation
        }
    else:
        return {"error": f"Data saham untuk ticker {ticker_input} tidak ditemukan."}

@app.route('/api/ai-assistant', methods=['POST'])
def ai_assistant():
    try:
        data = request.json or {}
        page_type = data.get('page_type', 'dashboard')
        ticker_input = data.get('ticker', '').strip().upper()
        message = data.get('message', '').strip()
        history = data.get('history', [])
        selected_model = data.get('model', 'gemini')

        # 1. Gather context data based on the page type
        context_data = {}
        
        if page_type == 'stock_analysis' and ticker_input:
            context_data = _get_stock_analysis_context(ticker_input)
                
        elif page_type == 'market_intelligence':
            mi_data = generate_market_intelligence()
            if "error" not in mi_data:
                overview = mi_data.get("market_overview", {})
                breadth = mi_data.get("market_breadth", {})
                context_data = {
                    "ihsg_price": overview.get("ihsg_price"),
                    "market_regime": overview.get("market_regime"),
                    "fear_greed_score": overview.get("fear_greed_score"),
                    "risk_meter": overview.get("risk_meter"),
                    "ad_ratio": breadth.get("ad_ratio"),
                    "bullish_pct": breadth.get("bullish_pct"),
                    "bearish_pct": breadth.get("bearish_pct"),
                    "rs_ranking_top_5": mi_data.get("rs_ranking", [])[:5]
                }
            else:
                context_data = {"error": mi_data.get("error")}
                
        else: # Default is dashboard
            market = calculate_market_regime(force_refresh=False)
            context_data = {
                "ihsg_price": market.get("ihsg_price"),
                "ihsg_ema50": market.get("ihsg_ema50"),
                "ihsg_ema200": market.get("ihsg_ema200"),
                "ihsg_rsi": market.get("ihsg_rsi"),
                "market_regime": market.get("market_regime"),
                "market_strength": market.get("market_strength"),
                "market_score": market.get("market_score")
            }

        # Check if user mentioned another ticker in message
        requested_ticker = extract_ticker_from_message(message)
        requested_stock_context = None
        if requested_ticker:
            active_ticker = context_data.get("ticker", "").strip().upper()
            if requested_ticker != active_ticker:
                res_context = _get_stock_analysis_context(requested_ticker)
                if "error" not in res_context:
                    requested_stock_context = res_context

        # 2. Format Context String for Gemini
        context_str = json.dumps(context_data, indent=2)

        # 3. Formulate prompt and instruct model
        system_instruction = f"""
Kamu adalah "AI Asisten" untuk aplikasi web AI Stock Analyst V8.
Tugasmu adalah membantu pengguna menganalisis pasar saham Indonesia (IHSG) dan saham individu berdasarkan data yang disediakan.

Konteks Halaman Aktif saat ini: {page_type}
Data Konteks Halaman:
{context_str}

Aturan Penting:
1. Jawablah secara profesional, informatif, singkat, dan padat (jangan terlalu panjang lebar).
2. Gunakan Bahasa Indonesia yang ramah, santun, dan profesional.
3. Selalu rujuk data yang disediakan dalam konteks untuk mendukung analisis atau jawabanmu. Jangan mengarang data yang tidak ada di konteks.
4. Jika data tidak lengkap atau error, beri tahu pengguna dengan sopan.
5. Format jawabanmu menggunakan Markdown yang bersih (gunakan tebal, bullet points, dll. untuk keterbacaan).
"""

        if requested_stock_context:
            system_instruction += f"""

INFORMASI TAMBAHAN SAHAM YANG DITANYAKAN:
Pengguna secara spesifik menanyakan tentang saham '{requested_ticker}'. Berikut adalah data hasil kalkulasi modul analisis internal untuk saham '{requested_ticker}':
{json.dumps(requested_stock_context, indent=2)}

Aturan Tambahan:
- Berikan analisis saham '{requested_ticker}' di atas dengan menggunakan data fundamental, teknikal, valuasi, dan rencana trading yang disediakan di atas.
"""


        # Format history
        history_str = ""
        if history:
            for chat in history:
                role = "Pengguna" if chat.get("role") == "user" else "AI Asisten"
                history_str += f"{role}: {chat.get('content')}\n"

        if not message:
            # Initial summary request
            prompt = f"""
{system_instruction}

Berdasarkan data konteks halaman di atas, tolong berikan ringkasan eksekutif (summary) singkat mengenai data yang ada di halaman ini. 
Format dalam bentuk sapaan ramah pembuka, diikuti oleh 3-4 bullet point analisis utama yang tajam, dan ditutup dengan kalimat penawaran bantuan.
"""
        else:
            # Follow-up question
            prompt = f"""
{system_instruction}

---
RIWAYAT PERCAKAPAN SEBELUMNYA:
{history_str}

---
PERTANYAAN BARU PENGGUNA:
{message}

Jawablah pertanyaan baru pengguna di atas dengan merujuk data konteks halaman jika relevan.
"""

        # 4. Invoke API based on selected model
        if selected_model == 'claude':
            if not claude_api_key:
                return jsonify({
                    "response": "⚠️ **CLAUDE_API_KEY belum dikonfigurasi.**\n\nSilakan tambahkan `CLAUDE_API_KEY` di file `.env`."
                })
            
            # Prepare messages for Claude
            claude_messages = []
            for chat in history:
                role = chat.get("role")
                if role == "model":
                    role = "assistant"
                elif role == "system":
                    continue
                content = chat.get("content", "")
                if content:
                    claude_messages.append({"role": role, "content": content})
            
            if not message:
                user_msg = "Berdasarkan data konteks halaman di atas, tolong berikan ringkasan eksekutif (summary) singkat mengenai data yang ada di halaman ini. Format dalam bentuk sapaan ramah pembuka, diikuti oleh 3-4 bullet point analisis utama yang tajam, dan ditutup dengan kalimat penawaran bantuan."
            else:
                user_msg = message
                
            claude_messages.append({"role": "user", "content": user_msg})
            
            # Make request to Anthropic API
            headers = {
                "x-api-key": claude_api_key,
                "anthropic-version": "2023-06-01",
                "content-type": "application/json"
            }
            payload = {
                "model": "claude-3-5-sonnet-20241022",
                "max_tokens": 1024,
                "system": system_instruction,
                "messages": claude_messages
            }
            
            try:
                response = requests.post("https://api.anthropic.com/v1/messages", headers=headers, json=payload, timeout=30)
                if response.status_code == 200:
                    res_data = response.json()
                    ai_response = res_data.get("content", [{}])[0].get("text", "Maaf, saya tidak dapat menghasilkan respon saat ini.")
                else:
                    try:
                        err_json = response.json()
                        err_msg = err_json.get("error", {}).get("message", response.text)
                    except Exception:
                        err_msg = response.text
                    ai_response = f"⚠️ **Error dari Claude API (Status {response.status_code}):** {err_msg}"
            except Exception as req_err:
                ai_response = f"⚠️ **Error koneksi ke Claude API:** {str(req_err)}"

        else:
            if not api_key:
                return jsonify({
                    "response": "⚠️ **GEMINI_API_KEY belum dikonfigurasi.**\n\nSilakan buat file `.env` di direktori root proyek dan tambahkan baris berikut:\n`GEMINI_API_KEY=api_key_anda_di_sini`"
                })

            # Memilih model
            model = genai.GenerativeModel("gemini-3.5-flash")
            response = model.generate_content(prompt)
            ai_response = response.text if response.text else "Maaf, saya tidak dapat menghasilkan respon saat ini."

        return jsonify({
            "success": True,
            "response": ai_response
        })

    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({"error": f"Gagal memproses AI Assistant: {str(e)}"}), 500


# ============================================================================
# W-V11.5 AI Portfolio Advisor Web Routes & Endpoints
# ============================================================================

@app.route('/advisor')
@login_required
def advisor_page():
    user = session.get('user') or {'id': session.get('user_id'), 'email': session.get('user_email')}
    return render_template('advisor_dashboard.html', user=user, active_page='advisor')


def _validate_advisor_account_id(user_id: int) -> Tuple[Optional[int], Optional[Any]]:
    """Helper to parse and validate optional account_id parameter against user's active accounts (IDOR check)."""
    req_json = request.get_json(silent=True) or {}
    raw_acc = request.args.get('account_id') or req_json.get('account_id')
    if raw_acc is None or str(raw_acc).strip() == '':
        return None, None
    try:
        acc_id = int(raw_acc)
    except (ValueError, TypeError):
        return None, (jsonify({"status": "ERROR", "error": "Invalid account_id"}), 400)

    user_accs = get_user_accounts(user_id, active_only=True)
    if not any(a["id"] == acc_id for a in user_accs):
        return None, (jsonify({"status": "ERROR", "error": "Unauthorized account access"}), 403)

    return acc_id, None


@app.route('/api/advisor/analyze', methods=['POST'])
@login_required
def api_advisor_analyze():
    user_id = session.get('user_id') or (session.get('user', {}).get('id') if isinstance(session.get('user'), dict) else None)
    account_id, err_resp = _validate_advisor_account_id(user_id)
    if err_resp:
        return err_resp
    data = analyze_user_portfolio(user_id, account_id=account_id)
    data["rate_limit_info"] = get_user_rate_limit_info(user_id)
    return jsonify(data)


@app.route('/api/advisor/recommendations', methods=['POST'])
@login_required
def api_advisor_recommendations():
    user_id = session.get('user_id') or (session.get('user', {}).get('id') if isinstance(session.get('user'), dict) else None)
    account_id, err_resp = _validate_advisor_account_id(user_id)
    if err_resp:
        return err_resp
    req_json = request.get_json(silent=True) or {}
    force = req_json.get('force_refresh', False)
    data = generate_portfolio_recommendations(user_id, account_id=account_id, force_refresh=force)
    return jsonify(data)


@app.route('/api/advisor/chat', methods=['POST'])
@login_required
def api_advisor_chat():
    user_id = session.get('user_id') or (session.get('user', {}).get('id') if isinstance(session.get('user'), dict) else None)
    account_id, err_resp = _validate_advisor_account_id(user_id)
    if err_resp:
        return err_resp
    req_json = request.get_json(silent=True) or {}
    query = req_json.get('query', '').strip()
    if not query:
        return jsonify({"status": "ERROR", "error": "Query cannot be empty"}), 400
    res = advisor_agent.answer_user_query(user_id, query, account_id=account_id)
    return jsonify(res)


@app.route('/api/advisor/report', methods=['GET', 'POST'])
@login_required
def api_advisor_report():
    user_id = session.get('user_id') or (session.get('user', {}).get('id') if isinstance(session.get('user'), dict) else None)
    account_id, err_resp = _validate_advisor_account_id(user_id)
    if err_resp:
        return err_resp
    req_json = request.get_json(silent=True) or {}
    format_type = (request.args.get('format') or req_json.get('format', 'json')).lower()
    if format_type == 'pdf':
        pdf_path = export_portfolio_report_pdf(user_id, account_id=account_id)
        return send_file(pdf_path, as_attachment=True, download_name=f"portfolio_report_user_{user_id}.pdf")
    else:
        report_data = generate_portfolio_report_json(user_id, account_id=account_id)
        return jsonify(report_data)


@app.route('/api/advisor/quota', methods=['GET'])
@login_required
def api_advisor_quota():
    user_id = session.get('user_id') or (session.get('user', {}).get('id') if isinstance(session.get('user'), dict) else None)
    return jsonify({
        "status": "SUCCESS",
        "rate_limit_info": get_user_rate_limit_info(user_id)
    })



# -------------------------------------------------------------
# W-V12 Risk Management & Stress Testing Endpoints
# -------------------------------------------------------------

@app.route('/risk')
@login_required
def risk_dashboard_view():
    """Renders the Risk Management & Portfolio Stress Testing dashboard."""
    user = session.get('user') or {'id': session.get('user_id'), 'email': session.get('user_email')}
    return render_template('risk_dashboard.html', user=user)


@app.route('/api/risk/var', methods=['GET'])
@login_required
def api_risk_var():
    user_id = session.get('user_id') or (session.get('user', {}).get('id') if isinstance(session.get('user'), dict) else None)
    account_id = request.args.get('account_id', type=int)
    horizon = request.args.get('horizon_days', default=1, type=int)
    res = calculate_portfolio_var(user_id, account_id=account_id, time_horizon_days=horizon)
    return jsonify(res)


@app.route('/api/risk/stress-test', methods=['GET'])
@login_required
def api_risk_stress_test():
    user_id = session.get('user_id') or (session.get('user', {}).get('id') if isinstance(session.get('user'), dict) else None)
    account_id = request.args.get('account_id', type=int)
    macro_res = run_macro_stress_tests(user_id, account_id=account_id)
    hist_res = run_historical_stress_tests(user_id, account_id=account_id)

    macro_scenarios = macro_res.get("scenarios", [])
    historical_scenarios = hist_res.get("scenarios", [])
    all_scenarios = list(macro_scenarios) + list(historical_scenarios)

    if all_scenarios:
        worst_case = max(all_scenarios, key=lambda x: float(x.get("projected_loss_pct", 0.0)))
        worst_name = worst_case.get("name")
        worst_loss_pct = worst_case.get("projected_loss_pct", 0.0)
        worst_loss_amount = worst_case.get("projected_loss_amount", 0.0)
    else:
        worst_name = None
        worst_loss_pct = 0.0
        worst_loss_amount = 0.0

    return jsonify({
        "status": "SUCCESS",
        "macro_scenarios": macro_scenarios,
        "historical_scenarios": historical_scenarios,
        "worst_case_scenario": worst_name,
        "worst_case_loss_pct": worst_loss_pct,
        "worst_case_loss_amount": worst_loss_amount
    })


@app.route('/api/risk/drawdown', methods=['GET'])
@login_required
def api_risk_drawdown():
    user_id = session.get('user_id') or (session.get('user', {}).get('id') if isinstance(session.get('user'), dict) else None)
    account_id = request.args.get('account_id', type=int)
    res = analyze_portfolio_drawdown(user_id, account_id=account_id)
    return jsonify(res)


@app.route('/api/risk/correlation', methods=['GET'])
@login_required
def api_risk_correlation():
    user_id = session.get('user_id') or (session.get('user', {}).get('id') if isinstance(session.get('user'), dict) else None)
    account_id = request.args.get('account_id', type=int)
    res = calculate_correlation_risk_metrics(user_id, account_id=account_id)
    return jsonify(res)


@app.route('/api/risk/attribution', methods=['GET'])
@login_required
def api_risk_attribution():
    user_id = session.get('user_id') or (session.get('user', {}).get('id') if isinstance(session.get('user'), dict) else None)
    account_id = request.args.get('account_id', type=int)
    res = calculate_risk_factor_attribution(user_id, account_id=account_id)
    return jsonify(res)


@app.route('/api/risk/alerts', methods=['GET'])
@login_required
def api_risk_alerts():
    user_id = session.get('user_id') or (session.get('user', {}).get('id') if isinstance(session.get('user'), dict) else None)
    account_id = request.args.get('account_id', type=int)
    var_th = request.args.get('var_threshold', default=3.0, type=float)
    dd_th = request.args.get('drawdown_threshold', default=15.0, type=float)
    res = check_risk_alerts(user_id, account_id=account_id, var_threshold_pct=var_th, drawdown_threshold_pct=dd_th)
    return jsonify(res)


@app.route('/api/macro/indonesia', methods=['GET'])
@login_required
def api_macro_indonesia():
    """Returns Indonesian macro economic indicators (BI Rate, Inflasi YoY, Kurs USD/IDR)."""
    res = get_indonesia_macro_context()
    return jsonify(res)


if __name__ == '__main__':
    # Binding ke host dan port (default 0.0.0.0:5000 agar dapat diakses via LAN / Public Cloud Tunnel)
    host = os.environ.get("HOST", "0.0.0.0")
    port = int(os.environ.get("PORT", 5000))
    debug_mode = os.environ.get("FLASK_DEBUG", "True").lower() in ("true", "1", "yes")
    logger.info(f"Memulai server AI-Stock-Analyst pada http://{host}:{port} (Debug: {debug_mode})")
    app.run(host=host, port=port, debug=debug_mode)
