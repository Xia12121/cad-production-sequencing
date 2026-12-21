"""Export model revisions, lot sequences and a self-contained Chinese report."""

import csv
from html import escape

from .memory import save


def export(session, meta):
    out = session.out
    save(
        out / "refinement.json",
        {
            "changes": session.changes,
            "reviews": session.reviews,
            "evidence": session.evidence,
            "pending": session.pending,
        },
    )
    plan = session.plan
    if plan:
        save(
            out / "refined.json",
            {
                "products": [session.recipe(p, "verified") for p in session.current.values()],
                "settings": session.settings,
            },
        )
        save(out / "plan.json", plan)
        save(out / "bom.json", plan["bom"])
        with (out / "sequence.csv").open("w", newline="", encoding="utf-8-sig") as f:
            keys = ("step", "operation", "spec", "ids", "quantity", "setup_min", "setup_cost_usd")
            writer = csv.DictWriter(f, fieldnames=keys, extrasaction="ignore")
            writer.writeheader()
            for row in plan["batches"]:
                writer.writerow(row | {"ids": "|".join(row["ids"])})
    render(session, meta)


def text(x):
    return escape(str(x), quote=True)


def table(columns, rows):
    head = "".join(f"<th>{text(v)}</th>" for v in columns)
    body = "".join("<tr>" + "".join(f"<td>{text(v)}</td>" for v in row) + "</tr>" for row in rows)
    return (
        f'<div class="scroll"><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>'
    )


