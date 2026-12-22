"""Build a standalone, filterable report from a completed discovery run."""

import json
from html import escape
from pathlib import Path

_KINDS = {
    "geometry": "几何共用候选",
    "process": "共工序候选",
    "stock": "毛坯候选",
    "approved_spec": "工厂已认可规格",
}


def _text(value):
    return escape(str(value), quote=True)


def _section(title, note, columns, rows):
    header = "".join(f'<th scope="col">{name}</th>' for name in columns)
    body = "".join(rows)
    empty = "" if body else " hidden"
    return (
        f'<section class="panel"><h2>{title} <output>{len(rows)}</output></h2><p>{note}</p>'
        f'<div class="scroll"{empty}><table><thead><tr>{header}</tr></thead>'
        f"<tbody>{body}</tbody></table></div>"
        f'<p class="empty"{" hidden" if body else ""}>当前范围内没有记录</p></section>'
    )


def export_report(out: Path, result: dict, *, note: str = "") -> None:
    """Write UTF-8 HTML. User and model data are rendered only as escaped text."""
    orders = result["orders"]
    parts = {p["id"]: p for p in result["parts"]}
    indices = {order["id"]: i for i, order in enumerate(orders)}
    labels = {order["id"]: order for order in orders}

    def related(ids):
        return list(dict.fromkeys(parts[pid]["order"] for pid in ids if pid in parts))

    def row(members, *cells):
        keys = " ".join(str(indices[m]) for m in members if m in indices)
        return f'<tr data-orders="{keys}">' + "".join(f"<td>{c}</td>" for c in cells) + "</tr>"

    def chips(members):
        items = []
        for oid in members:
            if oid in indices:
                items.append(f'<button type="button" data-order="{indices[oid]}">{_text(oid)}</button>')
            else:
                items.append(f"<span>{_text(oid)}</span>")
        return '<div class="chips">' + "".join(items) + "</div>"

    def relation(members, ids):
        listing = chips(members)
        if len(members) > 6:
            listing = f"<details><summary>展开订单</summary>{listing}</details>"
        refs = "、".join(_text(pid) for pid in ids)
        return (
            f"<strong>{len(members)} 单 · {len(ids)} 件号</strong>{listing}"
            f"<details><summary>查看件号</summary>{refs}</details>"
        )

    def part_name(pid):
        if pid is None:
            return "—"
        part = parts.get(pid)
        if not part:
            return _text(pid)
        return f"<b>{_text(pid)}</b><small>{_text(part['reference'])}</small>" + chips([part["order"]])

    options = "".join(
        f'<option value="{i}">{_text(o["id"])} · {_text(o["source"])} · 数量 {_text(o["qty"])}</option>'
        for i, o in enumerate(orders)
    )
    family_rows = []
    shared = 0
    for group in sorted(result["families"], key=lambda g: -g["order_count"]):
        members = related(group["parts"])
        shared += len(members) > 1
        family_rows.append(
            row(
                members,
                f"<b>{_text(group['name'])}</b><small>{_text(group.get('id', ''))} · "
                f"{len(members)}/{len(orders)} 单</small>",
                relation(members, group["parts"]),
                _text(group["quantity"]),
                _text(group["basis"]),
            )
        )

    candidates, approved = [], []
    for batch in result["batches"]:
        kind = batch["kind"]
        rows = approved if kind == "approved_spec" else candidates
        members = list(dict.fromkeys(batch["orders"] + related(batch["parts"])))
        rows.append(
            row(
                members,
                f'<span class="tag">{_KINDS.get(kind, "待核实候选")}</span>'
                f"<b>{_text(batch['label'])}</b><small>{_text(batch['id'])}</small>",
                relation(members, batch["parts"]),
                _text(batch["quantity"]),
                _text(batch["reason"]),
            )
        )

    reviews = [
        row(
            related([r["part"], r["peer"]]),
            part_name(r["part"]),
            part_name(r["peer"]),
            _text(r["reason"]),
            _text(r["action"]),
        )
        for r in result["reviews"]
    ]
    evidence = []
    risks = []
    for pid, part in parts.items():
        oid = part["order"]
        order = labels.get(oid, {})
        flags = list(part["warnings"])
        if not part["shape"]:
            flags.insert(0, "缺少几何信息")
        risk = "<br>".join(map(_text, flags))
        if flags:
            risks.append(row([oid], part_name(pid), _text(part["family"]), risk))
        raw = json.dumps(
            {
                **part["evidence"],
                "facts": part.get("facts", {}),
                "observation": part.get("unit"),
                "occurrence": part.get("occurrence"),
            },
            ensure_ascii=False,
            indent=2,
        )
        evidence.append(
            row(
                [oid],
                part_name(pid),
                f"{_text(order.get('source', '—'))}<small>订单数量 {_text(order.get('qty', '—'))}</small>",
                _text(part["family"]),
                f"{_text(part['shape'] or '未知')}<details><summary>查看证据</summary>"
                f"<pre>{_text(raw)}</pre></details>",
                risk or "—",
            )
        )

    steps = "".join(
        f"<li><b>{_text(s['stage'])}</b><p>{_text(s['detail'])}</p></li>" for s in result["sequence"]
    )
    metrics = (
        (len(orders), "订单"),
        (len(parts), "件号"),
        (shared, "跨单零件族"),
        (len(candidates), "候选批次"),
        (len(reviews), "待复核项"),
    )
    totals = "".join(f"<div><strong>{n}</strong>{title}</div>" for n, title in metrics)
    batch_cols = ("批次与类型", "涉及订单与件号", "数量", "合批依据")
    tables = [
        _section(
            "模型归组",
            "按覆盖订单数排序。归入同一零件族只表示存在相似性，能否互换仍需核实。",
            ("零件族", "涉及订单与件号", "数量", "归组依据"),
            family_rows,
        ),
        _section(
            "候选合批",
            "几何相似、共用工序和共用毛坯各有不同适用范围。候选可能重叠，数量请勿累加。",
            batch_cols,
            candidates,
        ),
        _section(
            "已认可规格的合批",
            "工厂已认可的是规格。实际投产仍需按工厂流程审批。",
            batch_cols,
            approved,
        ),
        _section(
            "待人工复核",
            "对照两侧件号和原始证据，确认差异后再决定是否合并。",
            ("零件", "对照零件", "保留原因", "建议动作"),
            reviews,
        ),
        _section(
            "零件风险",
            "汇总输入警告和缺少几何信息的零件。未列出警告也不代表通过检验。",
            ("零件", "零件族", "风险与缺失信息"),
            risks,
        ),
        _section(
            "订单与零件明细",
            "展开证据查看归组所依据的原始字段。",
            ("零件与订单", "来源", "零件族", "几何与证据", "风险"),
            evidence,
        ),
    ]
    html = f"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline';
