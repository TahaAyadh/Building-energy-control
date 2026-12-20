from collections.abc import Iterator
from datetime import date, datetime, timedelta, timezone

from models.measures import Measure

from DAL.measure_DO import Measure_DO
from DAL.sensor_DO import Sensor_DO
from DAL.Graphs.sensor_graph import Sensor_Graph

from services.service_base import (
    require_entity,
    ConflictError
)


class MeasureService:

    def __init__(
        self,
        measure_do: Measure_DO,
        sensor_do: Sensor_DO,
        sensor_graph: Sensor_Graph,
        *,
        max_interval: timedelta = timedelta(days=31)
    ):
        if max_interval <= timedelta(0):
            raise ValueError("Maximum interval must be positive")
        self.max_interval = max_interval
        self.measure_do = measure_do
        self.sensor_do = sensor_do
        self.sensor_graph = sensor_graph

    def store_measurement(
        self,
        mqtt_prefix: str,
        measure: Measure
    ) -> None:

        sensor = require_entity(
            self.sensor_do.find_by_mqtt_prefix(mqtt_prefix),
            "Unknown MQTT prefix"
        )

        if sensor.id != measure.sensor_id:
            raise ConflictError(
                "Measurement sensor ID does not match MQTT prefix"
            )

        if not sensor.status:
            raise ConflictError("Sensor is offline")

        require_entity(
            self.sensor_graph.find_assigned_device(sensor.id),
            "Sensor is not assigned to a device"
        )

        validated = Measure.model_validate(
            measure.model_dump()
        )

        self.measure_do.insert(validated)

    def get_by_day(
        self, sensor_id: str, day: date
    ) -> list[Measure]:

        require_entity(
            self.sensor_do.find_by_id(sensor_id),
            "Sensor does not exist"
        )

        return self.measure_do.find_by_day(
            sensor_id,
            day
        )

    def get_latest(
        self, sensor_id: str, day: date
    ) -> Measure | None:

        require_entity(
            self.sensor_do.find_by_id(sensor_id),
            "Sensor does not exist"
        )

        return self.measure_do.find_latest(
            sensor_id,
            day
        )

    def get_between(
        self,
        sensor_id: str,
        start: datetime,
        end: datetime
    ) -> list[Measure]:

        return list(self.iter_between(sensor_id, start, end))

    def iter_between(
        self,
        sensor_id: str,
        start: datetime,
        end: datetime
    ) -> Iterator[Measure]:

        require_entity(
            self.sensor_do.find_by_id(sensor_id),
            "Sensor does not exist"
        )

        if (
            start.utcoffset() is None
            or end.utcoffset() is None
        ):
            raise ValueError(
                "Timestamps must contain timezone information"
            )

        start = start.astimezone(timezone.utc)
        end = end.astimezone(timezone.utc)

        if start >= end:
            raise ValueError("Invalid time interval")

        if end - start > self.max_interval:
            raise ValueError("Measurement interval exceeds configured maximum")

        # Round both bounds up to preserve [start, end) for stored milliseconds.
        start += timedelta(microseconds=-start.microsecond % 1000)
        end += timedelta(microseconds=-end.microsecond % 1000)
        if start == end:
            return

        day = (end - timedelta(microseconds=1)).date()

        while day >= start.date():

            partition_start = datetime.combine(
                day,
                datetime.min.time(),
                tzinfo=timezone.utc
            )

            partition_end = (
                partition_start + timedelta(days=1)
            )

            yield from self.measure_do.iter_between(
                sensor_id,
                day,
                max(start, partition_start),
                min(end, partition_end)
            )

            if day == start.date():
                break
            day -= timedelta(days=1)
