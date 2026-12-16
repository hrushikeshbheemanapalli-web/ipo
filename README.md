# IPO INTELLIGENCE — Indian IPO Research & Paper Trading Simulator

> **PAPER TRADING MODE ONLY — EDUCATIONAL & RESEARCH PLATFORM**
> This application **never** places real IPO applications, buy orders, or sell orders. It **never** collects PAN, bank account numbers, UPI PINs, demat credentials, or broker passwords.

---

## Key Capabilities
- **IPO Tracker (Mainboard & SME)**: Search, filter by status/exchange/board, sort by opening date, inspect full issue metadata, lot sizes, price bands, and SEBI DRHP/RHP links.
- **Free Data Source Integrations** (₹0 budget, zero anti-bot bypass):
  - `rahulgokhale.in` daily cached IPO calendar + SEBI filing links
  - `ipos.markets` category-wise subscription snapshots (Retail / NII / QIB / Total)
  - `sebi.gov.in` public issues DRHP/RHP/Corrigendum scraper
  - Graceful handling of blocked/client-rendered exchange pages (`nseindia.com`, `bseindia.com`) + **Manual CSV/JSON Import** fallback
  - Explicit **DEMO DATA** labeling for the 6 seeded historical IPO records
- **Fundamental Analysis & Explainable Scoring (0–100)**:
  - Tracks 16 financial, valuation, cash flow, promoter, and litigation/risk metrics with formulas, FY, source document, and availability status (never treats unavailable metrics as zero)
  - Configurable category weights (`30 / 25 / 20 / 15 / 10`) with positive/negative/missing factors, **Evidence Confidence %**, and **zero-GMP policy**
  - Local **PyMuPDF** scanner for uploaded public DRHP/RHP PDFs
- **Subscription Monitor**: Multi-IPO category comparison charts, historical snapshot timelines, and explicit `live` / `delayed` / `final` / `demo` / `unavailable` freshness flags.
- **Paper Trading Engine & Allotment Simulator**:
  - Prompts for starting virtual capital via text box (default `₹5,000.00`)
  - Validates lot size, price band, Retail (`≤ ₹2L`) / sNII (`₹2L–₹10L`) / bNII (`> ₹10L`) rules, and available virtual capital
  - Three explicit allotment modes: **Manual Allotment**, **Historical Replay**, and clearly labeled **Hypothetical Simulation** (never auto-assumes allotment)
  - Separates Gross P&L from Estimated Net P&L with explicit sell-side charge disclosures
- **Portfolio Analytics & Listing Performance**:
  - Tracks Listing Gain %, Day 1 Close, 1-Week, 1-Month, and 3-Month milestones
  - Equity curve, IPO-wise P&L chart, win/loss ratio, average listing gain, worst loss, and max drawdown
- **Optional Integrations (Zero-Key Safe)**:
  - **Telegram Alerts** (`TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` in `backend\.env`)
  - **Gemini AI Explanations** (`GEMINI_API_KEY` in `backend\.env`, with deterministic offline fallback when omitted)

---

## Windows 11 Setup & Quick Start

### Prerequisites
- **Python 3.12+**
- **Node.js 20+** (`npm.cmd`)

### 1. Backend Setup
```powershell
cd "ipo-intelligence\backend"
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env   # Optional: add GEMINI_API_KEY or TELEGRAM_* tokens
```

Start the FastAPI backend:
```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```
Or run the `.bat` launcher from `ipo-intelligence\` (works even when PowerShell `.ps1` scripts are restricted):
```powershell
.\scripts\start_backend.bat
```
Interactive API docs: http://127.0.0.1:8000/docs

### 2. Frontend Setup
> Note: On Windows systems where PowerShell `ExecutionPolicy` restricts `.ps1` scripts (`npm.ps1`), use `npm.cmd` or the `.bat` launcher.

```powershell
cd "ipo-intelligence\frontend"
npm.cmd install
npm.cmd run dev
```
Or run from `ipo-intelligence\`:
```powershell
.\scripts\start_frontend.bat
```
Open the dashboard at: **http://localhost:5173**

### 3. Run Automated Tests
```powershell
cd "ipo-intelligence"
.\backend\.venv\Scripts\python.exe -m pytest backend\tests -v
```

### 4. Production Frontend Check
```powershell
cd "ipo-intelligence\frontend"
npm.cmd run build
```

---

## Additional Documentation
- [ARCHITECTURE.md](docs/ARCHITECTURE.md) — Database schema, scoring math, allotment rules, and API reference
- [PROJECT_STATUS.md](PROJECT_STATUS.md) — Completed phases and verification summary
