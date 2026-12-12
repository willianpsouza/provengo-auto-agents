import pytest

from provengo.providers.base import (
    BaseProvider,
    BillingMode,
    HealthStatus,
    ModelInfo,
    ProviderKind,
)
from provengo.providers.gateway import ProviderGateway
from provengo.settings import Settings


class _FakePaid(BaseProvider):
    id = "fake-paid"
    kind = ProviderKind.MODEL
    billing_mode = BillingMode.API_BILLED

    async def health(self) -> HealthStatus:
        return HealthStatus(healthy=True)

    async def list_models(self) -> list[ModelInfo]:
        return []


def test_paid_api_blocked_by_default():
    gw = ProviderGateway(Settings(ALLOW_PAID_API=False))
    gw.register(_FakePaid())
    with pytest.raises(PermissionError):
        gw.assert_external_allowed("fake-paid")


def test_paid_api_allowed_when_authorized():
    gw = ProviderGateway(Settings(ALLOW_PAID_API=True))
    gw.register(_FakePaid())
    gw.assert_external_allowed("fake-paid")  # no raise
