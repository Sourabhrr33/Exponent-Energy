# Architecture

This document explains **what** the scheduler is, **why** it is built this way,
and — most importantly — the **set of future changes the data model was designed
to absorb without a rewrite**, with a concrete account of how each is handled.

---

## 1. The problem, restated as an engineering brief

Electric buses run both directions along `Bengaluru → A → B → C → D → Kochi`.
Each bus leaves fully charged with a 240 km range; the trip is 540 km, so every
bus must charge **at least twice** at the intermediate stations A/B/C/D. Each
station has one charger, so buses contend. The scheduler must decide, per bus,
*which* stations it uses and, per charger, *who goes first* — optimising three
tunable soft objectives while never breaking the hard rules (range, one-bus-per-
charger, route order).

The brief is explicit that the real value is **not** today's 20-bus instance but
a framework that survives the world changing: more stations, more chargers, more
operators, more routes, new rules, retuned weights, different physics. So the
design question is *"what is the smallest set of moving parts, and how do I keep
each change confined to one of them?"*

---

## 2. Approach and framework choice

### A two-phase greedy over a rule engine

The scheduler separates the **feasibility** question from the **preference**
question, because they have different shapes:

* **Phase 1 — feasible plan generation (Strategy pattern).** For each bus, a
  `ChargingPlanStrategy` enumerates every charging plan (sequence of stations)
  that satisfies the hard *range* rule, by walking the route and only ever
  extending to a station reachable on a full battery. This is a pure function of
  geometry + battery; it knows nothing about time, contention, or weights.

* **Phase 2 — weighted selection + contention ordering (Rule Engine pattern).**
  Buses are committed in a weight-driven **dispatch order**; then, for each bus
  in turn, every feasible plan is priced against the *live* charger reservations
  by a set of **soft rules** combined through a **weighted scorer**, and the
  cheapest plan is committed. Because pricing sees the reservations already made,
  plan choice is contention-aware and load spreads across stations on its own.

The charger itself is modelled as a **resource** (`StationAvailability`) holding
each charger's busy intervals. Asking for the earliest free slot is a pure query;
committing a plan is the explicit mutation. This is what makes "1 charger" vs "N
chargers" a parameter rather than a rewrite.

### Why a greedy + rule engine, and not an ILP/CP solver?

An exact optimiser (CP-SAT, MILP) would find provably optimal schedules, and the
architecture deliberately leaves room to drop one in (see §6). But for the stated
goals it is the wrong default:

* **The objective is unsettled.** The brief says weights *will* change and new
  rules *will* be added as the team learns what matters operationally. A rule
  engine lets a new objective be a small, isolated class; encoding the same
  objective as solver constraints/penalty terms is far more invasive and couples
  every objective to the solver's modelling API.
* **Explainability is a first-class requirement.** Reviewers must look at a
  schedule and judge whether the order "makes sense given the weights." The
  greedy produces a transparent, per-bus `ScoreBreakdown` showing exactly which
  rule and weight drove each decision. Solver duals don't.
* **It scales operationally, not just computationally.** "Built to scale" in the
  brief is about the *team* adding rules and the *world* growing without a
  rewrite — not nanoseconds. The greedy is `O(buses × plans × stations)` and
  handles the scenarios instantly, while keeping every extension point cheap.

The crucial property is that **the engine is a thin coordinator**: strategy,
rules, constraints, scorer and dispatch order are all injected. Replacing the
greedy with a solver later means writing a new `SchedulingEngine` that consumes
the *same* injected pieces — the domain, rules, constraints, data files and UI
are untouched.

### Patterns, and where they live

| Pattern | Where | Why |
|---|---|---|
| **Strategy** | `ChargingPlanStrategy`, `ScoreCalculator`, `DispatchOrder` | Swap an algorithm (plan generation, scoring aggregation, contention order) by name from data. |
| **Rule Engine** | `Rule` + `RULE_REGISTRY` + `WeightedSumScoreCalculator` | Objectives are independent, polymorphic cost functions summed with weights — no `if/else` ladder, no engine edit to add one. |
| **Specification / Constraint** | `Constraint` + `CONSTRAINT_REGISTRY` | Hard rules validate a finished schedule and report every breach; adding one is a new class. |
| **Registry / Config-driven** | `Registry`, the `scheduler` block in each scenario | A scenario names the strategy/rules/constraints/dispatch it wants; the service resolves names to instances. Behaviour changes from data. |
| **Dependency Injection** | `SchedulingEngine.__init__`, `SchedulerService` | The engine owns no concrete policy; the service is the single composition root. |
| **Value Object / Entity (DDD)** | `domain/value_objects`, `domain/entities` | Immutable, equality-by-value physics vs. identity-bearing actors, with no framework dependencies. |
| **Anti-corruption layer** | `ScenarioSchema` (Pydantic) → domain | JSON parsing/validation is isolated from the domain; the file format can evolve without touching the engine. |

