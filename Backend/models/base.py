from typing import Literal
from pydantic import BaseModel, ConfigDict, Field


Grade = Literal["A", "B", "C", "D", "E"]


class base(BaseModel):

    model_config = ConfigDict(
        strict=True,
        validate_by_name=True,
        validate_by_alias=True,
        allow_inf_nan=False
    )

    id: str = Field(alias="_id")

    def to_document(self) -> dict:
        return self.model_dump(
            by_alias=True,
            exclude_unset=True
        )