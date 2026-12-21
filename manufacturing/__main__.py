"""Command line entry point for the manufacturing study."""

import argparse
import sys
from datetime import datetime, timezone
from pathlib import Path

from . import schema
from .deepseek import DeepSeek
from .memory import save
from .session import Session, run_rules


def entry():
    parser = argparse.ArgumentParser(
        prog="agent", description="Water bottle CAD family analysis, refinement and planning"
    )
    sub = parser.add_subparsers(dest="mode", required=True)
    run = sub.add_parser("run", help="Inspect and plan editable bottles")
    run.add_argument("manifest", type=Path)
    run.add_argument("--policy", choices=["deepseek", "rules"], default="deepseek")
    run.add_argument("--model", choices=["deepseek-v4-pro", "deepseek-flash"])
    run.add_argument("--max-rounds", type=int, default=12)
    scan = sub.add_parser("scan", help="Read-only geometry discovery from an anonymous STEP folder")
    scan.add_argument("folder", type=Path)
    for cmd in (scan, run):
        cmd.add_argument("--out", type=Path, help="Fresh output directory, default runs/<UTC timestamp>")
    args = parser.parse_args()
    out = (args.out or Path("runs") / datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")).resolve()
    if args.mode == "scan":
        from .step_scan import scan as scan_folder

        out.mkdir(parents=True)
        print(out, flush=True)
        summary = scan_folder(args.folder, out)
        print({k: summary[k] for k in ("products", "solids", "shapes", "shared_shapes")})
        return 0
    if not 1 <= args.max_rounds <= 100:
        parser.error("--max-rounds must be between 1 and 100")
    if args.policy == "rules" and args.model:
        parser.error("--model is only used with DeepSeek")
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
