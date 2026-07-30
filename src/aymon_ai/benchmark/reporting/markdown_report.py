from pathlib import Path

from aymon_ai.benchmark.schemas.result import BenchmarkResult


def write_markdown(
    path: Path,
    *,
    benchmark_id: str,
    latency: dict[str, dict[str, object]],
    quality: dict[str, dict[str, object]],
    results: list[BenchmarkResult],
    dirty: bool,
) -> None:
    lines = [
        "# AyMON LLM Benchmark Baseline v1",
        "",
        f"Benchmark: `{benchmark_id}`",
        "",
    ]
    if dirty:
        lines.extend(
            [
                "> Uyarı: çalışma ağacı kirliydi; sonuçlar commit dışı değişiklikleri içerir.",
                "",
            ]
        )
    lines.extend(
        [
            "## Yönetici özeti",
            "",
            "Fixture ve agent sonuçları yalnız aynı mod içindeki modeller arasında "
            "karşılaştırılır. "
            "TTFT gerçek token streaming uygulanmadığı için `null` bırakılmıştır.",
            "",
            "## Model karşılaştırması",
            "",
            "| Model | Runs | Completion | Tool Acc. | Arg Exact | Invalid Call | "
            "Artifact | P50 ms | P95 ms | P99 ms | Confidence |",
            "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|",
        ]
    )
    for model in sorted(quality):
        q = quality[model]
        lat = latency.get(model, {})
        lines.append(
            "| {model} | {runs} | {completion} | {tool} | {args} | {invalid} | "
            "{artifact} | {p50} | {p95} | {p99} | {confidence} |".format(
                model=model,
                runs=q["sample_count"],
                completion=_percent(q["completion_rate"]),
                tool=_percent(q["tool_accuracy"]),
                args=_percent(q["argument_match_rate"]),
                invalid=_percent(q["invalid_call_rate"]),
                artifact=_percent(q["artifact_valid_rate"]),
                p50=_number(lat.get("p50")),
                p95=_number(lat.get("p95")),
                p99=_number(lat.get("p99")),
                confidence=lat.get("confidence", "n/a"),
            )
        )
    failures = [result for result in results if result.error and not result.is_warmup]
    lines.extend(
        [
            "",
            "## Timing yaklaşımı",
            "",
            "- Warm-up çalışmaları ana percentile havuzundan çıkarılır.",
            "- Yalnız başarılı ölçüm çalışmaları latency percentile havuzuna girer.",
            "- Hatalar ayrı failure sayısı ve error code ile raporlanır.",
            "- 30'dan az başarılı örnek `exploratory` olarak işaretlenir.",
            "- Planning, MCP, summary ve end-to-end ayrı kaydedilir.",
            "",
            "## Başarısızlıklar",
            "",
            f"Ölçüm havuzunda {len(failures)} başarısız çalışma vardır.",
            "",
        ]
    )
    if failures:
        lines.extend(
            [
                "| Model | Case | Category | Error |",
                "|---|---|---|---|",
                *[
                    f"| {r.model.model_name} | {r.case_id} | {r.category} | {_error_code(r)} |"
                    for r in failures[:10]
                ],
                "",
            ]
        )
    lines.extend(
        [
            "## Bilinen sınırlamalar",
            "",
            "- Gateway E2E, gerçek streaming, güvenilir TTFT ve disconnect cancellation "
            "bu fazda yoktur.",
            "- GPU/CPU sampler yoktur; resource metrikleri `null`/unavailable olarak işaretlenir.",
            "- İnsan skorları doldurulmak üzere `human_review.csv` şablonundadır.",
            "- Fake model sonucu üretim model önerisi için kullanılamaz.",
            "",
        ]
    )
    path.write_text("\n".join(lines), encoding="utf-8")


def _percent(value: object) -> str:
    number = _as_float(value)
    return "n/a" if number is None else f"{number * 100:.1f}%"


def _number(value: object) -> str:
    number = _as_float(value)
    return "n/a" if number is None else f"{number:.2f}"


def _as_float(value: object) -> float | None:
    if isinstance(value, int | float) and not isinstance(value, bool):
        return float(value)
    return None


def _error_code(result: BenchmarkResult) -> str:
    return result.error.code if result.error is not None else ""
