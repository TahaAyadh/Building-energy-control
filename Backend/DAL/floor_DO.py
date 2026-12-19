from pymongo.database import Database
from models.floor import Floor
from DAL.base_DO import base_DO


class Floor_DO(base_DO[Floor]):

    def __init__(self, database: Database):
        super().__init__(
            database,
            "floors",
            Floor
        )