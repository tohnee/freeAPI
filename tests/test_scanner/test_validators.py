import pytest
from app.scanner.validators import validate_provider_endpoint


@pytest.mark.asyncio
async def test_validate_invalid_url():
    result = await validate_provider_endpoint("https://nonexistent-provider.example.com")
    assert result["valid"] is False
    assert "error" in result
