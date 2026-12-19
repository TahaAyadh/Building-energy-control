from pymongo.database import Database
from models.building import Building
from DAL.base_DO import base_DO


class Building_DO(base_DO[Building]):

    def __init__(self, database: Database):
        super().__init__(
            database,
            "buildings",
            Building
        )