# PayTrain

Payment collection, invoicing, and reconciliation for microbusinesses.

## Product overview

PayTrain lets service providers and businesses (including RoarInsightCorp) create payment requests, collect deposits or full payments, record manual bank transfers, and reconcile verified balances.

## Stack

- **Frontend:** Next.js 16, React 19, TypeScript, Tailwind CSS ([frontend/](frontend))
- **Backend:** Python, Django REST Framework ([backend/](backend))
- **Database:** PostgreSQL (SQLite supported for local tests)
- **Payments:** Paystack (checkout + webhook reconciliation), Manual/Bank Transfer recording, and Demo Sandbox mode

## Key payment endpoints

- `GET /api/v1/public/payment-requests/<public_id>/` — Public invoice/request details
- `POST /api/v1/public/payment-requests/<public_id>/attempts/` — Idempotent payment initiation (Paystack or Demo)
- `POST /api/v1/public/payment-transactions/<transaction_key>/verify/` — Server-side payment verification
- `POST /api/v1/public/payment-transactions/<transaction_key>/demo-complete/` — Interactive demo sandbox completion
- `POST /api/v1/payment-requests/<request_id>/record-payment/` — Owner-authenticated manual payment recording
- `POST /api/v1/webhooks/paystack/` — HMAC-SHA512 verified Paystack webhook handler
