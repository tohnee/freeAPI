import pytest
from sqlalchemy.ext.asyncio import AsyncSession
from app.scanner.engine import ScanResult, scan_provider_endpoint, scan_all_providers
from app.services.provider_registry import create_provider
from app.models.model_entry import ModelEntry


@pytest.mark.asyncio
class TestScannerEngine:
    async def test_scan_nonexistent_provider(self, db_session: AsyncSession):
        result = await scan_provider_endpoint(db_session, 9999)
        assert isinstance(result, ScanResult)
        assert result.valid is False
        assert result.error == "Provider not found"
        assert result.detected_models == []

    async def test_scan_endpoint_no_models_probed(self, db_session: AsyncSession):
        provider = await create_provider(db_session, {
            "name": "Invalid",
            "base_url": "https://nonexistent.example.com",
        })
        result = await scan_provider_endpoint(db_session, provider.id)
        assert result.valid is False

        await db_session.refresh(provider)
        assert provider.status == "failed"

    async def test_scan_all_providers_empty(self, db_session: AsyncSession):
        results = await scan_all_providers(db_session)
        assert results == []

    async def test_scan_all_providers_with_data(self, db_session: AsyncSession):
        p1 = await create_provider(db_session, {
            "name": "Invalid", "base_url": "https://invalid.example.com",
        })
        p2 = await create_provider(db_session, {
            "name": "Also Invalid", "base_url": "https://also-invalid.example.com",
        })
        results = await scan_all_providers(db_session)
        assert len(results) == 2
        assert all(r.valid is False for r in results)

    async def test_scan_marks_provider_failed_on_error(self, db_session: AsyncSession):
        provider = await create_provider(db_session, {
            "name": "Fail", "base_url": "https://fail.example.com",
        })
        result = await scan_provider_endpoint(db_session, provider.id)
        assert result.valid is False

        await db_session.refresh(provider)
        assert provider.status == "failed"

    async def test_scan_returns_scanresult_type(self):
        result = ScanResult(provider_id=1, valid=True, latency_ms=100.0, detected_models=["gpt-4"])
        assert result.provider_id == 1
        assert result.valid is True
        assert result.latency_ms == 100.0
        assert result.detected_models == ["gpt-4"]
