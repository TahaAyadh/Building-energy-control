from pymongo.database import Database
from models.room import Room
from DAL.base_DO import base_DO


class Room_DO(base_DO[Room]):

    def __init__(self, database: Database):
        super().__init__(
            database,
            "rooms",
            Room
        )