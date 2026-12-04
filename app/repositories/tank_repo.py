"""Firebase RTDB repository for tanks/{tankId}, live/{tankId}, and history/{tankId}/raw."""

from app.repositories.base import FirebaseRTDBRepository
from app.schemas.tank import TankLiveState, TankResponse, TankThresholds
from app.schemas.telemetry import HistoryPoint


class FirebaseTankRepository(FirebaseRTDBRepository):
    """Persists tank configs, live telemetry snapshots, and historical series in RTDB."""

    async def get(self, tank_id: str) -> TankResponse | None:
        """Fetch a tank configuration by ID, or return None if not found."""
        data = await super().get(f"tanks/{tank_id}")
        if not isinstance(data, dict):
            return None
        return self._to_tank_response(tank_id, data)

    async def list_all(self) -> list[TankResponse]:
        """Return all tank configurations sorted by tankId."""
        raw = await super().get("tanks")
        if not isinstance(raw, dict):
            return []
        tanks = [
            self._to_tank_response(str(tid), payload)
            for tid, payload in raw.items()
            if isinstance(payload, dict)
        ]
        return sorted(tanks, key=lambda t: t.tankId)

    async def save(self, tank: TankResponse) -> TankResponse:
        """Create or overwrite a tank configuration in RTDB."""
        payload = {
            "buildingId": tank.buildingId,
            "name": tank.name,
            "heightCm": tank.heightCm,
            "capacityL": tank.capacityL,
            "sensorOffsetCm": tank.sensorOffsetCm,
            "thresholds": tank.thresholds.model_dump(),
        }
        await super().set(f"tanks/{tank.tankId}", payload)
        return tank

    async def delete(self, tank_id: str) -> None:
        """Delete a tank configuration, its live snapshot, and its history."""
        await super().delete(f"tanks/{tank_id}")
        await super().delete(f"live/{tank_id}")
        await super().delete(f"history/{tank_id}")

    async def get_live(self, tank_id: str) -> TankLiveState | None:
        """Fetch the latest live reading for a tank."""
        data = await super().get(f"live/{tank_id}")
        if not isinstance(data, dict):
            return None
        return TankLiveState.model_validate(data)

    async def list_live(self) -> dict[str, TankLiveState]:
        """Fetch all live tank states keyed by tankId."""
        raw = await super().get("live")
        if not isinstance(raw, dict):
            return {}
        return {
            str(tid): TankLiveState.model_validate(payload)
            for tid, payload in raw.items()
            if isinstance(payload, dict)
        }

    async def save_live(self, tank_id: str, live: TankLiveState) -> None:
        """Write the latest live state at live/{tankId}."""
        await super().set(f"live/{tank_id}", live.model_dump(mode="json"))

    async def append_history(self, tank_id: str, point: HistoryPoint) -> None:
        """Write a raw history point at history/{tankId}/raw/{timestamp}."""
        await super().set(
            f"history/{tank_id}/raw/{point.ts}",
            {"levelPct": point.levelPct, "liters": point.liters},
        )

    async def list_history(self, tank_id: str, limit: int = 100) -> list[HistoryPoint]:
        """Fetch up to the latest N raw history points sorted ascending by timestamp."""
        raw = await super().get_ordered_last(f"history/{tank_id}/raw", limit=limit)
        points: list[HistoryPoint] = []
        for ts_key, payload in raw.items():
            if isinstance(payload, dict):
                points.append(
                    HistoryPoint(
                        ts=int(ts_key),
                        levelPct=float(payload["levelPct"]),
                        liters=float(payload["liters"]),
                    )
                )
        return sorted(points, key=lambda p: p.ts)

    @staticmethod
    def _to_tank_response(tank_id: str, data: dict[str, object]) -> TankResponse:
        thresholds_raw = data.get("thresholds")
        thresholds = (
            TankThresholds.model_validate(thresholds_raw)
            if isinstance(thresholds_raw, dict)
            else TankThresholds()
        )
        return TankResponse(
            tankId=tank_id,
            buildingId=str(data["buildingId"]),
            name=str(data["name"]),
            heightCm=float(data["heightCm"]),  # type: ignore[arg-type]
            capacityL=float(data["capacityL"]),  # type: ignore[arg-type]
            sensorOffsetCm=float(data.get("sensorOffsetCm", 0.0)),  # type: ignore[arg-type]
            thresholds=thresholds,
        )
