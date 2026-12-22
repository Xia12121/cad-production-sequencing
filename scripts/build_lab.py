"""Package the interactive 100-order lab for static hosting and offline use."""
import base64
import csv
import json
import re
from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[1]
LAB = ROOT / "web" / "lab"
ASSETS = ROOT / "web" / "assets"
DATA = ROOT / "demo-data" / "cad100"


def main():
    with (DATA / "parts.csv").open(newline="", encoding="utf-8") as f:
        parts = list(csv.DictReader(f))
    profiles = json.loads((DATA / "profiles.json").read_text())
    if len(parts) != 432 or {r["part"] for r in parts} != profiles.keys():
        raise ValueError("Mismatch between 100-order fixture and STEP profile records")
    for row in parts:
        row["rz"] = profiles[row["part"]]
    text = (LAB / "template.html").read_text()
    css = (LAB / "lab.css").read_text()
    css = css.replace("INTER_WOFF", base64.b64encode((ASSETS / "inter.woff2").read_bytes()).decode())
    scripts = ["const PARTS=" + json.dumps(parts, separators=(",", ":")) + ";"]
    for path in [ASSETS / "three.min.js", LAB / "engine.js", LAB / "viewer.js", LAB / "app.js"]:
        scripts.append(path.read_text())
    code = re.sub(r"</script", r"<\\/script", "\n;\n".join(scripts), flags=re.I)
    licenses = "\n".join((ASSETS / f"license.{k}.txt").read_text() for k in ("three", "inter"))
    text = text.replace("<!--STYLE-->", "<style>" + css + "</style>")
    text = text.replace("<!--SCRIPTS-->", "<script>" + code + "</script>")
    html = text.replace("<!--LICENSES-->", "<!--\n" + licenses.replace("--", "- -") + "\n-->")
    (ROOT / "index.html").write_text(html, encoding="utf-8")
    with ZipFile(ROOT / "100-bottles-demo.zip", "w") as z:
        z.writestr(ZipInfo("index.html", date_time=(2026, 1, 1, 0, 0, 0)), html, compress_type=ZIP_DEFLATED)
    print(f"Wrote index.html ({len(html.encode()):,} bytes) and 100-bottles-demo.zip")


if __name__ == "__main__":
    main()
