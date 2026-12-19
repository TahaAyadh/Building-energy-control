from pymongo.database import Database
from models.control import Control
from DAL.base_DO import base_DO


class Control_DO(base_DO[Control]):

    def __init__(self, database: Database):
        super().__init__(
            database,
            "control_policies",
            Control
        )

    def find_by_grade(self, grade: str) -> Control | None:

        document = self.collection.find_one({
            "grade": grade
        })

        if document is None:
            return None

        return Control.model_validate(document)