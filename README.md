# AquaLora - Smart Society Water Tank Monitoring System

FastAPI backend and hardware telemetry simulator for monitoring 10 water tanks across a residential society using Firebase Realtime Database.

## Architecture

Layered clean architecture:

- `app/api/routers/` — Async FastAPI endpoints (no business logic, no direct Firebase access)
- `app/services/` — Domain logic (tank level math, telemetry ingestion, alert deduplication, CRUD validation)
- `app/repositories/` — Firebase Realtime Database persistence wrapped for async execution
- `app/core/` — `pydantic-settings` config, structured logging, custom exceptions, Firebase Admin SDK, `X-API-Key` & Firebase Bearer Admin auth
- `app/schemas/` — Pydantic v2 request/response models matching the RTDB schema
- `simulator/` — Gateway simulator sending readings to `POST /api/v1/telemetry`

## Setup

1. Create a Python 3.11+ virtual environment and install dependencies:
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -e ".[dev]"
   ```

2. Configure environment variables:
   ```powershell
   Copy-Item .env.example .env
   ```
   Set `DEVICE_API_KEYS`, `FIREBASE_DATABASE_URL`, and `FIREBASE_CREDENTIALS_PATH` (or `FIREBASE_CREDENTIALS_JSON`). Never commit `.env` or Firebase service account JSON files.

3. Run the backend:
   ```powershell
   uvicorn app.main:app --reload
   ```

4. Run the simulator (in another terminal, once tanks `tank-01`..`tank-10` are registered):
   ```powershell
   python -m simulator.run_simulator --cycles 5 --interval 5
   ```

5. Run tests:
   ```powershell
   pytest
   ```
