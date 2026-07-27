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
