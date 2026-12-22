# Campus Meal Pass

[![Live Demo](https://img.shields.io/badge/Live%20Demo-koushikdsai.github.io-FC8019?style=for-the-badge)](https://koushikdsai.github.io/swiggy-hackathon-2.0/)
[![Open in GitHub Codespaces](https://github.com/codespaces/badge.svg)](https://codespaces.new/koushikdsai/swiggy-hackathon-2.0)

- **Open the live website (GitHub Pages):** **[https://koushikdsai.github.io/swiggy-hackathon-2.0/](https://koushikdsai.github.io/swiggy-hackathon-2.0/)** *(interactive static demo with all 4 roles, food photos, integer-paise pricing, skip credits, digital QR pass, live forecast sync, delivery handover, admin metrics, and 8-step Swiggy MCP simulation).*
- **Open the full-stack app (FastAPI + React) in GitHub:** Click **[Open in GitHub Codespaces](https://codespaces.new/koushikdsai/swiggy-hackathon-2.0)** — uses [`.devcontainer/`](./.devcontainer/devcontainer.json) to start both `:8000` and `:5173`.
- **One-click Windows local launch:** Double-click [`start-local.bat`](./start-local.bat) and visit `http://127.0.0.1:5173/`.
- **Re-deploy GitHub Pages after changes:** Open **[Actions → Deploy Static Demo](https://github.com/koushikdsai/swiggy-hackathon-2.0/actions/workflows/pages.yml)** → click **Run workflow**.

> **Concept Disclaimer:** This is a hackathon concept prototype for **Swiggy Food for Thought 2.0** (*"What should Swiggy build next for India's college students?"*). It is **not** an official Swiggy product. All prices, menus, payments, bank fields, OTPs, and ~140 subscriber figures are sample demo data.

Campus Meal Pass sits between a rigid hostel mess and costly daily food ordering: students get flexible subscriptions (confirm, skip before **9:00 PM IST**, pause with automatic end-date extension, credits equal to exact paid price), verified cloud kitchens get live next-day demand forecasting with `ceil(count × 1.05)` prep suggestions, and Swiggy batches drops to campus points.

---

## Architecture

```mermaid
flowchart LR
  FE["React + Vite + Tailwind + Recharts"] -->|REST + WebSocket| API["FastAPI Backend"]
  API -->|Source of Truth + Outbox Tx| PG["PostgreSQL"]
  PG --> WORKER["Outbox Worker"]
  WORKER --> MONGO["MongoDB (profiles, menus, reviews)"]
  WORKER --> REDIS["Redis (OTP, locks, forecast cache, pub/sub)"]
  WORKER --> ES["Elasticsearch (search, geo-distance)"]
  WORKER --> CASS["Cassandra (meal & delivery event history)"]
  WORKER --> QDRANT["Qdrant + FastEmbed (semantic dish recs)"]
  API --> MCP["OrderProvider: MockProvider / SwiggyMcpProvider"]
  MCP -.->|OAuth 2.1 + explicit confirm| SWIGGY["https://mcp.swiggy.com/food"]
```

### Consistency & Graceful Degradation
- Every money, subscription, or meal-state write commits **atomically** with an `outbox` row inside one PostgreSQL transaction.
- `app/workers/outbox_worker.py` reads pending outbox rows idempotently and updates MongoDB, Redis, Elasticsearch, Cassandra, and Qdrant, then publishes live forecast updates over WebSocket.
- Redis forecast counters are always rebuildable from PostgreSQL (`POST /api/kitchen/{id}/forecast/rebuild`).
- If MongoDB, Redis, Elasticsearch, Cassandra, or Qdrant is offline, the core flow (subscribe, skip, credit ledger, forecast) continues via explicit fallback adapters shown in `/health`, the UI banner, and **Admin → System Status**.

---

## Folder Structure

```text
campus-meal-pass/
├── docker-compose.yml              # All 6 DBs (low-mem ES & Cassandra) + backend + worker + frontend
├── .env.example
├── infra/
│   ├── postgres/schema.sql         # Canonical PostgreSQL DDL (BIGINT paise, UNIQUE constraints, outbox)
│   ├── cassandra/schema.cql        # Partitioned event history tables
│   └── mongo/init.js               # Collections & indexes
├── backend/
│   ├── Dockerfile
│   ├── requirements.txt            # Full Docker stack deps (all 6 DB clients + fastembed)
│   ├── requirements-local.txt      # Lightweight local dev deps (FastAPI + SQLAlchemy + pytest)
│   ├── app/
│   │   ├── config.py               # Feature flags (ENABLE_ANNUAL_PLAN=false, MCP_PROVIDER=mock)
│   │   ├── main.py                 # FastAPI app, CORS, /health, /ws/forecast/{kitchen_id}
│   │   ├── db/                     # postgres, models, mongo, redis, elastic, cassandra, qdrant, health
│   │   ├── domain/                 # pricing (paise), cutoff (9 PM IST), auth (OTP), forecasting
│   │   ├── mcp/                    # OrderProvider ABC, MockProvider, SwiggyMcpProvider
│   │   ├── workers/outbox_worker.py
│   │   ├── services/seed.py        # 4 verified + 1 pending kitchen, ~140 sample subscribers
│   │   └── routers/                # auth, student, kitchen, delivery, admin, mcp
│   └── tests/                      # test_pricing, test_cutoff, test_idempotency, test_api_flow
└── frontend/
    ├── Dockerfile & nginx.conf
    ├── package.json, vite.config.js, tailwind.config.js
    └── src/
        ├── App.jsx
        ├── lib/                    # api.js, format.js, ws.js
        ├── components/             # Badge, Button, Card, NavTabs, FallbackBanner, KitchenCard, HandoverCode, McpActivityPanel
        └── pages/                  # AuthGate, StudentHome, KitchenDetail, MyMealPass, KitchenDashboard, DeliveryDashboard, AdminDashboard
```

---

## Running the Project

### Option A: One-Command Docker Compose (Full 6-DB Stack)
```bash
cp .env.example .env
docker compose up --build
```
- Frontend: `http://localhost:5173`
- Backend API & docs: `http://localhost:8000/docs`
- Health probe: `http://localhost:8000/health`

Memory limits in `docker-compose.yml` cap Elasticsearch (`768m`, `-Xmx384m`) and Cassandra (`1024m`, `MAX_HEAP_SIZE=384M`) for smooth laptop runs.

### Option B: Fast Local Dev (No Docker Required)
1. **Backend:**
   ```bash
   cd backend
   py -3.13 -m venv .venv
   .venv\Scripts\activate      # or: source .venv/bin/activate
   pip install -r requirements-local.txt
   uvicorn app.main:app --reload --port 8000
   ```
   *(Uses local SQLite with identical SQLAlchemy models + explicit fallback adapters surfaced transparently in `/health` and Admin System Status.)*

2. **Frontend (separate terminal):**
   ```bash
   cd frontend
   npm install
   npm run dev
   ```
   Open `http://localhost:5173` and use any **one-click demo login** (`Student`, `Kitchen Partner`, `Delivery Partner`, `Swiggy Admin`).

### Option C: Access Directly via GitHub (Keeps Repo Private!)
1. Open your private repo: `https://github.com/koushikdsai/swiggy-hackathon-2.0`
2. Click **Code → Codespaces → Create codespace on main**.
3. The included `.devcontainer/devcontainer.json` automatically installs Python 3.13 + Node 22 dependencies and starts both FastAPI (`:8000`) and React/Vite (`:5173`) on **private** forwarded ports (no public deployment).

### Option D: Static Demo via GitHub Pages (Manual — Only After Swiggy Approval)
- A manual workflow `.github/workflows/pages.yml` builds the React frontend with `VITE_DEMO_STATIC=true` (browser-local `demoApi.js` mirroring pricing, skip credits, idempotency, forecast sync, delivery handover, admin queues, and 8-step Swiggy MCP simulation).
- Because it uses `workflow_dispatch`, it will **never** publish automatically. Once approved, make the repo public (or use a plan supporting Pages), enable **Settings → Pages → Source: GitHub Actions**, and run **Actions → Deploy Static Demo to GitHub Pages (Manual)**.

## Recent App Polish & Student Specials
- **Generated Local Food Photography** (`frontend/public/images/`): 6 editorial images (`hero-campus-banner.jpg`, `kitchen-annapurna.jpg`, `kitchen-dakshin.jpg`, `kitchen-rasoi.jpg`, `kitchen-millet.jpg`, `kitchen-malabar.jpg`) bundled cleanly for offline, local, Codespaces, and GitHub Pages subpath builds.
- **Student Specials:** Monthly **Student Savings Estimator** (vs. daily ordering), **Exam-Light / High-Protein / 8 AM Lab** quick filters, **Zero-Waste Streak** info, copyable **Refer a Wingmate** invite code (`CAMPUS-...10`), dark **Digital Campus Pass** card with Pass ID + inline SVG QR + 4-digit handover PIN, and **Kitchen Meal Notes** (`Less spicy`, `No onions`, `Extra sambar`, `No cutlery`) echoed into the MCP `noteToRestaurant` parameter.
- **API Key Integration Slots:** Documented blank placeholders in [`.env.example`](./.env.example) (Swiggy MCP OAuth, Razorpay test, MSG91/Twilio SMS, Resend email, Google Maps, Cloudinary, Gemini/OpenAI) surfaced safely as `configured` / `mock` booleans in **Admin → API Keys & External Integrations** (never exposing secrets).
- **Mobile Bottom Nav Bar** for phone-width browsing and demo video recording.

## Running Tests
```bash
cd backend
pytest -q
```
Covers integer-paise pricing, annual feature flag, 9:00 PM IST cut-off boundaries, pause end-date extension, `ceil(count × 1.05)` accuracy, double-skip idempotency, exact paid-price credits/reversals, MCP safety gate, verified-only kitchen filtering, and `/health`.

---

## Swiggy Food MCP Integration
Implemented strictly against the official Swiggy Builders Club reference (`https://mcp.swiggy.com/builders/docs/`):
- **Endpoint:** `POST https://mcp.swiggy.com/food` (Streamable HTTP, stateless JSON mode, OAuth 2.1 PKCE `Bearer` token, reads `result.structuredContent`).
- **8-step locked-meal flow:** `get_addresses` → `search_menu` (`vegFilter: 1` for veg-only, `0` for mixed) → `update_food_cart` → `get_food_cart` → `apply_food_coupon` → `get_payment_options` → `place_food_order` → `track_food_order`.
- **Safety rules:** `MockProvider` is default (`Simulated`). `SwiggyMcpProvider` blocks real orders whenever `DEMO_MODE=true`, `MCP_ALLOW_REAL_ORDERS=false`, or `user_confirmed=false`.

---

## 2-Minute Demo Video Walkthrough
1. **0:00 — Problem:** Open login screen showing rigid mess vs. costly daily ordering.
2. **0:20 — Verify & Build Plan:** One-click Student login → verify college email OTP → pick *Annapurna Campus Kitchen* → build 15-day Veg Lunch+Dinner pass (₹2,052, exact integer paise).
3. **0:45 — Skip & Credit:** Open *My Meal Pass* → skip tomorrow's lunch → show exact paid price credited (`₹68.40`, never list `₹80`) + double-tap idempotency + append-only credit ledger.
4. **1:15 — Live Kitchen Forecast:** Switch to *Kitchen* tab (or keep side-by-side) → live WebSocket forecast updates without refresh + Recharts breakdown + `ceil(count × 1.05)` prep count.
5. **1:30 — MCP Activity Panel:** Trigger dry-run (safety gate pauses at `place_food_order`) then confirm 8-step simulated Swiggy Food MCP flow.
6. **1:45 — Admin Metrics & System Status:** Switch to *Admin* → show 6-DB health cards, renewal/skip/on-time/waste/rating KPIs, approval queues, and Reset Demo.