script-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>跨订单共用分析</title><style>{_STYLE}</style></head>
<body><header><div class="wrap"><div class="eyebrow">制造分析　/　离线报告</div>
<h1>跨订单共用分析</h1><p>全量汇总　·　模型 {_text(result["model"])}</p>
<div class="metrics">{totals}</div></div></header>
<main class="wrap">
<aside>{_text(note)}本报告仅供工程评审。候选建议未经生产批准，不可直接下发生产。</aside>
<div class="tools"><label for="orders">筛选订单</label>
<select id="orders"><option value="">全部订单</option>{options}</select>
<button id="clear" type="button">重置</button>
<label class="toggle"><input type="checkbox" id="shared"> 仅看跨单关系</label>
<div id="status" role="status">点击订单编号可筛选。关联行保留同组订单，数量按整组展示。</div></div>
<noscript>请启用 JavaScript 使用筛选功能。下方为全部结果。</noscript>
{"".join(tables)}
<section><h2>全局建议阶段</h2><p>覆盖全部订单，不随筛选变化。阶段顺序仅供讨论。</p>
{f"<ol>{steps}</ol>" if steps else '<p class="empty">暂无阶段建议</p>'}</section>
</main><script>{_SCRIPT}</script></body></html>"""
    out.mkdir(parents=True, exist_ok=True)
    (out / "report.html").write_text(html, encoding="utf-8")


_STYLE = """
*{box-sizing:border-box}
[hidden]{display:none!important}
body{margin:0;background:#f2f5f6;color:#192f40;font:15px/1.6 system-ui,"PingFang SC","Microsoft YaHei",sans-serif}
.wrap{width:min(1220px,94%);margin:auto}
header{background:#112e40;color:white;padding:38px 0 28px}
.eyebrow{color:#80dfcc;letter-spacing:.13em;font-size:13px}
h1{font-size:clamp(27px,4vw,40px);line-height:1.2;margin:12px 0}
p{margin:0;color:#526778;font-size:14px}
header p{color:#c8d9df;overflow-wrap:anywhere}
.metrics{display:grid;grid-template-columns:repeat(auto-fit,minmax(95px,1fr));gap:12px;margin-top:24px}
.metrics div{border-top:1px solid #406072;padding-top:8px;color:#c8d9df;font-size:13px}
.metrics strong{display:block;color:white;font-size:29px;line-height:1.3;font-variant-numeric:tabular-nums}
aside{background:#fff3dc;color:#794113;border-left:4px solid #c87822;padding:14px 18px;margin:18px 0}
.tools,section{padding:20px 24px;margin-bottom:20px;background:white;border:1px solid #dbe4e8;border-radius:12px}
.tools{display:flex;flex-wrap:wrap;align-items:center;gap:10px;position:sticky;top:0;z-index:2;
box-shadow:0 4px 10px #183b4c0c}
#status{width:100%;font-size:13px;color:#516779;overflow-wrap:anywhere}
button,select{border:1px solid #bfced5;border-radius:6px;padding:6px 12px;font:inherit;color:inherit;
background:white;cursor:pointer;max-width:100%}
select{flex:1;min-width:140px}
.toggle{margin-left:8px}
input{accent-color:#007466}
h2{margin:0 0 4px;font-size:20px}
output,.tag{display:inline-block;font-size:13px;background:#e3f2ef;padding:2px 9px;border-radius:7px;
color:#006557;vertical-align:middle;font-weight:600}
.tag{display:table;margin-bottom:6px;color:#315679;background:#eaf1fa}
.scroll{overflow:auto;margin-top:16px}
table{width:100%;border-collapse:collapse;table-layout:fixed;min-width:680px;font-size:14px}
th,td{text-align:left;vertical-align:top;padding:13px;overflow-wrap:anywhere;border-bottom:1px solid #e3e9eb}
th{color:#3c5467;background:#f2f6f8;font-size:13px}
th:first-child{width:20%}
th:nth-child(2){width:25%}
th:nth-child(3){width:16%}
tr:hover{background:#f9fcfd}
small{display:block;color:#526778;font-size:13px}
.chips{display:flex;flex-wrap:wrap;gap:5px;margin-top:5px}
.chips button{font-size:13px;background:#f2faf9;color:#00695f;border-color:#c2e2dd;padding:2px 7px;
overflow-wrap:anywhere}
button:hover,.chips button[aria-pressed=true],.chips button:hover{background:#00695f;color:white}
summary{cursor:pointer;color:#00695f;font-size:13px;padding:4px 0}
pre{white-space:pre-wrap;overflow-wrap:anywhere;font-size:12px;background:#f3f6f8;padding:8px}
.empty{background:#f5f8fa;margin-top:12px;padding:12px;text-align:center}
li{margin:14px 0;overflow-wrap:anywhere}
li::marker{font-weight:700;color:#007466}
@media(max-width:700px){.tools,section{padding:14px}.tools{position:static}.toggle{margin-left:0}}
@media print{body{background:white}.tools{position:static}header,header p,.metrics div,.metrics strong,
.eyebrow{background:white;color:#173748}.scroll{overflow:visible}table{min-width:0}tr{break-inside:avoid}}
"""

_SCRIPT = """
const orders = document.getElementById('orders');
const shared = document.getElementById('shared');
function update() {
  const id = orders.value;
  for (const panel of document.querySelectorAll('.panel')) {
    let count = 0;
    for (const row of panel.querySelectorAll('tbody tr')) {
      const members = row.dataset.orders.split(' ').filter(Boolean);
      row.hidden = (id !== '' && !members.includes(id)) || (shared.checked && members.length < 2);
      if (!row.hidden) count++;
    }
    panel.querySelector('output').textContent = count;
    panel.querySelector('.empty').hidden = count !== 0;
    panel.querySelector('.scroll').hidden = count === 0;
  }
  for (const btn of document.querySelectorAll('[data-order]')) {
    btn.setAttribute('aria-pressed', String(btn.dataset.order === id));
  }
  document.getElementById('status').textContent = orders.selectedOptions[0].textContent
    + (shared.checked ? ' · 仅显示涉及多个订单的关系行，单件明细和风险已隐藏。' : ' · 点击订单编号可筛选。')
    + '关联行保留同组订单，数量按整组展示。';
}
orders.addEventListener('change', update);
shared.addEventListener('change', update);
document.getElementById('clear').addEventListener('click', () => {
  orders.value = '';
  shared.checked = false;
  update();
});
document.addEventListener('click', event => {
  const btn = event.target.closest('[data-order]');
  if (btn) {
    orders.value = btn.dataset.order;
    update();
  }
});
update();
"""
