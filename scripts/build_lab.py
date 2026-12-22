"""Package the interactive 100-order lab for static hosting and offline use."""
import base64
import json
import re
from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

if __package__:
    from .compare_refinement import inputs
else:
    from compare_refinement import inputs

ROOT = Path(__file__).resolve().parents[1]
LAB = ROOT / "web" / "lab"
ASSETS = ROOT / "web" / "assets"
DATA = ROOT / "demo-data" / "cad100"
CAD = ROOT / "demo-data" / "refinement100" / "cad"


def lab_inputs(cad=CAD):
    """Package both sets of verified assignments and the STEP profiles used to render them."""
    states, changes = inputs(cad)
    before = {row["part"]: row for row in states["before"]}
    profiles = json.loads((DATA / "profiles.json").read_text())
    if len(before) != 432 or before.keys() != profiles.keys():
        raise ValueError("Mismatch between 100-order fixture and STEP profile records")
    policy = json.loads((cad / "report.json").read_text())["policy"]
    revisions = []
    for pid, change in changes.items():
        if change["after_profile"] != profiles[pid]:
            raise ValueError(f"Unexpected repaired profile for {pid}")
        revisions.append({
            **{key: change[key] for key in ("order", "part", "reference_part", "reference_order",
                                            "before_mm", "after_mm", "target_mm", "tolerance_mm")},
            "min_land": policy["minimum_land_mm"],
            "before": dict(before[pid], rz=change["before_profile"]),
        })
    parts = [dict(row, rz=profiles[row["part"]]) for row in states["after"]]
    return parts, revisions


def build_html(cad=CAD):
    parts, revisions = lab_inputs(cad)
    text = (LAB / "template.html").read_text()
    css = (LAB / "lab.css").read_text()
    css = css.replace("INTER_WOFF", base64.b64encode((ASSETS / "inter.woff2").read_bytes()).decode())
    scripts = ["const PARTS=" + json.dumps(parts, separators=(",", ":")) + ";",
               "const REVISIONS=" + json.dumps(revisions, separators=(",", ":")) + ";"]
    for path in [ASSETS / "three.min.js", LAB / "engine.js", LAB / "viewer.js", LAB / "app.js"]:
        scripts.append(path.read_text())
    code = re.sub(r"</script", r"<\\/script", "\n;\n".join(scripts), flags=re.I)
    licenses = "\n".join((ASSETS / f"license.{k}.txt").read_text() for k in ("three", "inter"))
    text = text.replace("<!--STYLE-->", "<style>" + css + "</style>")
    text = text.replace("<!--SCRIPTS-->", "<script>" + code + "</script>")
    html = text.replace("<!--LICENSES-->", "<!--\n" + licenses.replace("--", "- -") + "\n-->")
    return html


def main():
    html = build_html()
    (ROOT / "index.html").write_text(html, encoding="utf-8")
    with ZipFile(ROOT / "100-bottles-demo.zip", "w") as z:
        z.writestr(ZipInfo("index.html", date_time=(2026, 1, 1, 0, 0, 0)), html, compress_type=ZIP_DEFLATED)
    print(f"Wrote index.html ({len(html.encode()):,} bytes) and 100-bottles-demo.zip")


if __name__ == "__main__":
    main()
