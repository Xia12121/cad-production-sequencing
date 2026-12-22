"""Conservative cross-order comparisons and advisory planning for existing CAD."""

from collections import defaultdict

from .discovery import UNRESOLVED, ask, keys, short_text
from .memory import encode

PLAN = """Review the discovered families across all orders. F ids are families, G codes are measured
shapes, P ids are individual occurrences. Inspect similar peers for possible local refinement or
standardization. Different geometry is not a fault. Only raise concrete evidence-based checks.
No invented limits or nominal sizes, material, process, costs, demand or approvals. Respect every lock.
Identify potential shared stock or process steps, and propose a feasible high-level sequence that
keeps order-specific operations late if feasible. Do not assume shared stock solely from a similar
function. Each batch is a conditional suggestion and must mention what has to be verified.
Geometry repeats are already computed locally. Do not list them again. Responses are advisory only.
Use this JSON structure, with no extra fields:
{"reviews":[{"part":"P1","peer":"P2","reason":"...","action":"..."}],
"batches":[{"kind":"process","label":"...","members":["F1"],"reason":"..."}],
"sequence":[{"stage":"...","detail":"..."}]}.
Use only actual P ids for reviews. The peer must be from ANOTHER order in the same family,
or null if no suitable comparison. Never assume a reference is an approved design. Give a few
illustrative reviews if supported, not a repetitive list. 'batches' kind may be 'stock' or 'process'.
Select whole F ids OR specific P ids in members. Each batch must span at least two orders.
Do not mix known different materials in a batch. Use empty reviews or batches when unsupported.
Give short, conditional stage instructions even if the only step is to collect missing data.
"""


def amounts(items, qty):
    orders = sorted({p["order"] for p in items})
    return dict(
        parts=[p["id"] for p in items],
        orders=orders,
        order_count=len(orders),
        commonality=len(orders) / len(qty),
        quantity=sum(qty[p["order"]] for p in items),
    )


def inventory(parts, qty):
    groups = defaultdict(list)
    for part in parts:
        if part["family"] != UNRESOLVED:
            groups[part["family"]].append(part)
    families = []
    for i, (name, items) in enumerate(groups.items(), 1):
        bases = list(dict.fromkeys(p["basis"] for p in items))
        families.append(dict(id=f"F{i}", name=name, basis=" ".join(bases[:3]), **amounts(items, qty)))
    return families


def evidence_table(parts, families):
    """A compact global view, retaining every order/part key for planning and review."""
    family_ids = {f["name"]: f["id"] for f in families}
    rows = []
    for p in parts:
        if p["family"] == UNRESOLVED:
            continue
        e = p["evidence"]
        item = [p["id"], p["order"], family_ids[p["family"]], p["shape"]]
        if p["shape"]:
            item.extend(
                [e["envelope_diameter_mm"], e["height_mm"], e["circle_radii_mm"][:8], e["faces"]]
            )
        else:
            item.extend([e.get("module"), str(e.get("arguments", {}))[:120]])
        if p["facts"]:
            item.append({k: v for k, v in p["facts"].items() if k != "approved_spec"})
        rows.append(item)
    return dict(
        families=[{k: f[k] for k in ("id", "name", "order_count", "quantity")} for f in families],
        columns="part, order, family, shape, then STEP envelope diameter, height, first radii, faces OR SCAD module, symbolic arguments. Optional final facts.",
        rows=rows,
    )


def validate_plan(obj, parts, families):
    keys(obj, "reviews batches sequence")
    if any(not isinstance(value, list) for value in obj.values()) or not obj["sequence"]:
        raise ValueError("Use arrays. A nonempty sequence is required.")
    lookup = {p["id"]: p for p in parts if p["family"] != UNRESOLVED}
    by_family = {f["id"]: f["parts"] for f in families}
    reviews, batches, sequence = [], [], []
    for review in obj["reviews"]:
        keys(review, "part peer reason action")
        pid, peer = review["part"], review["peer"]
        if pid not in lookup or (
            peer is not None
            and (
                peer not in lookup
                or lookup[pid]["family"] != lookup[peer]["family"]
                or lookup[pid]["order"] == lookup[peer]["order"]
            )
        ):
            raise ValueError(
                f"Invalid review {pid}/{peer}. Use another order in the same family or null."
            )
        reviews.append(
            dict(
                part=pid,
                peer=peer,
                reason=short_text(review["reason"]),
                action=short_text(review["action"]),
                origin="deepseek",
            )
        )
    for batch in obj["batches"]:
        keys(batch, "kind label members reason")
        members = batch["members"]
        if batch["kind"] not in ("stock", "process") or not isinstance(members, list) or not members:
            raise ValueError("Only stock or process suggestions with nonempty members")
        if all(key in by_family for key in members):
            ids = [pid for key in members for pid in by_family[key]]
        elif all(key in lookup for key in members):
            ids = members
        else:
            raise ValueError("Choose only valid F ids or only valid P ids per batch")
        if len(ids) != len(set(ids)) or len({lookup[pid]["order"] for pid in ids}) < 2:
            raise ValueError("Batch must use distinct parts from multiple orders")
        materials = {lookup[pid]["facts"].get("material") for pid in ids} - {None}
        if len(materials) > 1:
            raise ValueError("Different known materials. Split or omit this suggestion.")
        batches.append(
            dict(
                kind=batch["kind"],
                label=short_text(batch["label"]),
                parts=ids,
                reason=short_text(batch["reason"]),
            )
        )
    for stage in obj["sequence"]:
        keys(stage, "stage detail")
        sequence.append({k: short_text(v) for k, v in stage.items()})
    return reviews, batches, sequence


