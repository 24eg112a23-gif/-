# SafePay Shop

SafePay Shop is a runnable FastAPI + React fraud-protected e-commerce demo. It includes a hybrid rules/ML risk engine, mock checkout, live admin feed, historical data, manual review, rule management, block/allow lists, and an attack simulator.

## Architecture

```mermaid
flowchart LR
  R[React + Vite] -->|REST / WebSocket| A[FastAPI]
  A --> S[(SQLAlchemy / SQLite)]
  A --> F[Rules Engine]
  F --> M[IsolationForest + LogisticRegression]
  A --> W[Live WebSocket Feed]
  W --> R
```

## Requirements

- Python 3.11+
- Node.js 20+
- Docker (optional)

## Docker one-command setup

```powershell
docker compose up --build
```

Open `http://localhost:5173`. API docs are at `http://localhost:8000/docs`.

## Manual setup

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r backend\requirements.txt
cd backend
python seed.py
python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

In a second terminal:

```powershell
cd frontend
npm install
npm run dev
```

Train or retrain the local synthetic model:

```powershell
python ml\train_model.py
```

## Demo accounts

- Admin: `admin@safepay.com` / `Admin@123`
- Customer: `alex@example.com` / `Customer@123`

Only the configured administrator identity (`ADMIN_EMAIL`, default `admin@safepay.com`) can access admin endpoints. Registration cannot create or claim that identity; other administrator-role accounts are rejected.

Test cards:

- `4242 4242 4242 4242` approved
- `4000 0000 0000 0002` issuer decline

## Demo script

1. Start the backend, frontend, and seed the database.
2. Sign in as admin and open `/admin`.
3. Open the Simulator tab.
4. Run Card-testing attack, Velocity attack, or Stolen-card burst.
5. Watch the live feed and KPI charts update.
6. Open Transactions to inspect rule reasons and the timeline.
7. Try Manual Review and edit a rule weight.
8. Log out and register a customer to test checkout.

## Fraud scoring

The rules engine calculates velocity, device, card, account, geographic, email, quantity, blocklist, and allowlist features from transactions and current context. Each enabled rule returns explainable points. The final score is:

`0.6 * normalized rules score + 0.4 * ML probability * 100`

Both blend weights and decision thresholds are configurable from the admin Rules page.
The `auto_block_threshold` setting defaults to 60. A customer whose checkout reaches this risk score is added to the customer blocklist, and further logins and authenticated requests are denied until the administrator unblocks the account from Customers. The dashboard shows blocked-account totals and per-customer status.

- 0–29: LOW / APPROVE
- 30–59: MEDIUM / REVIEW
- 60–79: HIGH / REVIEW
- 80–100: CRITICAL / DECLINE

Allowlist matches can reduce risk, but an explicit customer block always takes precedence. Other blocklist matches are handled as automatic declines.

## Tests

```powershell
cd backend
pytest -q tests/test_fraud.py
```

The suite covers normal, velocity, card testing, decline burst, shared card, new-account geo/email risk, blocklist, and allowlist scenarios.

## Security and compliance

This mock stores card last four digits, card brand, and a SHA-256 salted fingerprint. PAN, expiry, and CVV are never persisted. This application does not itself establish PCI-DSS compliance; moving a real payment flow into scope requires a PCI-compliant gateway/tokenization provider, a formally documented scope reduction, network controls, encryption, and regular assessments.

JWT secrets, database URLs, CORS origins, and other deployment settings come from environment variables. Login and checkout endpoints have rate limiting.

## Future improvements

- 3-D Secure and provider-hosted card fields
- Device fingerprinting SDK and graph-based fraud rings
- Redis velocity counters and Kafka event streaming