### Clean Architecture / dependency direction

The dependency arrow points inward and never out:

```
ui ─▶ services ─▶ scheduler ─▶ domain
                  simulation ─▶ domain
```

`domain/` imports nothing but the standard library — no Streamlit, no pandas, no
Pydantic, no scheduler. The engine is fully usable (and tested) headless; the UI
is a thin rendering shell that calls one service method and formats the result.

---

## 3. The data model

A **scenario is the data structure.** One JSON file fully describes a world —
not just the buses, but the route, stations, chargers, battery, speed, weights,
and the active rules/constraints/strategy/dispatch. The engine reads everything
through this model; nothing about "4 stations, 3 operators, 1 charger" is baked
into code.

### On-disk shape (annotated)

```jsonc
{
  "id": "scenario-4",
  "name": "Operator-heavy",
  "description": "...",
  "battery":   { "range_km": 240, "charge_duration_min": 25 },
  "simulation":{ "speed_kmph": 60 },
  "weights":   { "individual": 1.0, "operator": 2.0, "overall": 1.0 },
  "scheduler": {                       // which behaviour to use — all by name
    "strategy":    "all_feasible",
    "dispatch":    "weighted",
    "rules":       ["individual_wait", "operator_fairness", "network_efficiency"],
    "constraints": ["battery_range", "charger_capacity", "route_order"]
  },
  "routes":    [ { "id": "blr-kochi", "nodes": [...], "segments": [...] } ],  // N routes
  "stations":  [ { "id": "A", "chargers": 1 }, ... ],                          // N stations, M chargers
  "operators": [ { "id": "kpn", "name": "KPN" }, ... ],                        // N operators
  "buses":     [ { "id": "bus-BK-01", "operator": "kpn",
                   "route": "blr-kochi", "direction": "forward",
                   "departure": "19:00" }, ... ]
}
```

### Key modelling decisions (and the foresight behind them)

* **A route is an ordered node list + segment distances; a node is a charging
  station iff it appears in `stations`.** Endpoints are plain nodes. This means
  adding/moving a station or changing a distance is a pure edit to two arrays,
  and the same topology serves both travel directions.
* **Direction is an *orientation over one route*, not a second route.** Forward
  and reverse buses share one physical route and therefore one set of charger
  resources (keyed by station id) — exactly how stations are shared in reality.
* **Stations carry only static config (`charger_count`, open `attributes`); live
  availability lives in a separate resource.** Charger count is data; "who is
  plugged in when" is runtime state. Scaling 1→N chargers touches neither the
  station definition nor the engine.
* **Buses are *requests*, not stateful vehicles.** A bus names route, direction,
  operator, departure, and an open `attributes` bag (priority, driver shift, …).
  The scheduler turns a request into a `BusTimeline` output. Immutable input →
  re-runnable, trivially testable engine.
* **Weights are a named bag, looked up per rule by key.** The three soft
  objectives are just the keys shipping today; a new objective is a new key.
* **Every actor has an open `attributes` map.** `Operator`, `Station`, `Bus` all
  carry one, so an SLA target, a charger power rating, or a priority tier can be
  attached and consumed by a future rule without a schema migration.
* **Derived values are never stored.** `total_wait`, `trip_min`, `wait_min` are
  computed from the underlying sessions, so they can never drift out of sync.

### Input vs. output, cleanly separated

`Scenario` (+ `Bus`, `Route`, `Station`, `Operator`) is **input**. The scheduler
emits `SchedulerResult`: a tuple of `BusTimeline`s (per-bus output — plan,
sessions with waits, arrival), a per-station `StationVisit` ordering, a per-bus
`ScoreBreakdown` (the audit trail), and any `Violation`s. The result is a
self-contained, serialisable value the UI renders and tests assert on directly.

---

## 4. Tunability: changing a weight

A weight is **one value in one obvious place** — the scenario's `weights` block:

```jsonc
"weights": { "individual": 1.0, "operator": 2.0, "overall": 1.0 }
```

There is no weight literal anywhere in the engine. The scorer asks each rule for
its `weight_key` and looks the value up:

```python
# src/scheduler/scoring/scorer.py
weight = weights.for_key(rule.weight_key)     # the ONLY place a weight is applied
contribution = RuleContribution(rule.name, rule.weight_key, weight,
                                raw_cost=rule.cost(candidate, context))
```

