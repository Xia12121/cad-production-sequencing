"""Command line entry point for the manufacturing study."""

import argparse
import sys
from datetime import datetime, timezone
from pathlib import Path

from .deepseek import DeepSeek
from .memory import save


def entry():
    parser = argparse.ArgumentParser(
        prog="agent", description="Water bottle CAD family analysis, refinement and planning"
    )
    sub = parser.add_subparsers(dest="mode", required=True)
    run = sub.add_parser(
        "run", help="Analyze a directory of existing CAD with DeepSeek (or run legacy JSON)"
    )
    run.add_argument("manifest", type=Path, metavar="CAD_DIR_OR_LEGACY_JSON")
    run.add_argument("--facts", type=Path, help="Optional factory facts pinned to input CAD digests")
    run.add_argument(
        "--inspect-only", action="store_true", help="Extract local CAD evidence without an API call"
    )
    run.add_argument("--policy", choices=["deepseek", "rules"], default="deepseek")
    run.add_argument("--model", choices=["deepseek-v4-pro", "deepseek-flash"])
    run.add_argument("--max-rounds", type=int, help="Request limit (directory 32, legacy 12)")
    scan = sub.add_parser("scan", help="Read-only geometry discovery from an anonymous STEP folder")
    scan.add_argument("folder", type=Path)
    refine = sub.add_parser("refine100", help="Repair the controlled STEP fixture and rerun both policies")
    refine.add_argument("--regenerate", action="store_true", help="Recreate the eight test deviations")
    for cmd in (scan, run, refine):
        cmd.add_argument("--out", type=Path, help="Fresh output directory, default runs/<UTC timestamp>")
    args = parser.parse_args()
    out = (args.out or Path("runs") / datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")).resolve()
    if args.mode == "refine100":
        from scripts.refine_100 import experiment

        print(f"Checking all 100 STEP assemblies and rebuilding schedules in {out}", flush=True)
        results = experiment(out, args.regenerate)
        print("Verified body repairs:", results["verified_repairs"])
        for state, plans in results["scenarios"].items():
            row = plans["batched"]
            print(f"{state} (batched): {row['body_setups']} body setups, last order {row['last_complete']}")
        print("Simulation only. Open", out / "index.html")
        return 0
    if args.mode == "scan":
        from .step_scan import scan as scan_folder

        out.mkdir(parents=True)
        print(out, flush=True)
        summary = scan_folder(args.folder, out)
        print({k: summary[k] for k in ("products", "solids", "shapes", "shared_shapes")})
        return 0
    legacy = args.manifest.is_file() and args.manifest.suffix.lower() == ".json"
    if args.max_rounds is None:
        args.max_rounds = 12 if legacy else 32
    if not 1 <= args.max_rounds <= 100:
        parser.error("--max-rounds must be between 1 and 100")
    if args.policy == "rules" and args.model:
        parser.error("--model is only used with DeepSeek")
    if not legacy:
        if args.policy != "deepseek":
            parser.error("No rules fallback for discovery. Use --inspect-only for local observations.")
        if args.inspect_only and args.model:
            parser.error("No model is used in --inspect-only mode")
        from .existing import run_directory

        return run_directory(
            args.manifest,
            out,
            model=args.model,
            budget=args.max_rounds,
            inspect_only=args.inspect_only,
            facts=args.facts,
        )
    if args.facts or args.inspect_only:
        parser.error("--facts and --inspect-only require an existing CAD directory")
    from . import schema
    from .session import Session, run_rules

    products, settings = schema.load(args.manifest)
    llm = DeepSeek(args.model) if args.policy == "deepseek" else None
    out.mkdir(parents=True)
    print(out, flush=True)
    session = Session(args.manifest, products, settings, out)
    meta = {"status": "running", "policy": args.policy, "model": llm.model if llm else None}
    save(out / "status.json", meta)
    try:
        if llm:
            llm.run(session, args.max_rounds)
            meta.update(rounds=llm.calls, usage=llm.usage)
        else:
            run_rules(session)
        from .report import export

        meta.update(
            status=session.stage, designs=len(products), changes=session.changes, reviews=session.reviews
        )
        export(session, meta)
        save(out / "status.json", meta)
        print("Status:", session.stage, "|", out / "report.html")
        return 0 if session.plan else 2
    except Exception as exc:
        save(out / "status.json", meta | {"status": "failed", "error": str(exc)[:500]})
        raise
    finally:
        session.memory.db.close()


if __name__ == "__main__":
    try:
        sys.exit(entry())
    except (OSError, ValueError, RuntimeError) as err:
        print(f"Error: {err}", file=sys.stderr)
        sys.exit(1)
