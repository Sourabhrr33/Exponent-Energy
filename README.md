# 🚌 Bus Charging Scheduler

A scheduler for electric buses sharing charging stations along a fixed route.
Each bus starts fully charged, can drive a bounded range, and must recharge at
intermediate stations — where a single charger forces buses to queue. The
scheduler decides **which stations each bus charges at** and **the order buses
use each charger**, then reports the full timeline.

Built as a **config-driven rule engine**, not a hard-coded solver: the route,
stations, chargers, operators, buses, battery, speed, optimisation weights, and
even *which rules and constraints are active* all live in scenario data files.
Growing the world or retuning the objective is a data edit; adding a new rule is
a new class plus one line of registration.

---

## Quick start

```bash
# 1. create an environment (Python 3.12)
python3.12 -m venv .venv
source .venv/bin/activate

# 2. install dependencies
pip install -r requirements.txt

# 3. run the app
streamlit run app.py
```

The app opens on the scenario dropdown. Pick a scenario to see its input, the
per-bus timetable, and the per-station charging order. The sidebar lets you
retune the optimisation weights live.

### Running the tests

```bash
pip install -r requirements-dev.txt
pytest
```

### Regenerating the scenario files

The five scenario files in `data/scenarios/` are generated from the brief's
departure tables:

```bash
python -m scripts.generate_scenarios
```

---

## Deployment (Streamlit Community Cloud)

1. Push this repository to GitHub (public).
2. Go to <https://share.streamlit.io>, **New app**, point it at your repo and
   `app.py`.
3. Streamlit Cloud reads `requirements.txt` and installs everything; no extra
   configuration is needed. `runtime.txt` pins Python 3.12.

The app is one process, in-memory, no database.

---

## Project layout

```
app.py                      # thin Streamlit shell — no business logic
src/
  domain/                   # pure business model (no framework imports)
    value_objects/          # BatterySpec, SimulationConfig, WeightConfig, Direction
    entities/               # Bus, Operator, Route/Segment, Station
    models/                 # Scenario, ChargingPlan, BusTimeline, SchedulerResult, ...
  scheduler/                # the UI-independent engine
    engine.py               # two-phase greedy orchestration
    strategies/             # Phase 1: feasible plan generation (Strategy pattern)
    rules/                  # Phase 2: soft objectives (Rule Engine pattern)
    constraints/            # hard rules that must always hold
    scoring/                # weighted aggregation of rule costs
    resources/              # charger reservation/availability
    policy.py               # weight-driven dispatch order
    registry.py             # the config-driven seam (name -> component)
  services/                 # scenario loading + engine composition (DI root)
  simulation/               # timeline builder (kinematics)
  ui/                       # formatting + Streamlit views (thin)
data/scenarios/             # the 5 scenarios, in the project's own JSON format
tests/                      # pytest suite
ARCHITECTURE.md             # design rationale + anticipated changes
```

See [ARCHITECTURE.md](ARCHITECTURE.md) for the *why*.

---

## How to… (operational guide)

Everything below is a **data change** unless it explicitly says "code".

### Change an optimisation weight

Edit the scenario file's `weights` block:

```jsonc
// data/scenarios/scenario_4.json
"weights": { "individual": 1.0, "operator": 2.0, "overall": 1.0 }
```

That is the single source of truth. Nothing in the engine hard-codes a weight —
each rule looks its weight up by key. You can also retune weights live from the
app sidebar without touching files. A weight you omit defaults to `1.0` (so a
new rule participates by default and is tuned *down*, never silently dropped).

### Add a charging station

Add it to the `stations` list and place it on the route's `nodes`/`segments`:

```jsonc
"stations": [ {"id": "A", "chargers": 1}, /* ... */ {"id": "E", "chargers": 1} ],
"routes": [{
  "nodes": ["Bengaluru", "A", "B", "C", "D", "E", "Kochi"],
  "segments": [ /* ... */, {"start": "D", "end": "E", "distance_km": 60},
                {"start": "E", "end": "Kochi", "distance_km": 40} ]
}]
```

The plan generator discovers the new station automatically (it walks whatever
stations exist within battery range). No code change.

### Add / double chargers at a station

Bump `chargers`:

```jsonc
{"id": "B", "chargers": 2}
```

The reservation resource runs `N` chargers in parallel with identical logic. No
code change.

### Add an operator

Add it to `operators` and reference it from buses:

```jsonc
"operators": [ /* ... */ {"id": "greenline", "name": "GreenLine"} ],
"buses": [ {"id": "bus-BK-11", "operator": "greenline", "route": "blr-kochi",
            "direction": "forward", "departure": "21:30"} ]
```

No code change.

### Add a new bus / route

Buses are entries in `buses`; routes are entries in `routes` (a bus's `route`
field names its route id). Multiple routes can list the same station id — they
then share that station's charger automatically. No code change.

### Add a new soft rule (code)

Three steps. (1) Write a `Rule` subclass — implement `name`, `weight_key`, and
`cost`:

```python
# src/scheduler/rules/charge_count_rule.py
from src.domain.models.bus_timeline import BusTimeline
from src.scheduler.context import SchedulingContext
from src.scheduler.rules.base import Rule

class ChargeCountRule(Rule):
    @property
    def name(self) -> str: return "charge_count"
    @property
    def weight_key(self) -> str: return "charge_count"
    def cost(self, candidate: BusTimeline, context: SchedulingContext) -> float:
        return candidate.charge_count        # penalise extra stops
```

(2) Register it (one line in `src/scheduler/rules/__init__.py`):

```python
RULE_REGISTRY.register("charge_count", ChargeCountRule)
```

(3) Activate and weight it in a scenario file:

```jsonc
"scheduler": { "rules": ["individual_wait", "operator_fairness",
                         "network_efficiency", "charge_count"] },
"weights":   { "individual": 1.0, "operator": 1.0, "overall": 1.0, "charge_count": 0.5 }
```

The engine, scorer, and UI need no changes — they iterate rules polymorphically.

### Add a new hard constraint (code)

Same shape: subclass `Constraint`, implement `validate(result, scenario) ->
list[Violation]`, register it in `src/scheduler/constraints/__init__.py`, and add
its name to a scenario's `scheduler.constraints`.

---

## What the scheduler optimises

Three tunable soft objectives (the `weights`):

| Weight       | Objective (from the brief)            | What it does here |
|--------------|---------------------------------------|-------------------|
| `individual` | no single bus waits too long          | first-come-first-served at the charger |
| `operator`   | each fleet runs smoothly as a group   | protects a *dominant* operator's fleet (see Scenario 4) |
| `overall`    | total network time is low             | serves earliest-finishing trips first |

On this homogeneous route (every bus drives the same 540 km) `individual` and
`overall` both reduce to efficient FCFS, so the lever that visibly bends the
schedule today is `operator`. That is a property of *this* world, not the design
— the three weights are independent hooks that diverge the moment an objective
makes them disagree (e.g. time-of-day electricity pricing). See
[ARCHITECTURE.md](ARCHITECTURE.md) for the full discussion and the list of
changes the data model was built to absorb.
