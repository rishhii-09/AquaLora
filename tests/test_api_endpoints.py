"""End-to-end API tests for health, device telemetry, admin RBAC, and simulator."""

import random

import httpx
import pytest

from simulator.run_simulator import SimulatedTankNode, send_cycle


@pytest.mark.asyncio
async def test_health_endpoint(api_client: httpx.AsyncClient) -> None:
    resp = await api_client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {
        "status": "ok",
        "service": "AquaLora Test",
        "environment": "test",
    }


@pytest.mark.asyncio
async def test_telemetry_requires_valid_api_key(api_client: httpx.AsyncClient) -> None:
    payload = {
        "gatewayId": "gw-01",
        "tankId": "tank-01",
        "distanceCm": 120.0,
        "batteryPct": 95.0,
        "rssiDbm": -72,
    }

    missing = await api_client.post("/api/v1/telemetry", json=payload)
    assert missing.status_code == 401
    assert missing.json()["error"]["code"] == "unauthorized"

    invalid = await api_client.post(
        "/api/v1/telemetry",
        headers={"X-API-Key": "wrong-key"},
        json=payload,
    )
    assert invalid.status_code == 401
    assert invalid.json()["error"]["code"] == "unauthorized"

    valid = await api_client.post(
        "/api/v1/telemetry",
        headers={"X-API-Key": "test-gw-key-1"},
        json=payload,
    )
    assert valid.status_code == 200
    body = valid.json()
    assert body["tankId"] == "tank-01"
    assert body["status"] == "NORMAL"
    assert body["live"]["levelPct"] == 50.0
    assert body["live"]["liters"] == 5000.0


@pytest.mark.asyncio
async def test_telemetry_validation_error_returns_uniform_envelope(
    api_client: httpx.AsyncClient,
) -> None:
    resp = await api_client.post(
        "/api/v1/telemetry",
        headers={"X-API-Key": "test-gw-key-1"},
        json={
            "gatewayId": "gw-01",
            "tankId": "tank-01",
            "distanceCm": -10.0,
            "batteryPct": 95.0,
            "rssiDbm": -72,
        },
    )
    assert resp.status_code == 422
    assert resp.json()["error"]["code"] == "request_validation_error"


@pytest.mark.asyncio
async def test_admin_rbac_and_full_crud_flow(api_client: httpx.AsyncClient) -> None:
    # Unauthenticated
    unauth = await api_client.get("/api/v1/admin/buildings")
    assert unauth.status_code == 401

    # Resident user cannot access admin endpoints
    resident = await api_client.get(
        "/api/v1/admin/buildings",
        headers={"Authorization": "Bearer resident-token"},
    )
    assert resident.status_code == 403
    assert resident.json()["error"]["code"] == "forbidden"

    admin_headers = {"Authorization": "Bearer admin-token"}

    # Create building and tank
    b_resp = await api_client.post(
        "/api/v1/admin/buildings",
        headers=admin_headers,
        json={"buildingId": "bld-02", "name": "Block B"},
    )
    assert b_resp.status_code == 201

    t_resp = await api_client.post(
        "/api/v1/admin/tanks",
        headers=admin_headers,
        json={
            "tankId": "tank-02",
            "buildingId": "bld-02",
            "name": "Block B Tank",
            "heightCm": 200.0,
            "capacityL": 8000.0,
            "sensorOffsetCm": 20.0,
        },
    )
    assert t_resp.status_code == 201

    # Gateway sends CRITICAL reading for tank-02
    ingest = await api_client.post(
        "/api/v1/telemetry",
        headers={"X-API-Key": "test-gw-key-2"},
        json={
            "gatewayId": "gw-02",
            "tankId": "tank-02",
            "distanceCm": 210.0,
            "batteryPct": 92.0,
            "rssiDbm": -80,
            "ts": 1_700_000_010_000,
        },
    )
    assert ingest.status_code == 200
    alert_id = ingest.json()["alertCreated"]
    assert alert_id is not None

    # Admin inspects live, history, gateways, and acknowledges alert
    live_resp = await api_client.get("/api/v1/admin/tanks/tank-02/live", headers=admin_headers)
    assert live_resp.status_code == 200
    assert live_resp.json()["status"] == "CRITICAL"

    hist_resp = await api_client.get("/api/v1/admin/tanks/tank-02/history", headers=admin_headers)
    assert hist_resp.status_code == 200
    assert len(hist_resp.json()) == 1

    gw_resp = await api_client.get("/api/v1/admin/gateways", headers=admin_headers)
    assert gw_resp.status_code == 200
    assert gw_resp.json()[0]["gatewayId"] == "gw-02"

    ack_resp = await api_client.patch(
        f"/api/v1/admin/alerts/{alert_id}/acknowledge",
        headers=admin_headers,
        json={"acknowledged": True},
    )
    assert ack_resp.status_code == 200
    assert ack_resp.json()["acknowledged"] is True


@pytest.mark.asyncio
async def test_simulator_send_cycle_works_against_gateway_endpoint(
    api_client: httpx.AsyncClient,
) -> None:
    node = SimulatedTankNode(
        tank_id="tank-01",
        height_cm=200.0,
        sensor_offset_cm=20.0,
        distance_cm=100.0,
        battery_pct=98.0,
    )
    await send_cycle(
        api_client,
        telemetry_url="/api/v1/telemetry",
        heartbeat_url="/api/v1/gateways/gw-sim/heartbeat",
        api_key="test-gw-key-1",
        gateway_id="gw-sim",
        nodes=[node],
        rng=random.Random(1),
    )

    live_resp = await api_client.get(
        "/api/v1/admin/tanks/tank-01/live",
        headers={"Authorization": "Bearer admin-token"},
    )
    assert live_resp.status_code == 200
    gw_resp = await api_client.get(
        "/api/v1/admin/gateways/gw-sim",
        headers={"Authorization": "Bearer admin-token"},
    )
    assert gw_resp.status_code == 200
    assert gw_resp.json()["status"] == "online"
