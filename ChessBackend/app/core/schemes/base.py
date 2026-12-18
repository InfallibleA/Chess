from pydantic import BaseModel, ConfigDict


class AppBaseModel(BaseModel):
    """Базовая Pydantic-схема приложения."""

    model_config = ConfigDict(use_attribute_docstrings=True)
