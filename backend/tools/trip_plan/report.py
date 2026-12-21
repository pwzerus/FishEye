"""Check every plan against its facts and write an HTML page of the results.

    python -m tools.trip_plan.report F:/tmp/trip/bundles.json F:/tmp/trip/outputs.json F:/tmp/trip/report.html
"""
from __future__ import annotations

import html
import json
import re
import statistics
import sys

from app.services import trip_plan as tp

OPT_ZH = {"first_time": "第一次钓鱼", "shore_only": "没有船"}


def _bundle(d: dict) -> tp.Bundle:
    d = dict(d)
    d["facts"] = [tp.Fact(**f) for f in d["facts"]]
    d["point"] = tuple(d["point"]) if d.get("point") else None
    return tp.Bundle(**d)


def _render(text: str, b: tp.Bundle) -> str:
    facts = {f.id: f for f in b.facts}
    out = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        if line.startswith("#"):
            out.append(f"<h4>{html.escape(line.lstrip('#').strip())}</h4>")
            continue
        esc = re.sub(r"\*\*(.+?)\*\*", r"<b></b>", html.escape(line))

        def one(fid: str) -> str:
            f = facts.get(fid)
            if f is None:
                return f'<span class="bad">{fid}?</span>'
            tip = html.escape(f"{f.source}: {f.text}")
            if f.url:
                return f'<a href="{html.escape(f.url)}" title="{tip}" target="_blank">{fid[1:]}</a>'
            return f'<span title="{tip}">{fid[1:]}</span>'

        def cite(m: re.Match) -> str:
            # Neighbouring sources read as one number ("411"): keep them apart with commas.
            return "<sup>" + ", ".join(one(i) for i in re.findall(r"F\d+", m.group(0))) + "</sup>"

        out.append("<p>" + re.sub(r"(?:\s*\[F\d+\])+", cite, esc) + "</p>")
    return "\n".join(out)


def main(bundles_path: str, outputs_path: str, out_path: str) -> int:
    cases = json.load(open(bundles_path, encoding="utf-8"))
    outputs = json.load(open(outputs_path, encoding="utf-8")) if outputs_path != "-" else {"results": [], "spent": 0, "model": "无"}
    by_id = {r["id"]: r for r in outputs["results"]}
    cards, rows = [], []
    for c in cases:
        b = _bundle(c["bundle"])
        req = b.request
        opts = "、".join(OPT_ZH[o] for o in req["options"]) or "无"
        head = (f"<b>{c['id']}</b> · {html.escape(req['place'])} · {req['day']} · 勾选：{opts} · "
                f"想钓：{html.escape(req['fish'] or '不限')} · {req['lang']} <span class='note'>({html.escape(c['note'])})</span>")
        if b.refusal:
            rows.append({"id": c["id"], "kind": "no_model", "ok": True})
            cards.append(f"<section><div class='head'>{head}</div><p class='refusal'>不调用模型：{html.escape(c['reply'])}</p></section>")
            continue
        r = by_id.get(c["id"]) or {}
        why = tp.tidy(r["text"], req["lang"], [s["name"] for s in b.spots]) if r.get("text") else None
        spots = "、".join(f"{s['name']}（{s['km']} km）" for s in b.spots)
        facts = "".join(f"<li><b>{f.id}</b> {html.escape(f.text)} <i>— {html.escape(f.source)}</i></li>" for f in b.facts)
        plan = _render(tp.render_plan(b, req["lang"], why), b)
        if why is None:
            rows.append({"id": c["id"], "kind": "template", "ok": True})
            meta = "只用模板（没有调用 AI，0 成本）" + (f" · AI 未运行：{html.escape(r['error'])}" if r.get("error") else "")
            cards.append(f"<section><div class='head'>{head}</div><div class='meta'>代码选的水域：{html.escape(spots)} · {meta}</div>"
                         f"<div class='plan'>{plan}</div><details><summary>{len(b.facts)} 条事实</summary><ul>{facts}</ul></details></section>")
            continue
        chk = tp.check(b, why)
        rows.append({"id": c["id"], "kind": "plan", "ok": chk["ok"], "cost": r["cost"], "ms": r["ms"],
                     "in": r["in"], "out": r["out"], "check": chk})
        issues = [f"{k}: {v}" for k, v in chk.items() if k not in ("ok", "facts_used", "missing_lines") and v not in ([], None, True)]
        cards.append(
            f"<section><div class='head'>{head}</div>"
            f"<div class='meta'>代码选的水域：{html.escape(spots)} · AI 写推荐理由：成本 ${r['cost']:.5f} · {r['ms'] / 1000:.1f} 秒 · "
            f"自动检查：{'<span class=ok>通过</span>' if chk['ok'] else '<span class=bad>有问题</span>'}</div>"
            + (f"<ul class='bad'>{''.join(f'<li>{html.escape(i)}</li>' for i in issues)}</ul>" if issues else "")
            + f"<div class='plan'>{plan}</div>"
            f"<details><summary>{len(b.facts)} 条事实</summary><ul>{facts}</ul></details></section>")
    plans = [x for x in rows if x["kind"] == "plan"]
    costs = [x["cost"] for x in plans]
    secs = [x["ms"] / 1000 for x in plans]
    summary = {
        "cases": len(rows), "plans": len(plans), "no_model": sum(x["kind"] == "no_model" for x in rows),
        "template_only": sum(x["kind"] == "template" for x in rows), "plans_ok": sum(x["ok"] for x in plans),
        "spent": outputs["spent"], "model": outputs["model"],
        "cost_avg": statistics.mean(costs) if costs else 0, "cost_max": max(costs, default=0),
        "sec_median": statistics.median(secs) if secs else 0, "sec_max": max(secs, default=0),
        "problems": {x["id"]: [k for k, v in x["check"].items() if k not in ("ok", "facts_used", "missing_lines") and v not in ([], None, True)]
                     for x in plans if not x["ok"]},
    }
    top = (f"<h1>出行规划原型：{summary['cases']} 个测试请求</h1><p>模型 {summary['model']} · AI 写了 {summary['plans']} 段推荐理由，"
           f"{summary['no_model']} 个请求代码直接回答，{summary['template_only']} 份只用模板 · 自动检查通过 "
           f"{summary['plans_ok']}/{summary['plans']} · 总花费 ${summary['spent']:.4f} · 每份平均 ${summary['cost_avg']:.5f}，"
           f"最多 ${summary['cost_max']:.5f} · 用时中位 {summary['sec_median']:.1f} 秒，最长 {summary['sec_max']:.1f} 秒</p>"
           "<p class='note'>上标数字是事实编号，点开是来源。原型，没有上线。</p>")
    style = ("<style>body{font:16px/1.6 system-ui,sans-serif;max-width:880px;margin:24px auto;padding:0 16px;color:#1d2b36}"
             "section{border:1px solid #d6dde3;border-radius:10px;padding:14px 18px;margin:18px 0}"
             ".head{font-size:15px}.meta{font-size:13px;color:#4c5d6b;margin:6px 0}.note{color:#6b7b88;font-size:13px}"
             "h4{margin:12px 0 4px}p{margin:4px 0}sup a{text-decoration:none}.ok{color:#17803d}.bad{color:#b42318}"
             ".refusal{background:#f4f6f8;padding:8px;border-radius:6px}details{font-size:13px;margin-top:8px}</style>")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(f"<!DOCTYPE html><html lang='zh'><head><meta charset='utf-8'><title>出行规划原型测试</title>{style}</head>"
                f"<body>{top}{''.join(cards)}</body></html>")
    json.dump(summary, sys.stdout, ensure_ascii=False, indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:4]))
