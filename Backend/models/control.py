from typing import Literal
from pydantic import Field, field_validator
from models.base import base, Grade


Action = Literal[
    "ALERT",
    "REQUEST_APPROVAL",
    "CONTROLLED_SHUTDOWN",
    "POWER_OFF"
]


class Control(base):
    grade: Grade
    approval_r: bool
    allowed_actions: list[Action] = Field(min_length=1)
    auto_shutdown: bool
    deviation_threshold: int | float = Field(ge=0)

    @field_validator("allowed_actions")
    @classmethod
    def validate_unique_actions(cls, value):
        if len(value) != len(set(value)):
            raise ValueError("Allowed actions must be unique")

        return value