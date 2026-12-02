"""Replay stop plans with parallel vans and closure replanning.

simulate(case, stop_plan, router) plays a plan of station stops on the
road graph and returns an explicit-path solution for the official
evaluator plus the reroute log for the visualizer. The stop plan is the
{"routes": [{"truck_id", "stops": [{"station_id", "pickup", "drop"}]}]}
shape produced by allocation.to_stops(); the solution adds edge_ids to
every stop — the roads actually driven to reach it, "[]" when the van
already stands at the station node.

Semantics mirror benchmarks_v2/benchmark.py evaluate(): vans run from
minute 0 in (time, truck_id) order, a closure applies before an edge
entry when at_minute <= entry + 1e-9, an already-entered edge is always
finished, and stations are served drop-first against shared stock with
capacity and deadline checks. When a closure hits the undriven part of
a leg, the rest of the leg is recalculated from the node reached so far
and the driven prefix is kept; every such replan is recorded in the
reroute log with the fields VIZUALIZATOR_GUIDE expects (at_minute is
the recalculation time at the node; the console shows the receipt time
of the triggering event as well).

Closure events are applied at the first decision at or after their
at_minute (with the evaluator's 1e-9 tolerance). Trucks only make
decisions at node arrivals, so the closed set seen by every decision is
identical to evaluate()'s.

Failures raise SimulationError carrying a status for the solver:
"error" — the plan is invalid on its face or violates stock, load or
capacity while playing back (unknown ids, bad quantities); "incomplete"
— the plan cannot be finished as events unfold (no detour after a
closure, deadline overrun). truck_id and at_minute localize the cause.
"""
from heapq import heapify, heappop, heappush

EPS = 1e-9


class SimulationError(ValueError):
    """The candidate plan cannot be replayed as a valid complete solution."""

    def __init__(self, status, reason, truck_id=None, at_minute=None):
        self.status = status
        self.reason = reason
        self.truck_id = truck_id
        self.at_minute = at_minute
        where = f"truck {truck_id}" if truck_id else "plan"
        when = f" at minute {at_minute:g}" if at_minute is not None else ""
        super().__init__(f"[{status}] {where}{when}: {reason}")


class _Van:
    def __init__(self, truck):
        self.node = truck["start_node_id"]
        self.load = truck["initial_load"]
        self.capacity = truck["capacity"]
        self.stop_index = 0
        self.remaining = None  # undriven edge ids of the current leg
        self.leg_edges = []  # edges driven toward the current stop
        self.out_stops = []  # serialized stops with edge_ids


def _parse_stop_plan(stop_plan, stations, trucks):
    if (not isinstance(stop_plan, dict) or set(stop_plan) != {"routes"}
            or not isinstance(stop_plan["routes"], list)):
        raise SimulationError("error", "stop plan must contain only a routes list")
    routes = {}
    for route in stop_plan["routes"]:
        if (not isinstance(route, dict) or set(route) != {"truck_id", "stops"}
                or not isinstance(route["stops"], list)):
            raise SimulationError("error", "route must contain truck_id and stops only")
        tid = route["truck_id"]
        if tid not in trucks:
            raise SimulationError("error", f"unknown truck {tid}", tid)
        if tid in routes:
            raise SimulationError("error", f"repeated route for truck {tid}", tid)
        parsed = []
        for stop in route["stops"]:
            if not isinstance(stop, dict) or set(stop) - {"station_id", "pickup", "drop"}:
                raise SimulationError("error", f"invalid stop fields on truck {tid}", tid)
            sid = stop["station_id"]
            if sid not in stations:
                raise SimulationError("error", f"unknown station {sid}", tid)
            pickup, drop = stop.get("pickup", 0), stop.get("drop", 0)
            if type(pickup) is not int or type(drop) is not int or pickup < 0 or drop < 0:
                raise SimulationError("error", f"quantities must be non-negative integers at {sid}", tid)
            parsed.append({"station_id": sid, "pickup": pickup, "drop": drop})
        routes[tid] = parsed
    return routes