def render(session, meta):
    data = [
        (
            pid,
            p["qty"],
            {"steel": "不锈钢", "plastic": "塑料"}[p["material"]],
            f"{p['target']:g}",
            f"{session.initial[pid]['neck_mm']:g} → {session.actual[pid]['neck_mm']:g}",
            f"{session.initial[pid]['gasket_mm']:g} → {session.actual[pid]['gasket_mm']:g}",
            {"screw": "旋盖", "straw": "吸管盖", "flip": "翻盖"}[p["lid"]],
            "需复核" if any(r["id"] == pid for r in session.reviews) else "通过",
        )
        for pid, p in session.current.items()
    ]
    plan = session.plan
    parts = [
        """<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>水杯制造研究 · 批次报告</title>
<style>
*{box-sizing:border-box}body{background:#f6f7f9;color:#172c3e;font:15px/1.65 system-ui,sans-serif;margin:0}
main{max-width:1020px;margin:auto;padding:36px 20px}header{border-top:4px solid #176c66}
h1{font-size:clamp(25px,4vw,34px);line-height:1.25;margin:16px 0 10px}h2{font-size:20px;margin:28px 0 10px}
p{margin:8px 0;color:#425975}small{display:block;color:#176c66;margin-top:16px;letter-spacing:.05em}
.scroll{overflow:auto;background:white;border:1px solid #dce4ea;border-radius:10px}
table{width:100%;text-align:left;font-variant-numeric:tabular-nums;border-collapse:collapse;font-size:14px}
td,th{padding:9px 13px;border-bottom:1px solid #e4e9ee}th{font-weight:500;background:#e8f0f4;white-space:nowrap}
tr:last-child td{border:none}td:first-child{color:#11665a;font-weight:600}tr:hover td{background:#f3faf9}
summary{cursor:pointer;padding:9px 0;color:#125c54}strong{color:#126862}.hold{color:#913d1b}
aside{background:#e2f2ed;padding:14px 18px;border-radius:10px;margin:12px 0}
aside.hold{background:#fff0df}footer{border-top:1px solid #dce4ea;margin-top:22px;padding-top:12px;color:#52667c}
@media print{main{padding:0}.scroll{overflow:visible}td,th{padding:4px}h2{break-after:avoid}tr{break-inside:avoid}}
</style><main><header>"""
    ]
    model = meta["model"] or "离线规则基线"
    parts.append(
        f"<small>制造规划实验　/　{text(model)}　/　{len(data)} 款 · {sum(r[1] for r in data)} 件</small>"
    )
    if plan:
        parts.append(f"<h1>已核验 {len(data)} 款水杯，建议分 {len(plan['batches'])} 批作业</h1>")
    else:
        parts.append(f'<h1 class="hold">{len(session.reviews)} 款需要工程复核，整批暂停排产</h1>')
    parts.append(
        "</header><p>按 STEP 读回的接口尺寸检查。公差范围为目标值 ±"
        + text(session.tol)
        + " mm。通过仅表示满足本模板的几何检查。</p>"
    )
    labels = {
        "neck": "杯口",
        "gasket": "密封圈",
        "lid": "杯盖",
        "body": "杯身",
        "finish": "表面处理",
        "accessory": "配件",
    }
    for r in session.changes:
        peers = "、".join(r["eligible_peers"])
        parts.append(
            f"<aside><strong>{text(r['id'])} · {labels[r['field']]}修复</strong>　{text(r['before_mm'])} → {text(r['after_mm'])} mm。"
            f" 同平台参照款为 {text(peers)}，本次选用 {text(r['reference_id'])}。重新导出并读回后，其余零件通过几何与颜色比对。</aside>"
        )
    for r in session.reviews:
        parts.append(
            f'<aside class="hold">{text(r["id"])} · {text(r["reason"])}　{text(", ".join(r["blocked_by"]))}</aside>'
        )
    parts += [
        "<h2>接口核验（mm）</h2>",
        table(["款式", "数量", "杯身", "目标", "杯口前后", "密封圈前后", "杯盖", "检查"], data),
    ]
    parts.append(
        "<h2>跨款共用情况</h2><p>家族按功能或设计特征归类。排产另按接口和制造规格分批。覆盖率按款数计算。</p>"
    )
    levels = {"function": "功能", "family": "家族", "spec": "规格", "platform": "平台"}
    parts.append(
        table(
            ["层级", "零件", "特征", "款式", "覆盖率", "需求量"],
            [
                (
                    levels[g["level"]],
                    labels[g["role"]],
                    " / ".join(map(str, g["spec"])) or "全部",
                    "、".join(g["ids"]),
                    f"{g['commonality']:.1%}",
                    g["qty"],
                )
                for g in session.groups
                if g["count"] >= 2
            ],
        )
    )
    if plan:
        comparisons = plan["comparison"]
        parts.append(
            "<h2>模拟换型时间和成本</h2><p>单条产线，按相邻工序和批次的切换计费，不含加工、运输、等待和交期。默认参数未经工厂标定。</p>"
        )
        names = {"original": "逐单完成", "batched": "同规格合批", "optimized": "合批后排序"}
        parts.append(
            table(
                ["方案", "作业批次", "工序切换次数", "准备时间（分钟）", "准备成本（美元）"],
                [
                    (
                        names[k],
                        r["batch_count"],
                        r["operation_changes"],
                        f"{r['setup_min']:.2f}",
                        f"{r['setup_cost_usd']:.2f}",
                    )
                    for k, r in comparisons.items()
                ],
            )
        )
        parts.append(
            "<details><summary>查看本次计算参数</summary>"
            + table(["参数", "数值"], plan["settings"].items())
            + "</details>"
        )
        for r in plan["suggestions"]:
            parts.append(
                f"<aside>待工程评估 · {text(r['id'])} 的接口从 {text(r['from_mm'])} 改为 {text(r['to_mm'])} mm，"
                f"单项模拟净收益 {r['net_saving_usd']:.2f} 美元。未修改 CAD，不计入上述结果。</aside>"
            )
        operations = ["备杯身", "制杯口", "备密封圈", "备杯盖", "表面处理", "装配件", "最终装配"]
        parts.append("<h2>建议作业顺序</h2>")
        parts.append(
            table(
                ["批次", "工序", "规格", "订单", "数量", "换型（分钟）"],
                [
                    (
                        n,
                        operations[b["step"] - 1],
                        b["spec"],
                        "、".join(b["ids"]),
                        b["quantity"],
                        f"{b['setup_min']:g}",
                    )
                    for n, b in enumerate(plan["batches"], 1)
                ],
            )
        )
        for order in plan["bom"]:
            parts.append(
                f"<details><summary>{text(order['id'])} · 物料及处理清单 × {order['quantity']}</summary>"
            )
            parts.append(
                table(["工序", "规格"], [(operations[x["step"] - 1], x["spec"]) for x in order["parts"]])
                + "</details>"
            )
    events = session.memory.db.execute(
        "SELECT substr(utc,12,8),action,coalesce(json_extract(data,'$.id'),'') FROM events ORDER BY seq"
    )
    parts.append(
        "<details><summary>查看工具调用记录（UTC）</summary>"
        + table(["时间", "操作", "款式"], events)
        + "</details>"
    )
    parts.append(
        "<footer>研究样件，未验证真实螺纹、密封压缩、保温、防漏或量产能力。此报告不签发生产指令。</footer></main></html>"
    )
    (session.out / "report.html").write_text("".join(parts), encoding="utf-8")
