"""Input contract for the fixed, editable bottle template. Units are mm."""

import json
import math
import re
from pathlib import Path

from .planning import DEFAULTS

CHOICES = {
    "material": ("steel", "plastic"),
    "lid": ("straw", "screw", "flip"),
    "finish": ("none", "matte", "powder", "graphic", "logo"),
    "accessory": ("none", "sleeve"),
}
DIMS = {"diameter", "height", "neck", "gasket", "target"}
PARAMETERS = set(CHOICES) | DIMS
REQUIRED = {"id"} | PARAMETERS
EXTRA = {"qty", "prompt", "locked", "auto_repair", "alternatives", "custom_id", "source_step"}
EDITABLE = {"neck", "gasket"}
SAFE_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,47}")


def number(x, low, high):
    return type(x) in (int, float) and low <= x <= high and math.isfinite(x)


def no_duplicate_keys(pairs):
    obj = {}
    for k, v in pairs:
        if k in obj:
            raise ValueError(f"Duplicate JSON key: {k}")
        obj[k] = v
    return obj


def load(path: Path):
    if path.stat().st_size > 4_000_000:
        raise ValueError("Manifest exceeds 4 MB")
    data = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=no_duplicate_keys)
    if isinstance(data, list):
        data = {"products": data}
    if not isinstance(data, dict) or set(data) - {"products", "settings"}:
        raise ValueError("Expected products and optional settings")
    settings = data.get("settings", {})
    if not isinstance(settings, dict) or set(settings) - DEFAULTS.keys():
        raise ValueError("Unknown setting, see docs/planning.md")
    if not all(number(v, 0, 1e6) for v in settings.values()):
        raise ValueError("Settings must be finite nonnegative numbers")
    cfg = DEFAULTS | settings
    if cfg["tolerance_mm"] > 1:
        raise ValueError("Template tolerance must be 0 to 1 mm")
    products = data.get("products")
    if not isinstance(products, list) or not 1 <= len(products) <= 100:
        raise ValueError("Expected 1–100 products")
    seen = set()
    for i, row in enumerate(products, 1):
        if not isinstance(row, dict) or not REQUIRED <= row.keys() or set(row) - REQUIRED - EXTRA:
            raise ValueError(f"Invalid product fields in row {i}. Required: {sorted(REQUIRED)}")
        pid = row["id"]
        if not isinstance(pid, str) or not SAFE_ID.fullmatch(pid) or pid.casefold() in seen:
            raise ValueError(f"Unsafe or duplicate id in row {i}")
        seen.add(pid.casefold())
        defaults = dict(qty=1, prompt="", locked=[], auto_repair=[], alternatives=[], custom_id=pid)
        p = products[i - 1] = defaults | row
        for k, choices in CHOICES.items():
            if p[k] not in choices:
                raise ValueError(f"{pid}: {k} should be one of {choices}")
        if not all(number(p[k], 1, 500) for k in DIMS):
            raise ValueError(f"{pid}: Invalid dimensions")
        if not (
            55 <= p["diameter"] <= 110
            and 120 <= p["height"] <= 300
            and all(45 <= p[k] <= p["diameter"] - 4 for k in EDITABLE | {"target"})
        ):
            raise ValueError(f"{pid}: Dimensions outside the bottle template range")
        if type(p["qty"]) is not int or not 1 <= p["qty"] <= 10**7:
            raise ValueError(f"{pid}: Invalid order quantity")
        if not isinstance(p["custom_id"], str) or not SAFE_ID.fullmatch(p["custom_id"]):
            raise ValueError(f"{pid}: Invalid custom_id")
        if not isinstance(p["prompt"], str) or len(p["prompt"]) > 1000:
            raise ValueError(f"{pid}: Prompt must be a string up to 1000 characters")
        for k, names in (("locked", PARAMETERS | {"interface", "body"}), ("auto_repair", EDITABLE)):
            if not isinstance(p[k], list) or any(type(x) is not str or x not in names for x in p[k]):
                raise ValueError(f"{pid}: Invalid {k}")
        alts = p["alternatives"]
        if (
            not isinstance(alts, list)
            or len(alts) > 8
            or not all(number(a, 45, p["diameter"] - 4) for a in alts)
        ):
            raise ValueError(f"{pid}: Invalid alternatives")
        if "source_step" in p:
            if not isinstance(p["source_step"], str):
                raise ValueError(f"{pid}: source_step should be a relative path")
            source = Path(p["source_step"])
            location = (path.parent / source).resolve()
            if (
                source.is_absolute()
                or not location.is_relative_to(path.parent.resolve())
                or location.suffix.lower() not in {".stp", ".step"}
                or not location.is_file()
                or not 0 < location.stat().st_size <= 32 * 1024**2
            ):
                raise ValueError(f"{pid}: Invalid STEP path or size")
    return products, cfg
