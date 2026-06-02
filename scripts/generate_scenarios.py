"""Emit the five scenario JSON files from the brief's departure tables.

Run with ``python -m scripts.generate_scenarios``. The generated files are the
real, committed deliverable; this script exists so the 100 bus records are
transcribed once, mechanically, and can be regenerated if the world changes.
The shared "world" (route, stations, operators, battery, speed) lives here once
and is stamped into every self-contained scenario file.
"""
from __future__ import annotations

import json
from pathlib import Path

OUTPUT_DIR = Path(__file__).resolve().parent.parent / "data" / "scenarios"

ROUTE = {
    "id": "blr-kochi",
    "nodes": ["Bengaluru", "A", "B", "C", "D", "Kochi"],
    "segments": [
        {"start": "Bengaluru", "end": "A", "distance_km": 100},
        {"start": "A", "end": "B", "distance_km": 120},
        {"start": "B", "end": "C", "distance_km": 100},
        {"start": "C", "end": "D", "distance_km": 120},
        {"start": "D", "end": "Kochi", "distance_km": 100},
    ],
}
STATIONS = [{"id": s, "chargers": 1} for s in ("A", "B", "C", "D")]
OPERATORS = [
    {"id": "kpn", "name": "KPN"},
    {"id": "freshbus", "name": "Freshbus"},
    {"id": "flixbus", "name": "Flixbus"},
]
BATTERY = {"range_km": 240, "charge_duration_min": 25}
SIMULATION = {"speed_kmph": 60}
DEFAULT_WEIGHTS = {"individual": 1.0, "operator": 1.0, "overall": 1.0}


def bus(index: int, operator: str, direction: str, departure: str) -> dict:
    prefix = "BK" if direction == "forward" else "KB"
    return {
        "id": f"bus-{prefix}-{index:02d}",
        "operator": operator,
        "route": "blr-kochi",
        "direction": direction,
        "departure": departure,
    }


def forward(rows: list[tuple[str, str]]) -> list[dict]:
    return [bus(i, op, "forward", dep) for i, (op, dep) in enumerate(rows, start=1)]


def reverse(rows: list[tuple[str, str]]) -> list[dict]:
    return [bus(i, op, "reverse", dep) for i, (op, dep) in enumerate(rows, start=1)]


# (operator, departure) ordered by bus index.
SCENARIO_1 = {
    "forward": [
        ("kpn", "19:00"), ("freshbus", "19:15"), ("flixbus", "19:30"), ("kpn", "19:45"),
        ("freshbus", "20:00"), ("flixbus", "20:15"), ("kpn", "20:30"), ("freshbus", "20:45"),
        ("flixbus", "21:00"), ("kpn", "21:15"),
    ],
    "reverse": [
        ("freshbus", "19:00"), ("flixbus", "19:15"), ("kpn", "19:30"), ("freshbus", "19:45"),
        ("flixbus", "20:00"), ("kpn", "20:15"), ("freshbus", "20:30"), ("flixbus", "20:45"),
        ("kpn", "21:00"), ("freshbus", "21:15"),
    ],
}
SCENARIO_2 = {
    "forward": [
        ("kpn", "19:00"), ("freshbus", "19:08"), ("flixbus", "19:16"), ("kpn", "19:24"),
        ("freshbus", "19:32"), ("flixbus", "19:40"), ("kpn", "19:48"), ("freshbus", "20:03"),
        ("flixbus", "20:18"), ("kpn", "20:33"),
    ],
    "reverse": [
        ("freshbus", "19:00"), ("flixbus", "19:08"), ("kpn", "19:16"), ("freshbus", "19:24"),
        ("flixbus", "19:32"), ("kpn", "19:40"), ("freshbus", "19:48"), ("flixbus", "20:03"),
        ("kpn", "20:18"), ("freshbus", "20:33"),
    ],
}
SCENARIO_3 = {
    "forward": SCENARIO_1["forward"],
    "reverse": [
        ("freshbus", "19:00"), ("flixbus", "19:35"), ("kpn", "20:10"), ("freshbus", "20:45"),
    ],
}
SCENARIO_4 = {
    "forward": [
        ("kpn", "19:00"), ("kpn", "19:15"), ("kpn", "19:30"), ("kpn", "19:45"),
        ("kpn", "20:00"), ("kpn", "20:15"), ("kpn", "20:30"), ("kpn", "20:45"),
        ("freshbus", "21:00"), ("flixbus", "21:15"),
    ],
    "reverse": SCENARIO_1["reverse"],
}
SCENARIO_5 = {
    "forward": [
        ("kpn", "19:00"), ("freshbus", "19:08"), ("flixbus", "19:16"), ("kpn", "19:24"),
        ("freshbus", "19:32"), ("flixbus", "19:40"), ("kpn", "19:48"), ("freshbus", "19:56"),
        ("flixbus", "20:04"), ("kpn", "20:12"),
    ],
    "reverse": [
        ("freshbus", "19:00"), ("flixbus", "19:08"), ("kpn", "19:16"), ("freshbus", "19:24"),
        ("flixbus", "19:32"), ("kpn", "19:40"), ("freshbus", "19:48"), ("flixbus", "19:56"),
        ("kpn", "20:04"), ("freshbus", "20:12"),
    ],
}


def scenario(
    scenario_id: str,
    name: str,
    description: str,
    rows: dict[str, list[tuple[str, str]]],
    weights: dict[str, float] | None = None,
) -> dict:
    return {
        "id": scenario_id,
        "name": name,
        "description": description,
        "battery": BATTERY,
        "simulation": SIMULATION,
        "weights": weights or DEFAULT_WEIGHTS,
        "scheduler": {
            "strategy": "all_feasible",
            "dispatch": "weighted",
            "rules": ["individual_wait", "operator_fairness", "network_efficiency"],
            "constraints": ["battery_range", "charger_capacity", "route_order"],
        },
        "routes": [ROUTE],
        "stations": STATIONS,
        "operators": OPERATORS,
        "buses": forward(rows["forward"]) + reverse(rows["reverse"]),
    }


SCENARIOS = [
    ("scenario_1.json", scenario(
        "scenario-1", "Even spacing",
        "Buses depart every 15 minutes in each direction starting 19:00. Baseline case.",
        SCENARIO_1)),
    ("scenario_2.json", scenario(
        "scenario-2", "Bunched start",
        "Both directions depart every 8 min over the first ~50 min, then space out. "
        "Heavy early contention.",
        SCENARIO_2)),
    ("scenario_3.json", scenario(
        "scenario-3", "Asymmetric load",
        "10 buses Bengaluru->Kochi (15 min spacing), only 4 Kochi->Bengaluru. "
        "Uneven traffic across directions.",
        SCENARIO_3)),
    ("scenario_4.json", scenario(
        "scenario-4", "Operator-heavy",
        "KPN dominates the Bengaluru->Kochi fleet (8 of 10). Operator weight raised to 2.0 "
        "so tuning it visibly changes the schedule.",
        SCENARIO_4, weights={"individual": 1.0, "operator": 2.0, "overall": 1.0})),
    ("scenario_5.json", scenario(
        "scenario-5", "Worst-case convergence",
        "All 20 buses dispatched within a 72-minute window (every 8 min) from both ends. "
        "They collide at the inner stations. Maximum contention.",
        SCENARIO_5)),
]


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    for filename, payload in SCENARIOS:
        path = OUTPUT_DIR / filename
        path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        print(f"wrote {path} ({len(payload['buses'])} buses)")


if __name__ == "__main__":
    main()
