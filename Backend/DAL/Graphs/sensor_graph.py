from neo4j import Driver


class Sensor_Graph:

    def __init__(self, driver: Driver, database: str):
        self.driver = driver
        self.database = database

    def _execute(self, query: str, **parameters):
        records, _, _ = self.driver.execute_query(
            query,
            database_=self.database,
            **parameters
        )

        return records

    def create_sensor_node(self, sensor_id: str) -> str:
        records = self._execute("""
            MERGE (s:Sensor {id: $sensor_id})
            RETURN s.id AS sensor_id
        """, sensor_id=sensor_id)

        return records[0]["sensor_id"]

    def find_assigned_device(
        self, sensor_id: str
    ) -> str | None:

        records = self._execute("""
            MATCH (s:Sensor {id: $sensor_id})
                  -[:MONITORS]->(d:Device)
            RETURN d.id AS device_id
        """, sensor_id=sensor_id)

        if not records:
            return None

        if len(records) > 1:
            raise RuntimeError(
                "Sensor is assigned to multiple devices"
            )

        return records[0]["device_id"]

    def find_assigned_sensor(
        self, device_id: str
    ) -> str | None:

        records = self._execute("""
            MATCH (s:Sensor)-[:MONITORS]->
                  (d:Device {id: $device_id})
            RETURN s.id AS sensor_id
        """, device_id=device_id)

        if not records:
            return None

        if len(records) > 1:
            raise RuntimeError(
                "Device is monitored by multiple sensors"
            )

        return records[0]["sensor_id"]

    def assign(
        self, sensor_id: str, device_id: str
    ) -> bool:

        records = self._execute("""
            MATCH (s:Sensor {id: $sensor_id})
            MATCH (d:Device {id: $device_id})

            SET s._assignment_lock = true
            REMOVE s._assignment_lock

            SET d._assignment_lock = true
            REMOVE d._assignment_lock

            WITH s, d

            WHERE NOT EXISTS {
                MATCH (s)-[:MONITORS]->(other:Device)
                WHERE other <> d
            }
            AND NOT EXISTS {
                MATCH (other:Sensor)-[:MONITORS]->(d)
                WHERE other <> s
            }

            MERGE (s)-[:MONITORS]->(d)
            RETURN d.id AS device_id
        """, sensor_id=sensor_id, device_id=device_id)

        return bool(records)

    def unassign(
        self, sensor_id: str, device_id: str
    ) -> bool:

        records = self._execute("""
            MATCH (s:Sensor {id: $sensor_id})
            MATCH (d:Device {id: $device_id})

            SET s._assignment_lock = true
            REMOVE s._assignment_lock

            SET d._assignment_lock = true
            REMOVE d._assignment_lock

            WITH s, d

            MATCH (s)-[r:MONITORS]->(d)
            DELETE r

            RETURN count(*) AS deleted
        """, sensor_id=sensor_id, device_id=device_id)

        return bool(records and records[0]["deleted"] > 0)