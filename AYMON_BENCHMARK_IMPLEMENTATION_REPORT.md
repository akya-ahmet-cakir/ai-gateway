# AyMON Benchmark Platform Implementation Report

## Yapılanlar

- Mevcut FastAPI → LangGraph → LLM → policy → MCP → artifact → summary → SSE
  dikey dilimi korunarak agent-level benchmark yolu eklendi.
- Tool argümanları strict doğrulanıyor. Non-object, parse edilemeyen değer, coercion
  gerektiren tip, negatif offset, 1–100 dışı limit ve extra alanlar
  `INVALID_TOOL_ARGUMENTS` oluyor; MCP çağrısı yapılmıyor.
- Provider'ın ham argümanı, dict olarak parse edilmiş argüman ve policy-normalized
  argüman ayrı kaydediliyor. Varsayılan kullanılan alanlar ayrıca işaretleniyor.
- Kod dışındaki, sanitize edilmiş 40 alarm satırlı `alarms-v1` fixture'ı; gerçek slice
  pagination; `empty`, `timeout`, `partial`, `invalid_schema` ve `transport_error`
  senaryoları eklendi.
- MCP connection, timeout, protocol, tool-not-found, input, result, transport ve unknown
  hataları ayrı kodlara ve güvenli metadata'ya ayrıldı.
- LLM summary girdisine offset, limit, total, returned_count ve truncated metadata'sı
  taşındı. `llm`, `deterministic` ve `none` summary modları eklendi.
- Ollama adapter'ı model identity, süre, token ve throughput metadata'sını normalize ediyor;
  HTTP client aynı model koşusu boyunca yeniden kullanılıyor.
- 20 kategoriyi tanıyan versioned Pydantic dataset şeması ve 40-case JSONL dataset eklendi.
- Dataset × model × case × repeat matrisi, seeded case randomization, warm-up, timeout,
  fail-fast, filtreler, incremental flush ve resume eklendi.
- Tool selection, exact/subset argument, artifact, grounding ve completion evaluator'ları
  eklendi.
- Planning, MCP, summary ve end-to-end timing; P50/P75/P90/P95/P99; quality oranları;
  warm-up exclusion ve per-case repeat confidence etiketi eklendi.
- JSONL, CSV, Markdown ve self-contained filtrelenebilir HTML rapor; failure/tool-call
  dosyaları; human review CSV; manifest; baseline delta ve CI gate çıkışı eklendi.
- Varsayılan redaction, live RID/DOC tokenization, secret key masking ve CSV formula
  koruması eklendi.

## Değiştirilen dosyalar

- `src/aymon_ai/domain/`: strict tool contract, hata sınıfları, artifact pagination
  metadata'sı ve merkezi tool schema.
- `src/aymon_ai/application/ports.py`: model identity ve invocation telemetry sözleşmesi.
- `src/aymon_ai/providers/`: fake/fixture, Ollama telemetry ve MCP error classification.
- `src/aymon_ai/agent/graph.py`: doğru summary metadata'sı ve üç summary modu.
- `src/aymon_ai/benchmark/`: dataset, provider, evaluator, runner, telemetry/statistics,
  persistence, reports, regression ve CLI.
- `src/aymon_ai/evaluation/fixtures/alarms_v1.json`: sanitize fixture ve fixture metadata.
- `tests/evaluation/alarm_queries_v1.jsonl`: 40-case benchmark dataset.
- `tests/benchmark/` ve mevcut testler: P0, dataset, fixture, percentile ve two-model runner
  testleri.
- `README.md`, `.env.example`, `.gitignore`, `pyproject.toml`: kullanım, summary ayarı,
  report ignore ve CLI entry point.

Repository başlangıçta kirliydi. Başlangıçtaki commit edilmemiş değişiklikler resetlenmedi;
uygulama onların üzerine yapıldı ve manifest dirty-tree uyarısı üretir.

## Mimari kararlar

Resmî model karşılaştırması HTTP/SSE yolundan ayrılan `BenchmarkOrchestrator` ile yapılır.
Bu sayede fixture verisi bütün modellere aynı kalır ve transport overhead kalite skoruna
karışmaz. Production API request body üzerinden model seçimi eklenmedi.

