"""Constraint-first batching, setup sequencing and one-change counterfactuals.

The unit of work is a quantity of a fully specified operation.  Setup time is
estimated on one reconfigurable line and excludes all per-piece runtime.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from math import isfinite
from typing import NamedTuple

DEFAULTS = {
    "tolerance_mm": 0.10,
    "hourly_rate_usd": 90.0,
    "operation_reset_min": 12.0,
    "batch_change_min": 1.0,
    "material_min": 5.0,
    "fixture_min": 2.0,
    "interface_min": 1.0,
    "style_min": 4.0,
    "custom_min": 2.0,
    "qualification_cost_usd": 10.0,
    "per_unit_delta_usd": 0.0,
}
OPERATIONS = (
    "Prepare bodies",
    "Form necks",
    "Prepare seals",
    "Prepare lids",
    "Finish or print",
    "Fit sleeves",
    "Final assembly",
)


def _number(x, name, *, positive=False):
    if type(x) not in (float, int) or not isfinite(x) or x < 0 or (positive and x == 0):
        raise ValueError(f"Invalid numeric value for {name}: {x!r}")
    return x


def _validate(products, settings):
    if not products or not isinstance(products, list):
        raise ValueError("Expected a nonempty list of verified product variants")
    if not isinstance(settings, dict) or settings.keys() - DEFAULTS.keys():
        raise ValueError(f"Expected settings from {list(DEFAULTS)}")
    config = DEFAULTS | settings
    for k, v in config.items():
        _number(v, k)
    seen = set()
    for p in products:
        for key in ("id", "material", "lid", "finish", "accessory"):
            if not isinstance(p.get(key), str) or not p[key].strip():
                raise ValueError(f"Missing {key}")
        custom = p.get("custom_id", p["id"])
        if not isinstance(custom, str) or not custom.strip():
            raise ValueError("Missing customization identifier")
        if p["id"] in seen:
            raise ValueError(f"Duplicate order ID: {p['id']}")
        seen.add(p["id"])
        if type(p.get("qty")) is not int or p["qty"] <= 0:
            raise ValueError(f"Invalid quantity for {p['id']}")
        for k in ("diameter", "height", "neck", "gasket", "target"):
            _number(p.get(k), k, positive=True)
        for k in ("neck", "gasket"):
            if abs(p[k] - p["target"]) > config["tolerance_mm"] + 1e-9:
                raise ValueError(f"Unresolved {k} deviation in {p['id']}")
        if not isinstance(p.get("alternatives", []), list):
            raise ValueError("alternatives must be a list of accepted interface sizes")
        locks = p.get("locked", [])
        if not isinstance(locks, list) or any(not isinstance(x, str) for x in locks):
            raise ValueError("locked must be a list of field names")
        for alt in p.get("alternatives", []):
            _number(alt, "alternatives", positive=True)
    return config


def _mm(x):
    return str(int(x)) if x == int(x) else str(x)


@dataclass(frozen=True)
class _Spec:
    """Exact typed keys prevent accidental merges of merely similar parts."""

    step: int
    material: str = ""
    fixture: str = ""
    interface: float | None = None
    style: str = ""
    custom: str = ""
    order: str = ""
    seat: float | None = None

    def label(self):
        attrs = [self.material, self.fixture]
        if self.interface is not None:
            attrs.append(f"{_mm(self.interface)} mm")
        if self.seat is not None:
            attrs.append(f"seat={_mm(self.seat)} mm")
        attrs.extend(
            [
                self.style,
                f"custom={self.custom}" if self.custom else "",
                f"order={self.order}" if self.order else "",
            ]
        )
        return " / ".join(x for x in attrs if x)


def _route(p):
    """One unit per part. Mandatory predecessor relation is the yield order."""
    material = p["material"]
    fixture = f"{_mm(p['diameter'])}x{_mm(p['height'])} mm"
    custom = p.get("custom_id", p["id"])
    target = p["target"]
    yield _Spec(1, material, fixture, target)
    yield _Spec(2, material, fixture, p["neck"], seat=target)
    yield _Spec(3, interface=p["gasket"])
    yield _Spec(4, interface=target, style=p["lid"])
    if p["finish"] != "none":
        yield _Spec(5, material, fixture, target, p["finish"], custom)
    if p["accessory"] != "none":
        yield _Spec(6, material, fixture, style=p["accessory"], custom=custom)
    yield _Spec(7, material, fixture, target, p["lid"], order=p["id"])


class _Lot(NamedTuple):
    spec: _Spec
    ids: tuple[str, ...]
    quantity: int


def _transition(a, b, cfg):
    """Return additive, symmetric setup charges, independent of lot size."""
    if a is None or a == b:
        return {}
    if a.step != b.step:
        return {"operation_reset_min": cfg["operation_reset_min"]}
    charges = {"batch_change_min": cfg["batch_change_min"]}
    for key in ("material", "fixture", "interface", "style", "custom"):
        if getattr(a, key) != getattr(b, key) or (key == "interface" and a.seat != b.seat):
            charges[key + "_min"] = cfg[key + "_min"]
    return charges


def _sequence(lots, cfg):
    """Shortest open path starting at a most-shared lot, within one step."""
    n = len(lots)
    if n < 3:
        return lots
    # Round to micro-minutes once to avoid breaking ties on floating noise.
    d = [[round(sum(_transition(a.spec, b.spec, cfg).values()) * 1_000_000) for b in lots] for a in lots]
    starts = [i for i, x in enumerate(lots) if len(x.ids) == len(lots[0].ids)]

    if n <= 10:

        @lru_cache(None)
        def solve(last, remaining):
            if not remaining:
                return 0, ()
            best = None
            for j in range(n):
                if remaining & (1 << j):
                    cost, tail = solve(j, remaining ^ (1 << j))
                    option = (d[last][j] + cost, (j,) + tail)
                    if best is None or option < best:
                        best = option
            return best

        paths = []
        for i in starts:
            cost, tail = solve(i, ((1 << n) - 1) ^ (1 << i))
            paths.append((cost, (i,) + tail))
        _, order = min(paths)
        solve.cache_clear()
    else:
        # Include the batched baseline as a candidate. Reversing a segment
        # changes only its two boundary edges for symmetric transition costs.
        def cost(path):
            return sum(d[a][b] for a, b in zip(path, path[1:], strict=False))

        order = list(range(n))
        for start in starts[:3]:
            path = [start]
            left = set(range(n)) - {start}
            while left:
                j = min(left, key=lambda i: (d[path[-1]][i], i))
                path.append(j)
                left.remove(j)
            if cost(path) < cost(order):
                order = path
        for _ in range(12):
            best = (0, 0, 0)
            for i in range(1, n - 1):
                a, b = order[i - 1], order[i]
                for j in range(i + 1, n):
                    c = order[j]
                    saving = d[a][b] - d[a][c]
                    if j + 1 < n:
                        e = order[j + 1]
                        saving += d[c][e] - d[b][e]
                    if saving > best[0]:
                        best = (saving, i, j)
            saving, i, j = best
            if not saving:
                break
            order[i : j + 1] = reversed(order[i : j + 1])
    return [lots[i] for i in order]


def _schedules(products, cfg):
    original, bom = [], []
    groups = {}
    for p in products:
        parts = []
        for spec in _route(p):
            lot = _Lot(spec, (p["id"],), p["qty"])
            original.append(lot)
            groups.setdefault(spec, []).append(lot)
            if spec.step != 7:
                parts.append(
                    {"step": spec.step, "operation": OPERATIONS[spec.step - 1], "spec": spec.label()}
                )
        bom.append({"id": p["id"], "quantity": p["qty"], "parts": parts})

    stages = [[] for _ in OPERATIONS]
    for spec, members in groups.items():
        stages[spec.step - 1].append(
            _Lot(spec, tuple(m.ids[0] for m in members), sum(m.quantity for m in members))
        )
    batched, optimized = [], []
    for stage in stages:
        stage.sort(key=lambda lot: -len(lot.ids))  # stable by first appearance
        batched.extend(stage)
        optimized.extend(_sequence(stage, cfg))
    return original, batched, optimized, bom


def _score(lots, cfg):
    previous, rows = None, []
    for lot in lots:
        spec = lot.spec
        charges = _transition(previous, spec, cfg)
        minutes = round(sum(charges.values()), 6)
        cost = round(minutes * cfg["hourly_rate_usd"] / 60, 6)
        rows.append(
            {
                "step": spec.step,
                "operation": OPERATIONS[spec.step - 1],
                "spec": spec.label(),
                "ids": list(lot.ids),
                "quantity": lot.quantity,
                "setup_min": minutes,
                "setup_cost_usd": cost,
                "charges": charges,
            }
        )
        previous = spec
    summary = {
        "batch_count": len(rows),
        "changeovers": sum(bool(r["charges"]) for r in rows),
        "operation_changes": sum("operation_reset_min" in r["charges"] for r in rows),
        "setup_min": round(sum(r["setup_min"] for r in rows), 6),
        "setup_cost_usd": round(sum(r["setup_cost_usd"] for r in rows), 6),
    }
    return rows, summary


def _suggestions(products, cfg, baseline):
    """Evaluate one declared alternative at a time. Never edit source data."""
    accepted = []
    targets = {p["target"] for p in products}
    for i, p in enumerate(products):
        if {"target", "neck", "gasket", "body", "lid", "interface"} & set(p.get("locked", [])):
            continue
        choices = set(p.get("alternatives", [])) & (targets - {p["target"]})
        for alt in sorted(choices):
            if not 45 <= alt <= p["diameter"] - 4:
                continue
            candidate = p | {"target": alt, "neck": alt, "gasket": alt}
            scenario = products[:i] + [candidate] + products[i + 1 :]
            _, _, optimized, _ = _schedules(scenario, cfg)
            _, after = _score(optimized, cfg)
            gross = baseline["setup_cost_usd"] - after["setup_cost_usd"]
            extra = cfg["qualification_cost_usd"] + cfg["per_unit_delta_usd"] * p["qty"]
            net = round(gross - extra, 6)
            if net > 0:
                accepted.append(
                    {
                        "id": p["id"],
                        "from_mm": p["target"],
                        "to_mm": alt,
                        "scenario": after,
                        "gross_saving_usd": round(gross, 6),
                        "extra_cost_usd": round(extra, 6),
                        "net_saving_usd": net,
                        "requires_engineering_review": True,
                        "applied": False,
                        "note": "One change only. Rebuild and verify body, neck, seal and lid before approval.",
                    }
                )
    return sorted(accepted, key=lambda x: -x["net_saving_usd"])


def plan(products: list[dict], settings: dict | None = None) -> dict:
    """Plan verified bottles and report three independently auditable scenarios."""
    cfg = _validate(products, {} if settings is None else settings)
    original, batched, optimized, bom = _schedules(products, cfg)
    rows1, s1 = _score(original, cfg)
    rows2, s2 = _score(batched, cfg)
    rows3, s3 = _score(optimized, cfg)
    return {
        "settings": cfg,
        "model": "illustrative_single_line_setup_only",
        "batches": rows3,
        "baseline_batches": {"original": rows1, "batched": rows2},
        "bom": bom,
        "comparison": {"original": s1, "batched": s2, "optimized": s3},
        "suggestions": _suggestions(products, cfg, s3),
    }
