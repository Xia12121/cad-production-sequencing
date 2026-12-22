"""New default workflow for an existing CAD directory. Original files remain read-only."""

from .deepseek import DeepSeek
from .discovery import classify, evidence_units
from .discovery_plan import assemble
from .discovery_report import export_report
from .intake import collect
from .memory import Memory, save
from .step_scan import _csv


def run_directory(folder, out, *, model=None, budget=32, inspect_only=False, facts=None):
    if not folder.is_dir() or folder.is_symlink():
        raise ValueError("Expected an existing directory of STEP or OpenSCAD designs")
    if out.resolve().is_relative_to(folder.resolve()):
        raise ValueError("Choose an output directory outside the CAD source tree")
    client = None if inspect_only else DeepSeek(model, discovery=True)
    out.mkdir(parents=True)
    print(out, flush=True)
    meta = dict(
        mode="existing_cad",
        status="running",
        model=client.model if client else None,
        source_changes=0,
        production_release=False,
    )
    save(out / "status.json", meta)
    memory = Memory(out)
    try:
        data = collect(folder, facts)
        save(out / "evidence.json", data)
        units = evidence_units(data["parts"])
        save(
            out / "observations.json",
            {
                k: dict(observation=obs, parts=[p["id"] for p in items])
                for k, (obs, items) in units.items()
            },
        )
        meta.update(orders=len(data["orders"]), parts=len(data["parts"]), observations=len(units))
        memory.record("evidence", meta)
        if inspect_only:
            meta.update(status="inspected")
        else:
            classify(data["parts"], client, memory.record, budget)
            save(out / "assignments.json", data["parts"])
            result = assemble(data, client, memory.record, budget)
            save(out / "plan.json", result)
            for section in ("families", "batches", "reviews", "sequence"):
                save(out / (section + ".json"), result[section])
            _csv(
                out / "bom.csv",
                ("order", "part", "occurrence", "family", "shape", "quantity", "batches"),
                result["bom"],
            )
            _csv(
                out / "batches.csv",
                ("id", "kind", "label", "orders", "parts", "quantity", "commonality", "reason"),
                result["batches"],
            )
            export_report(out, result)
            meta.update(
                status="advisory",
                families=len(result["families"]),
                reviews=len(result["reviews"]),
                batches=len(result["batches"]),
            )
        print("Status:", meta["status"], "|", out / ("evidence.json" if inspect_only else "report.html"))
        return 0
    except Exception as exc:
        meta.update(status="failed", error=str(exc)[:500])
        raise
    finally:
        if client:
            meta.update(rounds=client.calls, usage=client.usage)
        save(out / "status.json", meta)
        memory.db.close()