You can also retune live from the app sidebar (it defaults to the file's
weights). A missing key resolves to `1.0` rather than raising, so a freshly
added rule participates by default and is tuned *down*, never silently dropped.

---

## 5. Extensibility: adding a rule (the live-interview test)

Adding the soft rule "prefer fewer charging stops" is three steps, none of which
touch the engine, scorer, or UI:

```python
# 1. src/scheduler/rules/charge_count_rule.py  — a new class
class ChargeCountRule(Rule):
    @property
    def name(self) -> str: return "charge_count"
    @property
    def weight_key(self) -> str: return "charge_count"
    def cost(self, candidate: BusTimeline, context: SchedulingContext) -> float:
        return candidate.charge_count
```

```python
# 2. src/scheduler/rules/__init__.py  — one line of registration
RULE_REGISTRY.register("charge_count", ChargeCountRule)
```

```jsonc
// 3. a scenario file — activate + weight it
"scheduler": { "rules": [..., "charge_count"] },
"weights":   { ..., "charge_count": 0.5 }
```

A new **hard constraint** is the same shape against the `Constraint` interface
and `CONSTRAINT_REGISTRY`. The scorer iterates rules polymorphically and the
validator iterates constraints polymorphically — there is no central switch to
edit.

---

## 6. Anticipated changes — and why none of them is a rewrite

This is the heart of the design. For each plausible next ask, here is the *seam*
that absorbs it. "Data" = edit a scenario file. "New class" = add a class +
register it. "Localised" = a change behind one existing interface, not a spread.

| # | Future change | How it's absorbed | Effort |
|---|---|---|---|
| 1 | **More stations** | Add to `stations` + route `nodes`/`segments`. The plan generator walks whatever stations exist within range. | Data |
| 2 | **More buses / operators** | Add to `buses` / `operators`. The engine iterates collections; nothing assumes counts. | Data |
| 3 | **More chargers at a station** (double capacity) | Bump `chargers`. `StationAvailability` runs N chargers in parallel with identical logic. | Data |
| 4 | **Multiple routes sharing stations** | Add to `routes`; a bus's `route` field names its route. Stations are keyed by id globally, so two routes naming the same station share its charger automatically. | Data |
| 5 | **Change a segment distance / move a station** | Edit `segments`. All distances are read through `Route`; range feasibility and timings recompute. | Data |
| 6 | **Different battery range / charge time** | Edit `battery`. Plan generation and the range constraint read the range through `BatterySpec`; nothing hard-codes 240. | Data |
| 7 | **Retune weights** | Edit `weights` (or the sidebar). Looked up by key in one place. | Data |
| 8 | **Priority buses** (jump the queue) | Set `"attributes": {"priority": 10}` on a bus. The dispatch order already sorts by `-priority` first (default 0 = no effect today). | Data |
| 9 | **Charger outage / maintenance window** | A charger that's down is a *reservation it was born with*. `StationAvailability` already models arbitrary busy intervals, so seeding an outage window is a 1-line read in the resource factory (parsed from station `attributes` at load). | Localised |
| 10 | **Time-of-day electricity pricing** | A new `EnergyCostRule` whose `cost` reads the tariff at each session's time, with key `"energy_cost"`. This is the case where `overall` (cost-time) and `individual` (pure time) *diverge* — the independent weight hooks earn their keep. | New class |
| 11 | **Operator SLAs** | SLA target → `operator.attributes`. A soft `SlaRule` penalises projected breaches, or a hard `SlaConstraint` forbids them. Read from data, registered once. | New class |
| 12 | **Multiple charger types / power** | Charge duration is read in exactly one place (`TimelineBuilder`). Replace the fixed `battery.charge_duration_min` with a `ChargingModel.duration(station, bus, soc)` lookup behind an interface — a localised swap, not an engine change. | Localised |
| 13 | **Dynamic charging duration** (state-of-charge curve) | Same single seam as #12: the charging model becomes a function of state instead of a constant. | Localised |
| 14 | **Battery degradation** (per-bus range) | Move the `BatterySpec` reference from the scenario to the bus (or operator). The plan generator and range constraint already read range through a `BatterySpec` object, so this is a field relocation, not new logic. | Localised |
| 15 | **Traffic / variable speed** | Travel time is computed only via `SimulationConfig.travel_minutes(distance)`. A traffic-aware model implements the same seam (taking segment + time-of-day) and is injected; the builder is unchanged in shape. | Localised |
| 16 | **A different scheduling algorithm** (exact solver, metaheuristic, event-sim) | Write a new engine that consumes the same injected strategy/rules/constraints/scorer. The `SchedulerService` wires it; domain, data, and UI are untouched. | New class |
| 17 | **A new optimisation objective in general** | New `Rule` + register + add its weight key. (See §5.) | New class |
| 18 | **A new hard rule in general** | New `Constraint` + register + list it in `scheduler.constraints`. | New class |
| 19 | **A new file format / extra input fields** | Pydantic `ScenarioSchema` is an anti-corruption layer; add a field or accept a new time format there and map it in `to_domain()`. The domain and engine never see JSON. | Localised |