def simulate(case, stop_plan, router, *, verbose=False):
    """Return (solution, reroute_log) for the plan replayed on the case.

    The solution is the strict evaluator JSON: only routes, truck_id and
    stops with station_id, pickup/drop (omitted when zero) and edge_ids.
    The reroute log is {"reroutes": [...]} per VIZUALIZATOR_GUIDE.
    """
    edges = {edge["id"]: edge for edge in case["edges"]}
    stations = {s["id"]: s for s in case["stations"]}
    trucks = {t["id"]: t for t in case["trucks"]}
    period = case["period"]
    deadline = case["deadline_minutes"]
    routes = _parse_stop_plan(stop_plan, stations, trucks)

    stock = {sid: s["available"] for sid, s in stations.items()}
    events = sorted(case.get("events", []), key=lambda event: event["at_minute"])
    closed = set()
    closed_at = {}
    next_event = 0
    reroutes = []

    def deliver(cutoff):
        nonlocal next_event
        while next_event < len(events) and events[next_event]["at_minute"] <= cutoff + EPS:
            event = events[next_event]
            for edge_id in event["edge_ids"]:
                closed.add(edge_id)
                closed_at.setdefault(edge_id, event["at_minute"])
            if verbose:
                print(f"[t={event['at_minute']:g}] event received: "
                      f"closed edges {', '.join(sorted(event['edge_ids']))}")
            next_event += 1

    vans = {tid: _Van(trucks[tid]) for tid in routes}
    queue = [(0.0, tid) for tid in routes]
    heapify(queue)

    while queue:
        minute, tid = heappop(queue)
        deliver(minute)
        van = vans[tid]
        stops = routes[tid]
        while van.stop_index < len(stops):
            stop = stops[van.stop_index]
            sid = stop["station_id"]
            target = stations[sid]["node_id"]
            if van.remaining is None:
                path = router.path(van.node, target, frozenset(closed))
                if path is None:
                    raise SimulationError(
                        "incomplete", f"no route from {van.node} to {sid}", tid, minute)
                van.remaining = list(path.edge_ids)
            else:
                hit = sorted(edge_id for edge_id in van.remaining if edge_id in closed)
                if hit:
                    old = list(van.remaining)
                    path = router.path(van.node, target, frozenset(closed))
                    new = list(path.edge_ids) if path is not None else None
                    event_minute = min(closed_at[edge_id] for edge_id in hit)
                    reroutes.append({
                        "at_minute": minute, "truck_id": tid, "node_id": van.node,
                        "station_id": sid, "closed_edge_ids": hit,
                        "old_edge_ids": old, "new_edge_ids": new,
                    })
                    if verbose:
                        shown_new = ", ".join(new) if new else "(no detour)"
                        print(f"[t={minute:g}] {tid} at {van.node} toward {sid}: "
                              f"event received at t={event_minute:g}, "
                              f"reroute [{', '.join(old)}] -> [{shown_new}]")
                    if path is None:
                        raise SimulationError(
                            "incomplete",
                            f"no detour from {van.node} to {sid} after closing {hit}",
                            tid, minute)
                    van.remaining = list(path.edge_ids)
            if van.remaining:
                edge = edges.get(van.remaining[0])
                if edge is None or edge["from"] != van.node:
                    raise SimulationError(
                        "error", f"router path broken at {van.remaining[0]}", tid, minute)
                if edge["id"] in closed:
                    raise SimulationError(
                        "error", f"entering closed edge {edge['id']}", tid, minute)
                arrival = minute + edge["travel_minutes"][period]
                if arrival > deadline + EPS:
                    raise SimulationError(
                        "incomplete",
                        f"deadline {deadline:g} exceeded on {edge['id']} "
                        f"(arrival {arrival:g})", tid, minute)
                van.leg_edges.append(edge["id"])
                van.remaining.pop(0)
                van.node = edge["to"]
                heappush(queue, (arrival, tid))
                break
            # Standing at the stop's node: drop first, then pick up.
            pickup, drop = stop["pickup"], stop["drop"]
            if drop > van.load or pickup > stock[sid] + drop:
                raise SimulationError(
                    "error", f"insufficient stock or load at {sid}", tid, minute)
            load = van.load - drop + pickup
            if load > van.capacity:
                raise SimulationError("error", f"capacity exceeded at {sid}", tid, minute)
            stock[sid] += drop - pickup
            van.load = load
            out = {"station_id": sid}
            if pickup > 0:
                out["pickup"] = pickup
            if drop > 0:
                out["drop"] = drop
            out["edge_ids"] = list(van.leg_edges)
            van.out_stops.append(out)
            van.stop_index += 1
            van.leg_edges = []
            van.remaining = None

    deliver(float("inf"))  # log events past the last departure as received
    solution = {"routes": [{"truck_id": tid, "stops": vans[tid].out_stops}
                           for tid in routes]}
    return solution, {"reroutes": reroutes}
