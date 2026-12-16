# IPO Intelligence — Architecture & Technical Reference

## 1. System Architecture
- **Frontend**: React 18 + TypeScript + Vite + Tailwind CSS + Recharts + Lucide React + Axios (`http://localhost:5173`, proxies `/api` to `127.0.0.1:8000`).
- **Backend**: FastAPI + SQLAlchemy 2.0 + Pydantic v2 + Pandas + NumPy + BeautifulSoup4 + PyMuPDF + APScheduler (`http://127.0.0.1:8000`).
- **Database**: Local SQLite (`data/ipo_intelligence.db`) with `PRAGMA foreign_keys=ON`.

## 2. Database Tables (12 Tables)
1. `ipos` — Master IPO records deduplicated via `stable_key` (`ISIN` -> `NSE:SYM:YEAR` -> `BSE:SYM:YEAR` -> `NAME:NORM:DATE`).
2. `ipo_financials` — 16 fundamental/governance metrics with `financial_year`, `source_document`, `formula`, and `availability_status`.
3. `ipo_documents` — DRHP, RHP, and Corrigendum links.
4. `subscription_snapshots` — Time-series category-wise subscription snapshots (`retail_sub`, `nii_sub`, `qib_sub`, `employee_sub`, `total_sub`, `freshness_status`).
5. `ipo_analysis_scores` — Explainable 0–100 research scores, category sub-scores, weights JSON, confidence %, positive/negative/missing factors JSON.
6. `paper_applications` — Simulated IPO applications (`RETAIL`, `sNII`, `bNII`).
7. `paper_allotments` — Allotment settlements (`MANUAL`, `HISTORICAL_REPLAY`, `HYPOTHETICAL_SIMULATION`).
8. `paper_portfolio` — Virtual capital state (`initial_virtual_capital`, `available_capital`, `allocated_capital`, `realized_pnl`, `unrealized_pnl`).
9. `listing_prices` — Issue price, listing open, Day 1 close, 1W, 1M, 3M prices, and `listing_gain_pct`.
10. `historical_performance` — Exited paper trade records for equity curve, monthly/IPO-wise P&L, and drawdown.
11. `data_provider_logs` — Fetch status, HTTP codes, latency, and error messages for every provider run.
12. `user_settings` — Non-sensitive preferences (virtual capital, scoring weights, theme, Telegram opt-in).

## 3. Core Formulas & Rules
- **Listing Gain %**: `((Listing Price - Issue Price) / Issue Price) × 100`
- **Paper Exit Estimated Net P&L**: `Gross P&L - (STT 0.10% + NSE Txn 0.00297% + SEBI 0.0001% + DP ₹15.93 + 18% GST on exchange/SEBI fees)`. Capital gains taxes and bank ASBA fees are excluded and disclosed.
- **Research Score Classification**:
  - `Insufficient data`: `confidence_score < 35%` or fewer than 2 fundamental categories populated (`total_score = None`)
  - `Strong research profile`: `total_score ≥ 70`
  - `Moderate research profile`: `45 ≤ total_score < 70`
  - `High-risk research profile`: `total_score < 45`
- **Grey Market Premium (GMP)**: Intentionally excluded from all scoring and valuation modules.

## 4. Security & Privacy
- Secrets (`GEMINI_API_KEY`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`) stay strictly server-side in `backend/.env` (excluded via `.gitignore`) and are never returned to the frontend.
- No PAN, bank account, UPI PIN, or broker credentials are collected anywhere.
- No live order placement or anti-bot/CAPTCHA bypass exists.