The honest test the brief poses — *"if I told you tomorrow something is
different, what's the chance your code breaks?"* — comes out near zero for rows
1–8 (pure data), and confined to one named seam for the rest. The reason is
uniform: **every quantity the engine needs is read through an object or a
registry, never a literal.**

---

## 7. How "who charges first" responds to the weights

On this homogeneous route every bus drives the same 540 km, so serving in
arrival order (FCFS) is near-optimal for *both* the worst single wait
(`individual`) and the total wait (`overall`) — the two objectives genuinely
coincide here. The objective that pulls away from FCFS is `operator`, which
keeps a fleet flowing as a cohesive group. The dispatch order encodes this
directly:

```
excess    = max(0, operator_weight − mean(individual_weight, overall_weight))
dominance = how far an operator exceeds its fair share of the fleet, in [0, 1]
priority  = fcfs_rank − excess · dominance        # lower charges first
```

So at the default (all weights equal) `excess` is 0 and the schedule is pure
efficient FCFS; raise `operator` and over-represented fleets (Scenario 4's KPN,
which owns 8 of 10 outbound buses) are pulled forward and run near-wait-free
while smaller operators absorb the slack. Balanced fleets (Scenarios 1/2/5) have
`dominance ≈ 0` and are therefore correctly *immune* to the operator weight at
any setting — only the scenario the brief built to showcase operator weighting
actually responds to it.

That `individual` and `overall` align is a property of *this* world, not the
design. They are independent hooks; an objective that makes them disagree —
electricity pricing (#10), where `overall` weighs cost and `individual` weighs
time — pulls them apart with no code change. (Plan-scoring rules and the dispatch
order both read the same three weights, so the objective is tuned from one place.)

---

## 8. Assumptions made

These are the gaps in the spec I closed; each is defensible and isolated to data
or one seam:

1. **Speed = 60 km/h**, so a 100 km segment is 100 minutes (the brief's example).
   It is a single `simulation.speed_kmph` value, trivially changed.
2. **Time is minutes since 00:00**, departures are `"HH:MM"`. Trips legitimately
   finish after midnight; the UI shows a `+1d` marker. Times beyond one day are
   handled (no wrap).
3. **Charging is exactly 25 minutes, always to full** (the brief). Modelled as a
   single duration read in one place so a power/SoC model can replace it (#12/#13).
4. **The scheduler may add charges beyond the minimum** if a feasible plan with
   an extra stop scores better; in practice the network-time rule keeps every bus
   at the minimum two charges on this route, which the tests assert.
5. **Dispatch order is the contention lever; plan scoring picks stations.** Both
   read the same weights. FCFS is the fair default for "who goes first"; weights
   bend it.
6. **A bus that has no feasible plan is a hard error** (`InfeasibleScenarioError`),
   surfaced in the UI — an infeasible world should fail loudly, not silently drop
   a bus.
7. **Greedy, not optimal.** The schedules are sound and defensible, not provably
   minimal. The architecture is explicitly built so an exact engine can replace
   the greedy without disturbing anything else (#16).
8. **In-memory, no persistence** (per the brief's "no DB"). Scenarios are files;
   results are recomputed and cached per (scenario, weights).

---

## 9. What's done, what isn't, what's next

**Done.** All five scenarios load, schedule, and pass hard-constraint validation;
20-bus contention is handled; both directions share chargers; weights are tunable
from file *and* live UI; the dominant-fleet scenario visibly responds to operator
weight; 88 tests cover geometry, plan generation (including the <2-charge
battery paths), the charger resource, the timeline builder, rules, scoring,
constraints, dispatch, the loader, formatting, reverse/mixed-direction and
multi-charger contention, and headline-number regressions for all five
scenarios end-to-end.

**Not done / deliberately out of scope.** No exact optimiser (greedy by design);
no persistence; no auth; the charging-duration, traffic, and per-bus-battery
seams (#12–#15) are designed-for but not implemented, since no scenario needs
them yet.

**Next, in priority order.** (1) Wire the outage and energy-pricing examples end
to end as a living demonstration of the seams. (2) Add a `MinimiseMakespan`
dispatch and a CP-SAT engine behind the same interfaces to benchmark the greedy.
(3) A small Gantt visual of the per-station timelines.
