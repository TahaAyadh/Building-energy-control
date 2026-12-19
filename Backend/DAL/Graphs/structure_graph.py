from neo4j import Driver


class Structure_Graph:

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

    def create_building_node(self, building_id: str) -> str:
        records = self._execute("""
            MERGE (b:Building {id: $building_id})
            RETURN b.id AS building_id
        """, building_id=building_id)

        return records[0]["building_id"]

    def create_floor_node(self, floor_id: str) -> str:
        records = self._execute("""
            MERGE (f:Floor {id: $floor_id})
            RETURN f.id AS floor_id
        """, floor_id=floor_id)

        return records[0]["floor_id"]

    def create_room_node(self, room_id: str) -> str:
        records = self._execute("""
            MERGE (r:Room {id: $room_id})
            RETURN r.id AS room_id
        """, room_id=room_id)

        return records[0]["room_id"]

    def create_device_node(self, device_id: str) -> str:
        records = self._execute("""
            MERGE (d:Device {id: $device_id})
            RETURN d.id AS device_id
        """, device_id=device_id)

        return records[0]["device_id"]

    def link_floor_to_building(
        self, floor_id: str, building_id: str
    ) -> bool:

        records = self._execute("""
            MATCH (b:Building {id: $building_id})
            MATCH (f:Floor {id: $floor_id})

            SET f._topology_lock = true
            REMOVE f._topology_lock

            WITH b, f

            WHERE NOT EXISTS {
                MATCH (other)-[:CONTAINS]->(f)
                WHERE other <> b
            }

            MERGE (b)-[:CONTAINS]->(f)
            RETURN f.id AS floor_id
        """, building_id=building_id, floor_id=floor_id)

        return bool(records)

    def link_room_to_floor(
        self, room_id: str, floor_id: str
    ) -> bool:

        records = self._execute("""
            MATCH (f:Floor {id: $floor_id})
            MATCH (r:Room {id: $room_id})

            SET r._topology_lock = true
            REMOVE r._topology_lock

            WITH f, r

            WHERE NOT EXISTS {
                MATCH (other)-[:CONTAINS]->(r)
                WHERE other <> f
            }

            MERGE (f)-[:CONTAINS]->(r)
            RETURN r.id AS room_id
        """, floor_id=floor_id, room_id=room_id)

        return bool(records)

    def link_device_to_room(
        self, device_id: str, room_id: str
    ) -> bool:

        records = self._execute("""
            MATCH (r:Room {id: $room_id})
            MATCH (d:Device {id: $device_id})

            SET d._topology_lock = true
            REMOVE d._topology_lock

            WITH r, d

            WHERE NOT EXISTS {
                MATCH (other)-[:CONTAINS]->(d)
                WHERE other <> r
            }

            MERGE (r)-[:CONTAINS]->(d)
            RETURN d.id AS device_id
        """, room_id=room_id, device_id=device_id)

        return bool(records)

    def find_buildings(self) -> list[str]:
        records = self._execute("""
            MATCH (b:Building)
            RETURN b.id AS building_id
        """)

        return [
            record["building_id"]
            for record in records
        ]

    def find_floors(self, building_id: str) -> list[str]:
        records = self._execute("""
            MATCH (b:Building {id: $building_id})
                  -[:CONTAINS]->(f:Floor)
            RETURN f.id AS floor_id
        """, building_id=building_id)

        return [
            record["floor_id"]
            for record in records
        ]

    def find_rooms(self, floor_id: str) -> list[str]:
        records = self._execute("""
            MATCH (f:Floor {id: $floor_id})
                  -[:CONTAINS]->(r:Room)
            RETURN r.id AS room_id
        """, floor_id=floor_id)

        return [
            record["room_id"]
            for record in records
        ]

    def find_devices(self, room_id: str) -> list[str]:
        records = self._execute("""
            MATCH (r:Room {id: $room_id})
                  -[:CONTAINS]->(d:Device)
            RETURN d.id AS device_id
        """, room_id=room_id)

        return [
            record["device_id"]
            for record in records
        ]

    def find_sensor_location(
        self, sensor_id: str
    ) -> dict | None:

        records = self._execute("""
            MATCH (b:Building)-[:CONTAINS]->(f:Floor)
                  -[:CONTAINS]->(r:Room)
                  -[:CONTAINS]->(d:Device)
                  <-[:MONITORS]-(s:Sensor {id: $sensor_id})

            RETURN b.id AS building_id,
                   f.id AS floor_id,
                   r.id AS room_id,
                   d.id AS device_id,
                   s.id AS sensor_id
        """, sensor_id=sensor_id)

        if not records:
            return None

        if len(records) > 1:
            raise RuntimeError("Invalid sensor topology")

        return dict(records[0])