Fixture ve live aynı `McpPort`; fake ve Ollama aynı `LlmPort` sözleşmesine bağlıdır. Gelecek
`LlamaCppProvider`, `identity`, `plan_tool_call`, `generate_alarm_summary`, `health` ve
`aclose` metotlarını uygulamalıdır.

Gerçek SSE streaming mevcut olmadığı için mevcut post-hoc kelime parçalama değiştirilmedi
ve TTFT ölçülmedi. `ttft_ms=null`, manifest'te `streaming_implemented=false` ve
`ttft_reliable=false` yazılır.

## CLI komutları

Dataset:

```powershell
uv run python -m aymon_ai.benchmark validate-dataset `
  --dataset tests/evaluation/alarm_queries_v1.jsonl
```

Fixture smoke:

```powershell
uv run python -m aymon_ai.benchmark run `
  --models fake-a,fake-b `
  --provider fake `
  --dataset tests/evaluation/alarm_queries_v1.jsonl `
  --mode fixture --execution agent `
  --repeat 1 --warmup-runs 1 `
  --summary-mode deterministic
```

Ollama baseline:

```powershell
uv run python -m aymon_ai.benchmark run `
  --models llama3.1:8b,mistral-small3.2:latest,gpt-oss:20b,qwen3.5:9b `
  --provider ollama `
  --dataset tests/evaluation/alarm_queries_v1.jsonl `
  --mode fixture --execution agent `
  --repeat 3 --warmup-runs 1 `
  --summary-mode llm
```

Regression:

```powershell
uv run python -m aymon_ai.benchmark report `
  --input reports/current/results.jsonl `
  --baseline reports/baselines/approved/results.jsonl
