"""Separate family membership, compatibility and permission to edit."""

from collections import defaultdict

from .schema import EDITABLE

EPS = 1e-5


def platform(p):
    return (p["material"], p["diameter"], p["height"], p["target"])


def check_source(p, m):
    """Require a matching recipe before any automated editing of an existing STEP."""
    if not m["valid"] or m["solid_count"] <= 0:
        raise ValueError(f"{p['id']}: invalid STEP readback")
    names = {
        "neck_mm": "neck",
        "gasket_mm": "gasket",
        "lid_mm": "target",
        "body_port_mm": "target",
        "body_diameter_mm": "diameter",
        "body_height_mm": "height",
    }
    for key, param in names.items():
        if not abs(m[key] - p[param]) <= EPS:
            raise ValueError(f"{p['id']}: {key} conflicts with input recipe")


def deviations(p, m, tol):
    return [
        k
        for k in sorted(EDITABLE)
        if abs(m[k + "_mm"] - p["target"]) > tol + 1e-8 or m[k + "_to_lid_radial_gap_mm"] < 0
    ]


def groups(products, measurements, tol):
    entries = defaultdict(list)
    for p in products:
        pid = p["id"]
        m = measurements[pid]

        def add(level, role, *spec, pid=pid):
            entries[level, role, spec].append(pid)

        add("platform", "body", *platform(p))
        for role in ("body", "neck", "gasket", "lid"):
            add("function", role)
        add("family", "body", p["material"])
        add("family", "neck", p["target"])
        add("family", "lid", p["lid"])
        add(
            "spec",
            "neck",
            p["material"],
            p["diameter"],
            p["height"],
            p["target"],
            round(m["neck_mm"], 5),
        )
        add("spec", "gasket", round(m["gasket_mm"], 5))
        add("spec", "lid", p["lid"], round(m["lid_mm"], 5))
        if p["finish"] != "none":
            add("family", "finish", "print" if p["finish"] in {"graphic", "logo"} else p["finish"])
        if p["accessory"] != "none":
            add("family", "accessory", p["accessory"])
    by_id = {p["id"]: p for p in products}
    hold = {i for i, p in by_id.items() if deviations(p, measurements[i], tol)}
    return [
        dict(
            level=k[0],
            role=k[1],
            spec=list(k[2]),
            ids=ids,
            count=len(ids),
            commonality=len(ids) / len(products),
            qty=sum(by_id[i]["qty"] for i in ids),
            pending=[i for i in ids if i in hold],
        )
        for k, ids in entries.items()
    ]


def evidence(pid, baseline, readbacks, tol):
    """Do not bootstrap a repair from earlier, machine-corrected orders."""
    p, m = baseline[pid], readbacks[pid]
    issues = deviations(p, m, tol)
    peers = [
        other
        for other, q in baseline.items()
        if other != pid and platform(q) == platform(p) and not deviations(q, readbacks[other], tol)
    ]
    blocks = []
    if not peers:
        blocks.append("no_verified_platform_peer")
    if len(issues) != 1:
        blocks.append("require_one_isolated_fault")
    if set(issues) - set(p["auto_repair"]):
        blocks.append("missing_edit_permission")
    if (set(issues) | {"interface"}) & set(p["locked"]):
        blocks.append("customer_lock")
    if not p["prompt"].strip():
        blocks.append("missing_customer_brief")
    return dict(
        id=pid,
        issues=issues,
        declared_target_mm=p["target"],
        tolerance_mm=tol,
        measurement={k: m[k] for k in ("neck_mm", "gasket_mm", "lid_mm", "body_port_mm")},
        platform=list(platform(p)),
        prompt=p["prompt"],
        locked=p["locked"],
        peers=[
            dict(
                id=i,
                neck_mm=readbacks[i]["neck_mm"],
                gasket_mm=readbacks[i]["gasket_mm"],
                lid_mm=readbacks[i]["lid_mm"],
            )
            for i in peers
        ],
        authorized_fields=p["auto_repair"],
        blocked_by=blocks,
    )
