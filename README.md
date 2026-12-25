# EchoVision – Accessible Online Shopping Application

University of Central Punjab — SESE4143 Software Re-engineering Term Project  
**Group:** EchoVision (Syeda Wafa Nadir, Fatima Javed, Roha Sardar Ahmed)

## Overview
EchoVision is a voice-friendly, high-contrast online shopping web application built for visually impaired users.

### Version 1.0 (Tag: `v1.0`)
- **EV-1:** User Registration
- **EV-2:** User Login & Session Management
- **EV-3:** Product Browsing by Category
- **EV-4:** Keyword Product Search by Name
- **EV-5:** Product Details with Text-to-Speech (Read Aloud / Pause / Stop)
- **EV-6:** Shopping Cart Management with Audio Confirmation
- **EV-7:** Checkout Flow with Delivery Details & Order Confirmation Number
- **EV-8:** Order Tracking (Placed / Packed / Shipped / Delivered)
- **EV-9:** Customer Support Request Form
- **EV-10:** Companion Mode (Invite & User Approval)

## How to Run (No extra installs required)
Requires Python 3.10+.
```bash
python app.py
```
Then open: `http://127.0.0.1:5000`

### Sprint 3 Changes (Phase 2)
- **EV-23 (Corrective):** Password hashing with PBKDF2-SHA256 + random salt and stricter registration validation (`auth_service.py`).
- **EV-15 (AI Feature):** Natural Language AI Search (`ai_search_service.py` + `POST /api/search/ai`).
  - Set `GEMINI_API_KEY` environment variable to call live **Google Gemini 2.5 Flash API**.
  - Without a key (or if the API is unreachable), it automatically uses the built-in local intent parser and keyword fallback so search never breaks.

### Running Unit Tests
```bash
python -m unittest discover -s tests -v
```

