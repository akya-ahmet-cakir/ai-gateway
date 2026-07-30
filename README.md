# AyMON AI Gateway

AyMON kullanıcılarının doğal dil isteklerini, yerel LLM ve MCP araçlarıyla kontrollü
şekilde çalıştırmak için FastAPI tabanlı bir gateway. Bu depo Faz 1 PoC'sidir:
read-only `get_alarms` aracı, LangGraph akışı ve SSE cevapları içerir.

## Hızlı başlangıç

Python 3.12+ ve [uv](https://docs.astral.sh/uv/) kurulduktan sonra:

```powershell
Copy-Item .env.example .env
uv sync --all-groups
uv run uvicorn aymon_ai.main:app --reload
```

Varsayılan ayarlar fake LLM ve fake MCP kullanır; başka bir servise ihtiyaç duymaz.
Ardından `http://127.0.0.1:8000/docs` adresinden `POST /api/v1/runs` çağrısı yapılır.
`stream_url` ile dönen SSE endpoint'i cevabı yayınlar.

## Örnek istek

```json
{
  "conversation_id": "demo-conversation",
  "message": {"content": "Son 10 aktif alarmı getir."},
  "preferences": {"locale": "tr-TR", "timezone": "Europe/Istanbul", "stream": true}
}
```

## Canlı bağlantılar

`.env` içindeki `LLM_MODE=ollama` ve `MCP_MODE=streamable_http` ayarları canlı
adapter'ları etkinleştirir. MCP endpoint/kimlik ayrıntıları MCP sunucusu
sözleşmesi doğrulandığında contract testine eklenmelidir. Bu PoC kimliksizdir;
JWT alanları production entegrasyonu için ayrılmıştır ve henüz doğrulama yapmaz.

## Kalite komutları

```powershell
uv run pytest
uv run ruff check .
uv run mypy src
uv run bandit -q -r src
```

`uv.lock`, bağımlılıklar ilk kez çözülünce `uv lock` ile üretilmeli ve commit edilmelidir.

## LLM benchmark platformu

Ana model karşılaştırması, sanitize edilmiş ve doğru pagination uygulayan `alarms-v1`
fixture'ı üzerinde agent seviyesinde çalışır. Üretim API'si istemciden model adı kabul etmez;
model matrisi yalnız benchmark CLI tarafından oluşturulur.

Dataset doğrulama:

```powershell
uv run python -m aymon_ai.benchmark validate-dataset `
  --dataset tests/evaluation/alarm_queries_v1.jsonl
```

İki fake modelle hızlı, deterministik smoke benchmark:

```powershell
uv run python -m aymon_ai.benchmark run `
  --models fake-a,fake-b `
  --provider fake `
  --dataset tests/evaluation/alarm_queries_v1.jsonl `
  --mode fixture `
  --execution agent `
  --repeat 1 `
  --warmup-runs 1 `
  --summary-mode deterministic
```

İlk dört-model Ollama baseline:

```powershell
uv run python -m aymon_ai.benchmark run `
  --models llama3.1:8b,mistral-small3.2:latest,gpt-oss:20b,qwen3.5:9b `
  --provider ollama `
  --dataset tests/evaluation/alarm_queries_v1.jsonl `
  --mode fixture `
  --execution agent `
  --repeat 3 `
  --warmup-runs 1 `
  --summary-mode llm
```

Çıktı klasörü varsayılan olarak `reports/bench-YYYYMMDD-HHMMSS` altında oluşturulur.
`results.jsonl` her case sonrasında flush edilir; `results.csv`, `summary.md`,
`comparison.html`, `manifest.json`, failure/tool-call dosyaları ve insan değerlendirme
şablonu koşu sonunda üretilir. `--resume reports/<benchmark>` tamamlanmamış matrisi
sürdürür. Filtreler için `--case`, `--category`, `--tag` ve `--model` kullanılabilir.

Baseline karşılaştırması:

```powershell
uv run python -m aymon_ai.benchmark report `
  --input reports/current/results.jsonl `
  --baseline reports/baselines/approved/results.jsonl
```

Warm-up kayıtları `is_warmup=true` taşır ve latency percentile havuzuna girmez. Hatalı
run'lar da percentile havuzundan çıkarılır, ancak failure istatistiklerinde korunur. Otuzdan
az başarılı örnek `exploratory` işaretlenir. Gerçek token streaming henüz bulunmadığı için
TTFT tahmin edilmez ve `null` kalır; gateway E2E seçeneği tamamlanmış gibi gösterilmez.
