from pymongo.database import Database
from models.sensor import Sensor


class Sensor_DO:

    def __init__(self, database: Database):
        self.collection = database["sensors"]

    def insert(self, sensor: Sensor) -> str:
        self.collection.insert_one(sensor.to_document())
        return sensor.id

    def find_by_id(self, sensor_id: str) -> Sensor | None:
        document = self.collection.find_one({"_id": sensor_id})

        if document is None:
            return None

        return Sensor.model_validate(document)

    def find_by_mqtt_prefix(self, mqtt_prefix: str) -> Sensor | None:
        document = self.collection.find_one({
            "mqtt_prefix": mqtt_prefix
        })

        if document is None:
            return None

        return Sensor.model_validate(document)

    def find_all(self) -> list[Sensor]:
        return [
            Sensor.model_validate(document)
            for document in self.collection.find()
        ]

    def update_status(self, sensor_id: str, status: bool) -> bool:
        result = self.collection.update_one(
            {"_id": sensor_id},
            {"$set": {"status": status}}
        )

        return result.matched_count == 1