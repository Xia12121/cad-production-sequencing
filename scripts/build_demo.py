"""Rebuild the offline replay from the two recorded DeepSeek runs and the baseline."""

import base64
import json
import re
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "web"
DATA = ROOT / "demo-data"
SAMPLE = DATA / "step-demo"


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def load_run(folder, source):
    run = DATA / folder
    events = [json.loads(line) for line in (run / "trace.jsonl").read_text().splitlines()]
    return dict(
        status=read(run / "status.json"),
        evidence=read(run / "refinement.json")["evidence"]["C"],
        products=read(ROOT / "examples" / source)["products"],
        platforms=[g["ids"] for g in read(run / "families_before.json") if g["level"] == "platform"],
        readings=[e["data"] for e in events if e["action"] == "read_step"],
        tokens=[e["data"]["tokens"] for e in events if e["action"] == "deepseek"],
        calls=[e["action"][5:] for e in events if e["action"].startswith("call.")],
    )


def build():
    cases = dict(
        standard=load_run("step-demo", "from_step.json"),
        locked=load_run("lock-check", "locked.json"),
        plan=read(SAMPLE / "plan.json"),
        csv=(SAMPLE / "sequence.csv").read_bytes().decode("utf-8"),
    )
    for name in ("refinement.json", "plan.json", "sequence.csv"):
        if (SAMPLE / name).read_bytes() != (DATA / "rules" / name).read_bytes():
            raise ValueError("Baseline changed. Update the comparison before rebuilding.")
    for case, count in (("standard", 5), ("locked", 4)):
        run = cases[case]
        if len(run["calls"]) != count or len(run["tokens"]) != count:
            raise ValueError("Unexpected run length")
    assets = WEB / "assets"
    pieces = {
        "DATA": json.dumps(cases, ensure_ascii=False, separators=(",", ":")).replace("<", r"\u003c"),
        "FONT": base64.b64encode((assets / "inter.woff2").read_bytes()).decode("ascii"),
        "CSS": (WEB / "demo.css").read_text(),
        "LICENSES": "\n".join(
            (assets / f"license.{part}.txt").read_text() for part in ("three", "inter")
        ),
        "THREE": (assets / "three.min.js").read_text(),
        "VIEWER": (WEB / "bottle-view.js").read_text(),
        "APP": (WEB / "replay.js").read_text(),
    }
    html = re.sub(
        r"@@([A-Z]+)@@",
        lambda m: pieces[m[1]].replace("</script", r"<\/script"),
        (WEB / "template.html").read_text(),
    )
    (ROOT / "demo.html").write_text(html, encoding="utf-8")
    files = [
        ROOT / "demo.html",
        ROOT / "examples/from_step.json",
        ROOT / "examples/locked.json",
        ROOT / "examples/feedback.json",
        ROOT / "examples/bottles.json",
        *(ROOT / "examples/step").glob("*.step"),
        *DATA.rglob("*"),
    ]
    with ZipFile(ROOT / "demo.zip", "w") as z:
        for file in sorted(files):
            if file.is_file() and file.suffix in {".html", ".json", ".step", ".csv", ".jsonl"}:
                name = file.relative_to(ROOT).as_posix()
                z.writestr(ZipInfo(name), file.read_bytes(), compress_type=ZIP_DEFLATED, compresslevel=9)


if __name__ == "__main__":
    build()
