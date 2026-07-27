from aymon_ai.domain.models import AlarmRow


class FakeMcpClient:
    """MCP sunucusu hazır olana kadar contract-shape sağlayan deterministic fake."""

    _alarms = [
        AlarmRow(
            id="alarm-001",
            timestamp="2026-07-24T10:00:00+03:00",
            priority="critical",
            description="UPS-A akü sıcaklığı yüksek.",
            acknowledged=False,
            site_id="site-01",
        ),
        AlarmRow(
            id="alarm-002",
            timestamp="2026-07-24T09:50:00+03:00",
            priority="high",
            description="Soğutma ünitesi eşik üzerinde.",
            acknowledged=False,
            site_id="site-01",
        ),
        AlarmRow(
            id="alarm-003",
            timestamp="2026-07-24T09:20:00+03:00",
            priority="medium",
            description="Jeneratör yakıt seviyesi kontrol edilmeli.",
            acknowledged=True,
            site_id="site-02",
        ),
    ]

    async def get_alarms(self, *, offset: int, limit: int) -> list[AlarmRow]:
        repeated = (self._alarms * ((offset + limit + len(self._alarms) - 1) // len(self._alarms)))[
            offset : offset + limit
        ]
        return [row.model_copy() for row in repeated]
