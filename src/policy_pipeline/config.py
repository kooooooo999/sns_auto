from pydantic import BaseModel, ConfigDict


class Settings(BaseModel):
    """Runtime settings passed explicitly at the composition root."""

    model_config = ConfigDict(frozen=True)

    database_url: str

