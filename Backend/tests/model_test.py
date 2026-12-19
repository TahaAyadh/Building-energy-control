from datetime import date, datetime, timezone
from uuid import uuid4

import pytest
from pydantic import ValidationError

from models.sensor import Sensor
from models.measures import Measurement


def test_valid_sensor():
    sensor = Sensor(
        id="S001",
        ip_address=None,
        status=False,
        mqtt_prefix="S001"
    )

    assert sensor.id == "S001"
    assert sensor.to_document()["_id"] == "S001"
    assert "mac_address" not in sensor.to_document()


def test_invalid_sensor_status():
    with pytest.raises(ValidationError):
        Sensor(
            id="S001",
            ip_address=None,
            status="ONLINE"
        )


def test_valid_measurement():
    measurement = Measurement(
        sensor_id="S001",
        day=date(2026, 12, 19),
        time=datetime(
            2026, 12, 19, 10, 0,
            tzinfo=timezone.utc
        ),
        measure_id=uuid4(),
        power_w=75.0,
        voltage_v=230.0,
        current_a=0.33
    )

    assert measurement.power_w == 75.0
    assert measurement.sensor_id == "S001"


def test_invalid_measurement_day():
    with pytest.raises(ValidationError):
        Measurement(
            sensor_id="S001",
            day=date(2026, 12, 18),
            time=datetime(
                2026, 12, 19, 10, 0,
                tzinfo=timezone.utc
            ),
            measure_id=uuid4(),
            power_w=75.0,
            voltage_v=230.0,
            current_a=0.33
        )