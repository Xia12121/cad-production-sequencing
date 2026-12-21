"""Stateful manufacturing tools. No strategy, including the LLM, may skip checks."""

import shutil
from pathlib import Path
from tempfile import TemporaryDirectory

from . import families, planning
from .memory import Memory, save
from .schema import number


class Refused(ValueError):
    """A recoverable action rejection that can be shown to the agent."""


class Session:
    def __init__(self, manifest: Path, products, settings, out: Path, backend=None):
        if backend is None:
            from . import cad as backend
        self.cad = backend
        self.root = manifest.parent
        self.out = out
        self.memory = Memory(out)
        self.record = self.memory.record
        self.base = {p["id"]: p for p in products}
        self.current = self.base.copy()
        self.settings = settings
        self.tol = settings["tolerance_mm"]
        self.initial = {}
        self.actual = {}
        self.evidence = {}
        self.reviews = []
        self.changes = []
        self.plan = None
        self.groups = []
        self.stage = "new"
        self.failed = set()
        self.pending = []
        self.original = out / "original"
        self.final = out / "verified"
        self.original.mkdir()
        self.final.mkdir()
        save(
            out / "input.json",
            dict(products=[self.recipe(p, "original") for p in products], settings=settings),
        )

    @staticmethod
    def recipe(p, folder):
        return p | {"source_step": folder + "/" + p["id"] + ".step"}

    @property
    def done(self):
        return self.stage in {"planned", "review"}

    def available(self):
        if self.stage == "new":
            return ["inspect_orders"]
        if self.stage == "inspected":
            return ["discover_families"]
        if self.done:
            return []
        if not self.pending:
            return ["plan_production"]
        tools = ["lookup_evidence"]
        if any(i in self.evidence for i in self.pending):
            tools.append("request_review")
        if any(i in self.evidence and not self.blocks(i) for i in self.pending):
            tools.append("repair_interface")
        return tools

    def blocks(self, pid):
        return self.evidence[pid]["blocked_by"] + (["verification_failed"] if pid in self.failed else [])

    def invoke(self, name, args):
        """Explicit allowlist, no eval, subprocess, file paths or Python from the model."""
        handlers = {
            "inspect_orders": (self.inspect, set()),
            "discover_families": (self.discover, set()),
            "lookup_evidence": (self.lookup, {"id"}),
            "request_review": (self.review, {"id", "reason"}),
            "repair_interface": (self.repair, {"id", "field", "value_mm", "reference_id"}),
            "plan_production": (self.produce, set()),
        }
        try:
            if not isinstance(name, str) or name not in self.available():
                raise Refused("Action unavailable. Check pending orders, required evidence and locks.")
            handler, keys = handlers[name]
            if not isinstance(args, dict) or set(args) != keys:
                raise Refused("Invalid argument keys")
            if "id" in keys:
                if args["id"] not in self.pending:
                    raise Refused("Select an unresolved id")
                if name != "lookup_evidence" and args["id"] not in self.evidence:
                    raise Refused("First lookup_evidence for this id")
            self.record("call." + name, {"id": args.get("id", "")})
            result = handler(**args)
            return {
                "ok": True,
                "result": result,
                "pending": self.pending.copy(),
                "next": self.available(),
            }
        except Refused as exc:
            self.record("refused", {"tool": str(name)[:60], "issue": str(exc)})
            return {
                "ok": False,
                "issue": str(exc),
                "pending": self.pending.copy(),
                "next": self.available(),
            }

    def inspect(self):
        for pid, p in self.base.items():
            dest = self.original / (pid + ".step")
            if "source_step" in p:
                from .step_scan import EXTERNAL

                data = (self.root / p["source_step"]).read_bytes()
                if not data.lstrip().startswith(b"ISO-10303-21;") or EXTERNAL.search(data):
                    raise ValueError(f"{pid}: Expected a standalone STEP file")
                dest.write_bytes(data)
                m = self.cad.measure(p, dest)
                # Every declared shared spec assumes this exact part template.
                # Reject unrelated geometry even if the key dimensions match.
                families.check_source(p, m)
                with TemporaryDirectory(dir=self.out) as tmp:
                    standard = self.cad.build_and_measure(p, Path(tmp) / "template.step")
                    self.cad.verify_change(m, standard, set())
                self.record("template_verified", {"id": pid})
            else:
                m = self.cad.build_and_measure(p, dest)
            families.check_source(p, m)
            self.initial[pid] = m
            self.actual[pid] = m
            self.memory.model("before", p, m)
            self.record(
                "read_step",
                {
                    "id": pid,
                    "solids": m["solid_count"],
                    "neck_mm": m["neck_mm"],
                    "gasket_mm": m["gasket_mm"],
                    "lid_mm": m["lid_mm"],
                },
            )
        self.stage = "inspected"
        return {
            "designs": len(self.base),
            "solids": sum(m["solid_count"] for m in self.initial.values()),
        }

    def discover(self):
        self.groups = families.groups(list(self.base.values()), self.initial, self.tol)
        self.memory.library("before", self.groups)
        self.pending = [
            i for i, p in self.base.items() if families.deviations(p, self.initial[i], self.tol)
        ]
        self.stage = "diagnosed"
        self.record("family_check", {"pending": self.pending, "groups": len(self.groups)})
        return {
            "platforms": [g["ids"] for g in self.groups if g["level"] == "platform"],
            "family_groups": len(self.groups),
            "next_action": "lookup_evidence per pending id, otherwise plan_production",
        }

    def lookup(self, id):
        e = families.evidence(id, self.base, self.initial, self.tol)
        self.evidence[id] = e
        self.record(
            "evidence",
            {
                "id": id,
                "peers": [p["id"] for p in e["peers"]],
                "issues": e["issues"],
                "blocked_by": self.blocks(id),
            },
        )
        return e | {"blocked_by": self.blocks(id)}

    def review(self, id, reason):
        if not isinstance(reason, str) or not 1 <= len(reason.strip()) <= 500:
            raise Refused("Provide a short review reason")
        row = dict(id=id, reason=reason, blocked_by=self.blocks(id), issues=self.evidence[id]["issues"])
        self.reviews.append(row)
        self.memory.decide(id, "review", row)
        self.record("on_hold", row)
        self.pending.remove(id)
        self.refresh()
        return row

    def repair(self, id, field, value_mm, reference_id):
        e = self.evidence[id]
        if self.blocks(id) or field not in e["issues"]:
            raise Refused("Not authorized for this edit. Escalate for review.")
        if not number(value_mm, 1, 500) or value_mm != e["declared_target_mm"]:
            raise Refused("Only the declared nominal interface is permitted")
        if reference_id not in [p["id"] for p in e["peers"]]:
            raise Refused("Select a conforming peer on the same platform")
        before = self.current[id]
        new = before | {field: value_mm}
        try:
            with TemporaryDirectory(dir=self.out) as temp:
                candidate = Path(temp) / (id + ".step")
                measured = self.cad.build_and_measure(new, candidate)
                families.check_source(new, measured)
                self.cad.verify_change(self.initial[id], measured, {field})
                if families.deviations(new, measured, self.tol):
                    raise ValueError("Interface does not pass reinspection")
                final_path = self.final / candidate.name
                candidate.rename(final_path)
                if hasattr(measured, "source"):
                    measured.source = final_path.resolve()
        except (ValueError, RuntimeError) as exc:
            self.failed.add(id)
            self.record("rollback", {"id": id, "issue": str(exc)[:500]})
            raise Refused(
                "STEP validation failed. Original retained. Request engineering review."
            ) from None
        self.current[id] = new
        self.actual[id] = measured
        row = dict(
            id=id,
            field=field,
            before_mm=self.initial[id][field + "_mm"],
            after_mm=measured[field + "_mm"],
            reference_id=reference_id,
            eligible_peers=[r["id"] for r in e["peers"]],
            verified=True,
        )
        self.changes.append(row)
        self.memory.decide(id, "repaired", row)
        self.record("verified_repair", row)
        self.pending.remove(id)
        self.refresh()
        return row

    def refresh(self):
        if self.pending:
            return
        self.groups = families.groups(list(self.current.values()), self.actual, self.tol)
        self.memory.library("after", self.groups)
        holds = {r["id"] for r in self.reviews}
        for pid, p in self.current.items():
            if pid not in holds:
                path = self.final / (pid + ".step")
                if not path.exists():
                    shutil.copyfile(self.original / path.name, path)
                self.memory.model("after", p, self.actual[pid])
        if holds:
            self.stage = "review"

    def produce(self):
        if self.pending or self.reviews or self.stage != "diagnosed":
            raise Refused("All checks must pass first")
        if not self.evidence:
            self.refresh()
        for i, p in self.current.items():
            families.check_source(p, self.actual[i])
            if families.deviations(p, self.actual[i], self.tol):
                raise Refused("Unresolved interface")
        self.plan = planning.plan(list(self.current.values()), self.settings)
        self.stage = "planned"
        self.record("plan_ready", self.plan["comparison"]["optimized"])
        return self.plan["comparison"]


def run_rules(session):
    """Deterministic experimental baseline, never a silent fallback on network errors."""

    def call(name, **kw):
        result = session.invoke(name, kw)
        if not result["ok"]:
            raise RuntimeError(result["issue"])
        return result["result"]

    call("inspect_orders")
    call("discover_families")
    for pid in session.pending.copy():
        e = call("lookup_evidence", id=pid)
        if not e["blocked_by"]:
            result = session.invoke(
                "repair_interface",
                dict(
                    id=pid,
                    field=e["issues"][0],
                    value_mm=e["declared_target_mm"],
                    reference_id=e["peers"][0]["id"],
                ),
            )
            if result["ok"]:
                continue
        call("request_review", id=pid, reason=", ".join(session.blocks(pid)) or "Review required")
    if not session.done:
        call("plan_production")
