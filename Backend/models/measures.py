from datetime import date, timezone
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    AwareDatetime,
    StrictFloat,
    Field,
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
    voltage_v: StrictFloat = Field(ge=0)
    current_a: StrictFloat = Field(ge=0)

    @field_validator("time")
    @classmethod
    def normalize_timestamp(cls, value):
        utc = value.astimezone(timezone.utc)
        return utc.replace(microsecond=utc.microsecond // 1000 * 1000)

    @model_validator(mode="after")
    def validate_day(self):
        if self.day != self.time.date():
            raise ValueError(
                "Partition day must match the UTC measurement date"
            )

        return self