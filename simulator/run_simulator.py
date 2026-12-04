"""Simulates 10 LoRa tank nodes reporting through a gateway to the FastAPI backend."""

import argparse
import asyncio
import logging
import random
import time
from dataclasses import dataclass

import httpx
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

logger = logging.getLogger("aqualora.simulator")


class SimulatorSettings(BaseSettings):
    """Simulator configuration loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    simulator_base_url: str = Field(default="http://127.0.0.1:8000")
    simulator_api_key: str = Field(default="")
    simulator_gateway_id: str = Field(default="gw-01")
    simulator_interval_seconds: float = Field(default=10.0)
    api_v1_prefix: str = Field(default="/api/v1")


@dataclass
class SimulatedTankNode:
    """Tracks the physical simulation state for one building's tank node."""

    tank_id: str
    height_cm: float
    sensor_offset_cm: float
    distance_cm: float
    battery_pct: float
    refilling: bool = False

    def step(self, rng: random.Random) -> dict[str, object]:
        """Advance tank water level and sensor metrics by one interval."""
        if self.refilling:
            self.distance_cm -= rng.uniform(4.0, 9.0)
            if self.distance_cm <= self.sensor_offset_cm + 5.0:
                self.distance_cm = self.sensor_offset_cm + rng.uniform(3.0, 8.0)
                self.refilling = False
        else:
            self.distance_cm += rng.uniform(1.5, 4.5)
            max_distance = self.height_cm + self.sensor_offset_cm - 10.0
            if self.distance_cm >= max_distance:
                self.refilling = True

        self.battery_pct = max(5.0, round(self.battery_pct - rng.uniform(0.0, 0.05), 2))
        rssi_dbm = rng.randint(-105, -62)

        return {
            "tankId": self.tank_id,
            "distanceCm": round(max(0.0, self.distance_cm), 2),
            "batteryPct": self.battery_pct,
            "rssiDbm": rssi_dbm,
            "ts": int(time.time() * 1000),
        }


def build_default_nodes(count: int = 10, seed: int = 42) -> list[SimulatedTankNode]:
    """Create simulated ESP32 tank nodes for buildings 01..count."""
    rng = random.Random(seed)
    nodes: list[SimulatedTankNode] = []
    for idx in range(1, count + 1):
        height_cm = 200.0
        sensor_offset_cm = 20.0
        initial_distance = rng.uniform(35.0, 175.0)
        nodes.append(
            SimulatedTankNode(
                tank_id=f"tank-{idx:02d}",
                height_cm=height_cm,
                sensor_offset_cm=sensor_offset_cm,
                distance_cm=initial_distance,
                battery_pct=round(rng.uniform(70.0, 100.0), 2),
                refilling=initial_distance > 165.0,
            )
        )
    return nodes


async def send_cycle(
    client: httpx.AsyncClient,
    *,
    telemetry_url: str,
    heartbeat_url: str,
    api_key: str,
    gateway_id: str,
    nodes: list[SimulatedTankNode],
    rng: random.Random,
) -> None:
    """Send one gateway heartbeat and telemetry readings for all simulated nodes."""
    headers = {"X-API-Key": api_key}

    hb_resp = await client.post(
        heartbeat_url,
        headers=headers,
        json={"status": "online", "ts": int(time.time() * 1000)},
    )
    if hb_resp.is_success:
        logger.info("Gateway '%s' heartbeat OK (%s)", gateway_id, hb_resp.status_code)
    else:
        logger.warning(
            "Gateway '%s' heartbeat failed (%s): %s",
            gateway_id,
            hb_resp.status_code,
            hb_resp.text,
        )

    for node in nodes:
        reading = node.step(rng)
        payload = {"gatewayId": gateway_id, **reading}
        response = await client.post(telemetry_url, headers=headers, json=payload)
        if response.is_success:
            body = response.json()
            live = body["live"]
            logger.info(
                "Tank %s -> %.1f%% (%.1f L) [%s] alert=%s",
                node.tank_id,
                live["levelPct"],
                live["liters"],
                body["status"],
                body.get("alertCreated"),
            )
        else:
            logger.warning(
                "Telemetry failed for %s (%s): %s",
                node.tank_id,
                response.status_code,
                response.text,
            )


async def run_simulator(
    *,
    base_url: str,
    api_prefix: str,
    api_key: str,
    gateway_id: str,
    interval_seconds: float,
    cycles: int,
    seed: int,
) -> None:
    """Run the telemetry simulator loop for a fixed number of cycles or indefinitely."""
    if not api_key:
        raise ValueError(
            "Simulator API key is missing. Set SIMULATOR_API_KEY or pass --api-key."
        )

    trimmed_base = base_url.rstrip("/")
    trimmed_prefix = "/" + api_prefix.strip("/")
    telemetry_url = f"{trimmed_base}{trimmed_prefix}/telemetry"
    heartbeat_url = f"{trimmed_base}{trimmed_prefix}/gateways/{gateway_id}/heartbeat"

    nodes = build_default_nodes(count=10, seed=seed)
    rng = random.Random(seed)
    cycle_num = 0

    async with httpx.AsyncClient(timeout=10.0) as client:
        while cycles == 0 or cycle_num < cycles:
            cycle_num += 1
            logger.info("Starting simulation cycle %d -> %s", cycle_num, telemetry_url)
            await send_cycle(
                client,
                telemetry_url=telemetry_url,
                heartbeat_url=heartbeat_url,
                api_key=api_key,
                gateway_id=gateway_id,
                nodes=nodes,
                rng=rng,
            )
            if cycles == 0 or cycle_num < cycles:
                await asyncio.sleep(interval_seconds)


def parse_args() -> argparse.Namespace:
    """Parse CLI arguments for the AquaLora telemetry simulator."""
    defaults = SimulatorSettings()
    parser = argparse.ArgumentParser(
        description="Simulate 10 AquaLora water tank nodes sending telemetry via gateway."
    )
    parser.add_argument("--base-url", default=defaults.simulator_base_url)
    parser.add_argument("--api-prefix", default=defaults.api_v1_prefix)
    parser.add_argument("--api-key", default=defaults.simulator_api_key)
    parser.add_argument("--gateway-id", default=defaults.simulator_gateway_id)
    parser.add_argument(
        "--interval",
        type=float,
        default=defaults.simulator_interval_seconds,
        help="Seconds between simulation cycles.",
    )
    parser.add_argument(
        "--cycles",
        type=int,
        default=0,
        help="Number of cycles to run (0 runs continuously).",
    )
    parser.add_argument("--seed", type=int, default=42)
    return parser.parse_args()


def main() -> None:
    """Entrypoint for running the AquaLora gateway simulator."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    )
    args = parse_args()
    try:
        asyncio.run(
            run_simulator(
                base_url=args.base_url,
                api_prefix=args.api_prefix,
                api_key=args.api_key,
                gateway_id=args.gateway_id,
                interval_seconds=args.interval,
                cycles=args.cycles,
                seed=args.seed,
            )
        )
    except KeyboardInterrupt:
        logger.info("Simulator stopped by user.")


if __name__ == "__main__":
    main()