def proposals(parts, families, client, record, budget):
    table = evidence_table(parts, families)
    if len(encode(table)) > 100000:
        # Preserve every family and traceability in the result. Limit model choices to visible rows.
        table["rows"] = []
        table["summary_only"] = (
            "Family counts only. Do not select any P or F ids. No reviews or batches."
        )
        return ask(
            client,
            record,
            "planning-summary",
            PLAN,
            table,
            lambda obj: validate_plan(obj, [], []),
            budget,
        )
    return ask(
        client, record, "planning", PLAN, table, lambda obj: validate_plan(obj, parts, families), budget
    )


def assemble(data, client, record, budget):
    parts, orders = data["parts"], data["orders"]
    qty = {o["id"]: o["qty"] for o in orders}
    lookup = {p["id"]: p for p in parts}
    families = inventory(parts, qty)
    reviews, suggested, sequence = proposals(parts, families, client, record, budget)
    batches, groups, specs, envelopes = [], defaultdict(list), defaultdict(list), defaultdict(list)

    def add(kind, label, items, reason):
        summary = amounts(items, qty)
        if summary["order_count"] > 1:
            batches.append(
                dict(id=f"B{len(batches) + 1:03d}", kind=kind, label=label, reason=reason, **summary)
            )

    def hold(p, reason, peer=None):
        reviews.append(
            dict(
                part=p["id"],
                peer=peer,
                reason=reason,
                action="保留原始 CAD，核实后再决定。",
                origin="local_check",
            )
        )

    for p in parts:
        if p["family"] == UNRESOLVED:
            hold(p, "无法可靠识别功能或拆分零件。")
            continue
        facts = p["facts"]
        if p["shape"]:
            groups[(p["family"], p["shape"], encode(sorted(facts.items())))].append(p)
            e = p["evidence"]
            envelopes[(p["family"], e["height_mm"], e["envelope_diameter_mm"])].append(p)
        if facts.get("approved_spec"):
            specs[facts["approved_spec"]].append(p)

    for (family, shape, _), items in groups.items():
        add(
            "geometry",
            f"{family} · {shape}",
            items,
            "同族且与同一几何参考件重合。材料、公差、接口和定制要求须另核实。",
        )
    for items in envelopes.values():
        if len({p["shape"] for p in items}) > 1:
            # One counterexample per envelope is enough to prevent dimension-only conclusions.
            first = items[0]
            peer = next(
                (p for p in items if p["order"] != first["order"] and p["shape"] != first["shape"]), None
            )
            if peer:
                hold(first, "外包直径与高度相同，实体重合未得到确认。请检查截面和内部细节。", peer["id"])
    for spec, items in specs.items():
        signatures = {(p["family"], p["shape"], encode(sorted(p["facts"].items()))) for p in items}
        required = {"material", "interface", "tolerance"}
        if (
            len(signatures) != 1
            or not items[0]["shape"]
            or not required <= items[0]["facts"].keys()
            or any(
                p["warnings"] or p["facts"].get("locked") or p["facts"].get("customization")
                for p in items
            )
        ):
            for p in items:
                hold(p, "同一工厂料号存在证据缺失、几何或属性冲突、锁定或定制限制。")
        else:
            add("approved_spec", spec, items, "工厂提供同一认可料号，几何、材料、接口与公差信息一致。")
    for s in suggested:
        add(s["kind"], s["label"], [lookup[pid] for pid in s["parts"]], s["reason"])
    membership = defaultdict(list)
    for b in batches:
        for pid in b["parts"]:
            membership[pid].append(b["id"])
    bom = [
        dict(
            order=p["order"],
            part=p["id"],
            occurrence=p["occurrence"],
            family=p["family"],
            shape=p["shape"],
            quantity=qty[p["order"]],
            batches=membership[p["id"]],
        )
        for p in parts
    ]
    return dict(
        **data,
        model=client.model,
        mode="advisory",
        families=families,
        batches=batches,
        reviews=reviews,
        sequence=sequence,
        bom=bom,
    )
