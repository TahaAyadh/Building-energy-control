from pydantic import BaseModel, ConfigDict, Field, field_validator


class Sensor(BaseModel):
    model_config = ConfigDict(
        strict=True,
        validate_by_name=True,
        validate_by_alias=True
    )

    id: str = Field(alias="_id")
    ip_address: str | None
    status: bool
    mac_address: str | None = None
    mqtt_prefix: str | None = None

    @field_validator("mac_address", "mqtt_prefix")
    @classmethod
    def validate_optional_fields(cls, value):
        if value is None:
            raise ValueError("Optional field cannot be explicitly null")
        return value

    def to_document(self) -> dict:
        return self.model_dump(
            by_alias=True,
            exclude_unset=True
        )