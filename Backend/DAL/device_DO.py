from pymongo.database import Database
from models.device import Device
from models.base import Grade
from DAL.base_DO import base_DO


class Device_DO(base_DO[Device]):

    def __init__(self, database: Database):
        super().__init__(
            database,
            "devices",
            Device
        )

    def find_by_grade(self, grade: Grade) -> list[Device]:
        documents = self.collection.find({
            "grade": grade
        })

        return [
            Device.model_validate(document)
            for document in documents
        ]

    def update_status(
        self, device_id: str, status: bool
    ) -> bool:

        result = self.collection.update_one(
            {"_id": device_id},
            {"$set": {"status": status}}
        )

        return result.matched_count == 1

    def update_policy_status(
        self, device_id: str, policy_status: bool
    ) -> bool:

        result = self.collection.update_one(
            {"_id": device_id},
            {"$set": {"policy_status": policy_status}}
        )

        return result.matched_count == 1
    def update_configuration(self, device: Device) -> bool:

        result = self.collection.update_one(
            {"_id": device.id},
            {
                "$set": {
                    "name": device.name,
                    "rated_power_w": device.rated_power_w,
                    "grade": device.grade
                }
            }
        )
        return result.matched_count == 1