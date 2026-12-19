from pydantic import Field
from models.base import base, Grade


class Device(base):
    name: str
    status: bool
    rated_power_w: int | float = Field(ge=0)
    grade: Grade
    policy_status: bool