```

## Dataset ve fixture yapısı

Dataset her satırda bir `BenchmarkCase` içeren UTF-8 JSONL'dir. Loader satır numaralı
JSON/schema hatası verir, duplicate ID ve bilinmeyen fixture'ı reddeder, SHA-256 üretir.
İlk dataset 40 case içerir.

Fixture 40 benzersiz synthetic alarm satırı içerir. Sonuç
`alarms[offset:offset+limit]`, `total=len(alarms)` ve
`truncated=offset+returned_count<total` ile hesaplanır. Fixture ID, schema version ve
SHA-256 manifest'e yazılır.

## Üretilen metrikler

- Tool selection accuracy, argument exact/subset, invalid-call, artifact validity,
  grounding ve completion.
- Planning, MCP, summary ve end-to-end ms.
- Başarılı/non-warm-up örnekler için min, mean, median, P50/P75/P90/P95/P99, max,
  stddev ve coefficient of variation.
- Ollama mevcutsa input/output token, load/prompt-eval/eval/total duration, prompt/decode
  token/s ve finish reason.
- Warm-up etiketi, error code/stage/retryable/provider error type.

## Rapor formatları

Her output klasöründe `manifest.json`, `config.resolved.yaml`, `results.jsonl`,
`results.csv`, `summary.md`, `comparison.html`, latency/quality/resource JSON,
`failures.jsonl`, `tool_calls.jsonl`, `human_review.csv` ve `regression.json` üretilir.
Excel yerine V1 için self-contained HTML seçildi.

## Test sonuçları

Son doğrulama:

```text
pytest: 19 passed, 1 skipped
ruff: All checks passed
mypy: Success, no issues found
```

Skip edilen test, secret ve opt-in flag olmadan çalışmaması gereken live MCP contract
testidir.

## Örnek benchmark sonucu

İki fake model × 40 case × 1 tekrar çalıştırıldı:

```text
80 measured run
2 warm-up run
12 expected/classified failures
TTFT null: 82/82
```

Failure dağılımı iki model toplamında sekiz `INVALID_TOOL_ARGUMENTS`, iki `MCP_TIMEOUT`
ve iki `MCP_RESULT_INVALID` oldu. Fake sonuçları production model kararı değildir.

## Bilinen sınırlamalar

- Gateway E2E runner, gerçek token streaming, disconnect cancellation ve güvenilir TTFT
  henüz yok.
- Concurrency şemada ve CLI'da vardır ama V1 runner yalnız `concurrency=1` kabul eder.
- GPU/CPU/RAM/event-loop sampler ve soak yok.
- XLSX ve PostgreSQL persistence yok; HTML mevcut, JSONL filesystem persistence kullanılır.
- İnsan değerlendirme puanları şablon olarak vardır, otomatik doldurulmaz.
- `LlamaCppProvider` henüz uygulanmadı.
- Live MCP kodu ve hata sınıflandırması vardır; canlı müşteri ortamı bu çalışmada
  çağrılmadı.
- Gerçek Ollama modelleri mevcut/çalışır varsayılmadı ve bu teslimde 480-run model
  baseline çalıştırılmadı.

## Güvenlik/redaction

Raporlama varsayılan `redact=true` çalışır. Authorization/bearer/token/password/API key
alanları maskelenir. Live RID ve DOC alanları deterministik token'a çevrilir. Live raw tool
result persistence varsayılan olarak açılmaz. CSV formula başlangıçları escape edilir.
`reports/` gitignore içindedir.

## Sonraki faz

1. Gateway event üretimini queue tabanlı gerçek zamanlı SSE'ye çevirip gerçek model token
   stream'ini graph tamamlanmadan yayınlamak.
2. Gateway E2E runner, client disconnect/cancellation ve güvenilir TTFT eklemek.
3. NVML/nvidia-smi ve system sampler eklemek.
4. Concurrency matrisi, soak, XLSX ve `LlamaCppProvider` eklemek.
5. Dört Ollama model smoke koşusundan sonra en iyi iki modeli case başına 50–100 tekrar
   ile promotion benchmark'a almak.

## Açık cevaplar

1. İpek bugün `uv run python -m aymon_ai.benchmark run --models
   llama3.1:8b,mistral-small3.2:latest,gpt-oss:20b,qwen3.5:9b --provider ollama
   --dataset tests/evaluation/alarm_queries_v1.jsonl --mode fixture --execution agent
   --repeat 3 --warmup-runs 1 --summary-mode llm` komutunu çalıştıracak.
2. Ana ham sonuç `reports/bench-*/results.jsonl`, özet `summary.md`, görsel rapor
   `comparison.html` içindedir.
3. P50/P95 yalnız aynı benchmark/model içindeki başarılı, `is_warmup=false` run'ların
   end-to-end sürelerinden hesaplanır. Hatalar ayrı sayılır.
4. Her model için ilk N readiness çalışması `is_warmup=true` olur ve ana istatistikten
   çıkarılır.
5. Her result `mode=fixture|live|fake` taşır; output manifest tek bir modu kaydeder ve
   farklı modlar aynı rapor koşusunda karıştırılmaz.
6. Beklenen tool gereksinimi/adı ile modelin ham tool seçiminin eşitlik oranıdır.
7. Object olmayan, parse edilemeyen, strict tipe uymayan, extra veya aralık dışı argüman
   `INVALID_TOOL_ARGUMENTS`, `invalid_call=true` olur; MCP çağrılmaz.
8. Hayır. Benchmark factory aynı process içinde her model için provider instance oluşturur;
   production global model ayarı değişmez.
9. `LlmPort` ve onun `ModelIdentity`/`InvocationMetrics` sözleşmesi kullanılacak.
10. Hayır.
11. Hayır; bu nedenle her zaman `null`.
12. Güvenilir TTFT, gerçek stream throughput, GPU/system, concurrency/soak, human score ve
    llama.cpp karşılaştırması mevcut değil.
13. İlk baseline komutu yukarıdaki dört-model Ollama komutudur; sonuç exploratory'dir.
14. Henüz hiçbir model. Fake koşudan production adayı çıkarılamaz; gerçek Ollama baseline
    tamamlanmadı.
15. Case başına üç tekrar percentile ve promotion kararı için yetersizdir; heterojen case
    latency'lerini toplamak model içi genel görünüm sağlar ama case-specific varyansı
    çözmez. Confidence bu nedenle case başına 30 tekrar altındaysa `exploratory` kalır.
