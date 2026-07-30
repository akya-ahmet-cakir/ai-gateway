import html
from pathlib import Path

from aymon_ai.benchmark.schemas.result import BenchmarkResult


def write_html(path: Path, results: list[BenchmarkResult]) -> None:
    rows: list[str] = []
    models = sorted({result.model.model_name for result in results})
    categories = sorted({result.category for result in results})
    for result in results:
        status = "failure" if result.error else "success"
        rows.append(
            "<tr data-model='{model}' data-category='{category}' data-status='{status}'>"
            "<td>{model}</td><td>{case}</td><td>{category}</td><td>{status}</td>"
            "<td>{tool}</td><td>{args}</td><td>{latency:.3f}</td><td>{error}</td></tr>".format(
                model=html.escape(result.model.model_name),
                case=html.escape(result.case_id),
                category=html.escape(result.category),
                status=status,
                tool=result.quality.tool_selection_correct,
                args=html.escape(str(result.quality.argument_match)),
                latency=result.timings.end_to_end_ms,
                error=html.escape(result.error.code if result.error else ""),
            )
        )
    document = """<!doctype html>
<html lang="tr"><meta charset="utf-8">
<meta name="viewport" content="width=device-width">
<title>AyMON Benchmark</title>
<style>
body { font:14px system-ui; margin:2rem; color:#182230 }
h1 { margin-bottom:.3rem }
.note { color:#52606d }
.filters { display:flex; gap:1rem; margin:1.5rem 0 }
select { padding:.45rem }
table { border-collapse:collapse; width:100% }
th,td { border:1px solid #d9e2ec; padding:.55rem; text-align:left }
th { background:#f0f4f8 }
tr[data-status=failure] { background:#fff3f3 }
</style>
<h1>AyMON LLM Benchmark Baseline v1</h1>
<p class="note">
Self-contained, redacted case view. TTFT is unavailable until true streaming exists.
</p>
<div class="filters">
<label>Model <select id="model">
<option value="">Tümü</option>__MODEL_OPTIONS__</select></label>
<label>Kategori <select id="category">
<option value="">Tümü</option>__CATEGORY_OPTIONS__</select></label>
<label>Durum <select id="status">
<option value="">Tümü</option><option>success</option><option>failure</option>
</select></label>
</div>
<table><thead><tr><th>Model</th><th>Case</th><th>Kategori</th><th>Durum</th>
<th>Tool doğru</th><th>Argüman</th><th>E2E ms</th><th>Hata</th></tr></thead>
<tbody>__ROWS__</tbody></table>
<script>
const selects=[...document.querySelectorAll('select')];
function filter() {
 const m=document.querySelector('#model').value;
 const c=document.querySelector('#category').value;
 const s=document.querySelector('#status').value;
 document.querySelectorAll('tbody tr').forEach(r => {
  r.hidden=!!((m&&r.dataset.model!==m)||(c&&r.dataset.category!==c)
    ||(s&&r.dataset.status!==s));
 });
}
selects.forEach(x=>x.addEventListener('change',filter));
</script></html>"""
    document = document.replace(
        "__MODEL_OPTIONS__",
        "".join(f"<option>{html.escape(model)}</option>" for model in models),
    )
    document = document.replace(
        "__CATEGORY_OPTIONS__",
        "".join(f"<option>{html.escape(category)}</option>" for category in categories),
    )
    document = document.replace("__ROWS__", "".join(rows))
    path.write_text(document, encoding="utf-8")
