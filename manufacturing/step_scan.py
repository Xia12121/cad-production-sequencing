"""Read-only STEP family discovery, independent of product metadata and CAD code."""

import csv
import json
import os
import re
import subprocess
import sys
import tempfile
from collections import defaultdict
from pathlib import Path
from unicodedata import normalize

MAX_FILES = 100
MAX_BYTES = 32 * 1024**2
MAX_TOTAL = 256 * 1024**2
TIMEOUT = 600
WORKER = Path(__file__).resolve().with_name("step_geometry.py")
# Standalone Part 21 exchange files only. Reject common external-document links.
EXTERNAL = re.compile(
    rb"\b(?:REFERENCE\s*;|(?:DOCUMENT_FILE|EXTERNAL_SOURCE|"
    rb"EXTERNALLY_DEFINED_ITEM|APPLIED_EXTERNAL_IDENTIFICATION_ASSIGNMENT)\s*\()",
    re.I,
)
COMPONENT_CSV = (
    "file",
    "id",
    "source_reference",
    "role",
    "reason",
    "group",
    "representative",
    "residual",
    "height_mm",
    "envelope_diameter_mm",
    "volume_mm3",
    "area_mm2",
    "faces",
)
FAMILY_CSV = ("group", "level", "role", "count", "products", "commonality", "ids", "member_ids")


def _inputs(source: Path) -> list[Path]:
    if source.is_symlink() or not source.is_dir():
        raise ValueError("Expected an existing, non-symlink directory of STEP files")
    by_name = {}
    size = 0
    for file in source.iterdir():
        if file.suffix.casefold() not in {".step", ".stp"}:
            continue
        if file.is_symlink() or not file.is_file() or not file.name.isprintable() or "\\" in file.name:
            raise ValueError("Use regular, non-symlink STEP files with printable filenames")
        key = normalize("NFC", file.name).casefold()
        if key in by_name:
            raise ValueError("STEP filenames must be unique ignoring case and Unicode normalization")
        by_name[key] = file
        n = file.stat().st_size
        size += n
        if not 0 < n <= MAX_BYTES or size > MAX_TOTAL or len(by_name) > MAX_FILES:
            raise ValueError("Expected 1–100 nonempty STEP files, up to 32 MiB each, 256 MiB total")
    if not by_name:
        raise ValueError("No .step or .stp files in the selected directory")
    return [by_name[name] for name in sorted(by_name)]


