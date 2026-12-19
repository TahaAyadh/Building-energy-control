from datetime import date, timezone
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    AwareDatetime,
    StrictFloat,
    field_validator,
    model_validator
)


class Measure(BaseModel):
    model_config = ConfigDict(
        allow_inf_nan=False
    )

    sensor_id: str
    day: date
    time: AwareDatetime
    measure_id: UUID
    power_w: StrictFloat
    voltage_v: StrictFloat
    current_a: StrictFloat

    @field_validator("time")
    @classmethod
    def normalize_timestamp(cls, value):
        return value.astimezone(timezone.utc)

    @model_validator(mode="after")
    def validate_day(self):
        if self.day != self.time.date():
            raise ValueError(
                "Partition day must match the UTC measurement date"
            )

        return self