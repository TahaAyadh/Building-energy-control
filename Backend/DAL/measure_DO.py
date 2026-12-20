from collections.abc import Iterator
from datetime import date, datetime, timezone
from cassandra.cluster import Session
from models.measures import Measure


class Measure_DO:

    def __init__(self, session: Session):
        self.session = session

        self.insert_query = session.prepare("""
            INSERT INTO measurements_by_sensor_day (
                sensor_id, day, time, measure_id,
                power_w, voltage_v, current_a
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """)

        self.find_by_day_query = session.prepare("""
            SELECT * FROM measurements_by_sensor_day
            WHERE sensor_id = ? AND day = ?
        """)

        self.find_latest_query = session.prepare("""
            SELECT * FROM measurements_by_sensor_day
            WHERE sensor_id = ? AND day = ?
            LIMIT 1
        """)

        self.find_between_query = session.prepare("""
            SELECT * FROM measurements_by_sensor_day
            WHERE sensor_id = ? AND day = ?
            AND time >= ? AND time < ?
        """)

    def insert(self, measure: Measure) -> None:
        self.session.execute(
            self.insert_query,
            (
                measure.sensor_id,
                measure.day,
                measure.time,
                measure.measure_id,
                measure.power_w,
                measure.voltage_v,
                measure.current_a
            )
        )

    def find_by_day(
        self, sensor_id: str, day: date
    ) -> list[Measure]:

        rows = self.session.execute(
            self.find_by_day_query,
            (sensor_id, day)
        )

        return [self._to_model(row) for row in rows]

    def find_latest(
        self, sensor_id: str, day: date
    ) -> Measure | None:

        row = self.session.execute(
            self.find_latest_query,
            (sensor_id, day)
        ).one()

        if row is None:
            return None

        return self._to_model(row)

    def find_between(
        self,
        sensor_id: str,
        day: date,
        start: datetime,
        end: datetime
    ) -> list[Measure]:

        return list(self.iter_between(sensor_id, day, start, end))

    def iter_between(
        self,
        sensor_id: str,
        day: date,
        start: datetime,
        end: datetime
    ) -> Iterator[Measure]:

        rows = self.session.execute(
            self.find_between_query,
            (sensor_id, day, start, end)
        )

        for row in rows:
            yield self._to_model(row)

    @staticmethod
    def _to_model(row) -> Measure:
        return Measure(
            sensor_id=row.sensor_id,
            day=row.day.date(),
            time=row.time.replace(tzinfo=timezone.utc),
            measure_id=row.measure_id,
            power_w=row.power_w,
            voltage_v=row.voltage_v,
            current_a=row.current_a
        )