def _measure(files: list[Path], *, evidence_only=False) -> dict:
    # Opaque names keep product labels out of the geometry algorithm. An isolated
    # process contains native parser crashes, but is not a sandbox for hostile CAD.
    with tempfile.TemporaryDirectory(prefix="step-analysis-") as tmp:
        root = Path(tmp)
        folder = root / "inputs"
        folder.mkdir()
        total = 0
        for i, path in enumerate(files):
            fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
            with os.fdopen(fd, "rb") as stream:
                data = stream.read(MAX_BYTES + 1)
            total += len(data)
            if (
                len(data) > MAX_BYTES
                or total > MAX_TOTAL
                or not data.lstrip().startswith(b"ISO-10303-21;")
                or not data.rstrip().endswith(b"END-ISO-10303-21;")
                or b"\x00" in data
                or EXTERNAL.search(data)
            ):
                raise ValueError(f"Expected a standalone, complete STEP Part 21 file: {path.name}")
            (folder / f"{i:03d}.step").write_bytes(data)
        try:
            result = subprocess.run(
                [sys.executable, "-I", str(WORKER)] + (["--evidence-only"] if evidence_only else []),
                cwd=root,
                timeout=TIMEOUT,
                check=False,
                env={
                    "PATH": os.defpath,
                    "HOME": tmp,
                    "OPENBLAS_NUM_THREADS": "1",
                    "OMP_NUM_THREADS": "1",
                    "LANG": "C.UTF-8",
                },
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        except subprocess.TimeoutExpired as exc:
            raise ValueError("STEP analysis timed out after 10 minutes") from exc
        if result.returncode:
            error = root / "error.txt"
            reason = (
                error.read_text() if error.is_file() else "Check CAD dependencies and solid geometry"
            )
            reason = "".join(ch for ch in reason if ch.isprintable())
            raise ValueError(f"STEP analysis failed ({result.returncode}): {reason}")
        report = json.loads((root / "measurement.json").read_text())
        for part in report["components"]:
            part["file"] = files[part.pop("index")].name
            for old, new in (
                ("diameter", "envelope_diameter_mm"),
                ("height", "height_mm"),
                ("volume", "volume_mm3"),
                ("area", "area_mm2"),
                ("radii", "circle_radii_mm"),
                ("inertia", "principal_moments_mm2"),
            ):
                part[new] = part.pop(old)
        return report


def _families(parts: list[dict], total: int) -> list[dict]:
    rows = []
    for level, key in [("role", "role"), ("shape", "group")]:
        groups = defaultdict(list)
        for part in parts:
            groups[part[key]].append(part)
        for name, members in sorted(groups.items()):
            ids = sorted({p["file"] for p in members})
            roles = {p["role"] for p in members}
            row = dict(
                group=name,
                level=level,
                ids=ids,
                products=len(ids),
                count=len(members),
                role=next(iter(roles)) if len(roles) == 1 else "mixed",
                commonality=len(ids) / total,
                member_ids=[p["id"] for p in members],
                interchangeability="unverified",
            )
            if level == "shape":
                row["max_residual"] = max(p["residual"] for p in members)
                row["representative"] = members[0]["representative"]
            else:
                row["shapes"] = sorted({p["group"] for p in members})
            rows.append(row)
    return rows


def _cell(value):
    if isinstance(value, list):
        return json.dumps(value, ensure_ascii=False)
    if isinstance(value, str) and value.lstrip().startswith(
        ("=", "+", "-", "@", "＝", "＋", "－", "＠")
    ):
        return "'" + value
    return value


def _csv(path, columns, rows):
    with path.open("x", encoding="utf-8-sig", newline="") as out:
        writer = csv.writer(out)
        writer.writerow(columns)
        writer.writerows([_cell(row[k]) for k in columns] for row in rows)


def scan(source: Path, output: Path) -> dict:
    """Find potential shared shapes. A product is one complete STEP file."""
    source, output = Path(source), Path(output)
    files = _inputs(source)
    if output.is_symlink() or source.resolve() == output.resolve():
        raise ValueError("Choose a separate, non-symlink output directory")
    library, components, families = (
        output / name for name in ("step_library.json", "step_components.csv", "step_families.csv")
    )
    if any(path.exists() or path.is_symlink() for path in (library, components, families)):
        raise FileExistsError(f"STEP reports already exist in {output}. Choose a new destination.")

    report = _measure(files)
    parts = report["components"]
    rows = _families(parts, len(files))
    shapes = [row for row in rows if row["level"] == "shape"]
    warnings = [
        "Functional roles are hypotheses for upright +Z bottles only.",
        "Matching shape does not verify material, tolerances, nominal interface or interchangeability.",
        "This geometry-only report never authorizes repairs or production.",
    ]
    if report["stats"]["boolean_errors"]:
        warnings.append("Some solid intersections failed. Unconfirmed matches remain separate.")
    if any(p["role"] == "unknown" for p in parts):
        warnings.append("Some parts have no reliable bottle role. Unknown is an inventory bucket only.")
    summary = dict(
        mode="read_only",
        products=len(files),
        solids=len(parts),
        shapes=len(shapes),
        shared_shapes=sum(row["products"] > 1 for row in shapes),
        families=rows,
        warnings=warnings,
    )
    output.mkdir(parents=True, exist_ok=True)
    _csv(components, COMPONENT_CSV, parts)
    _csv(families, FAMILY_CSV, rows)
    with library.open("x", encoding="utf-8") as stream:
        json.dump({**summary, **report}, stream, ensure_ascii=False, allow_nan=False, indent=2)
        stream.write("\n")
    return summary
