from app.core.enums import EHealthStatus
from app.core.schemes.base import AppBaseModel


class HealthResponseSchema(AppBaseModel):
    """Состояние сервиса."""

    status: EHealthStatus
    version: str
