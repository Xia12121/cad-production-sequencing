"""Snapshot existing CAD, keep personal identifiers local, expose only measured evidence."""

import hashlib
import json
import os
import tempfile
from collections import defaultdict
from pathlib import Path
from unicodedata import normalize

from .step_scan import MAX_BYTES, MAX_FILES, MAX_TOTAL, _measure

FORMATS = {".step", ".stp", ".scad"}
ATTRIBUTES = {"material", "interface", "tolerance", "approved_spec", "customization", "locked"}


def sources(root):
    if root.is_symlink() or not root.is_dir():
        raise ValueError("Expected a non-symlink directory of existing CAD files")
    found = {}
    size = 0
    for path in root.rglob("*"):
        if path.is_symlink():
            raise ValueError("CAD directories must be self-contained without symlinks")
        if path.suffix.lower() not in FORMATS:
            continue
        name = path.relative_to(root).as_posix()
        key = normalize("NFC", name).casefold()
        if not path.is_file() or not name.isprintable() or key in found:
            raise ValueError("Use printable, unique relative paths to regular CAD files")
        n = path.stat().st_size
        size += n
        found[key] = path
        if len(found) > MAX_FILES or not 0 < n <= MAX_BYTES or size > MAX_TOTAL:
            raise ValueError("Expected 1–100 nonempty CAD files, up to 32 MiB each and 256 MiB total")
    if not found:
        raise ValueError("No .step, .stp or .scad files found")
    return [found[key] for key in sorted(found)]


def check_facts(entry, digest, size):
    """Optional engineering facts are pinned to the exact bytes and local occurrence number."""
    if not isinstance(entry, dict) or entry.keys() - {"sha256", "qty", "parts"}:
        raise ValueError("Order facts accept only sha256, qty and parts")
    qty = entry.get("qty", 1)
    if type(qty) is not int or qty < 1:
        raise ValueError("Quantity must be a positive integer")
    facts = entry.get("parts", {})
    if not isinstance(facts, dict) or facts.keys() - {str(i + 1) for i in range(size)}:
        raise ValueError("Invalid occurrence index in facts")
    if (facts or "sha256" in entry) and entry.get("sha256") != digest:
        raise ValueError("Part facts require the matching sha256 from evidence.json")
    for row in facts.values():
        if not isinstance(row, dict) or row.keys() - ATTRIBUTES:
            raise ValueError("Invalid part attributes, allowed: " + ", ".join(sorted(ATTRIBUTES)))
        for value in row.values():
            if (
                not isinstance(value, str)
                or not value.strip()
                or not value.isprintable()
                or len(value) > 128
            ):
                raise ValueError("Use concise, printable facts (1–128 characters)")
    return qty, facts


def collect(root: Path, facts_file=None):
    files = sources(root)
    metadata = json.loads(facts_file.read_text(encoding="utf-8")) if facts_file else {}
    keys = [f.relative_to(root).as_posix() for f in files]
    if not isinstance(metadata, dict) or metadata.keys() - set(keys):
        raise ValueError("Facts keys must be exact relative CAD paths")
    orders, parts, steps = [], [], []
    occurrences = defaultdict(list)
    measurements = {}
    with tempfile.TemporaryDirectory(prefix="existing-cad-") as tmp:
        for index, (path, key) in enumerate(zip(files, keys, strict=True), 1):
            oid = f"O{index:03d}"
            with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), "rb") as src:
                data = src.read(MAX_BYTES + 1)
            if not 0 < len(data) <= MAX_BYTES:
                raise ValueError(f"Invalid size: {key}")
            digest = hashlib.sha256(data).hexdigest()
            orders.append(dict(id=oid, source=key, sha256=digest))
            if path.suffix.lower() == ".scad":
                from .scad_evidence import extract_scad

                occurrences[oid] = extract_scad(data.decode("utf-8-sig"))
            else:
                copy = Path(tmp) / (oid + ".step")
                copy.write_bytes(data)
                steps.append(copy)
        if steps:
            report = _measure(steps, evidence_only=True)
            measurements = {k: v for k, v in report.items() if k != "components"}
            for record in report["components"]:
                oid = Path(record.pop("file")).stem
                ref, group = record.pop("source_reference"), record.pop("group")
                record.pop("id")
                record.pop("representative")
                occurrences[oid].append(
                    dict(
                        reference=ref,
                        shape=group,
                        evidence={"kind": "step_solid", **record},
                        warnings=[],
                    )
                )
    for order in orders:
        items = occurrences[order["id"]]
        if not items or len(parts) + len(items) > 2500:
            raise ValueError("Expected at least one occurrence per design, maximum 2500 per run")
        qty, facts = check_facts(metadata.get(order["source"], {}), order["sha256"], len(items))
        order["qty"] = qty
        for index, item in enumerate(items, 1):
            item.setdefault("shape", None)
            if len(items) == 1 and item["shape"]:
                item["warnings"].append(
                    "Single solid. No decomposition into internal parts is verified."
                )
            parts.append(
                dict(
                    id=f"P{len(parts) + 1}",
                    order=order["id"],
                    occurrence=index,
                    facts=facts.get(str(index), {}),
                    **item,
                )
            )
    return dict(orders=orders, parts=parts, measurements=measurements)
