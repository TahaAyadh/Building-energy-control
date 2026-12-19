from pydantic import Field
from models.base import base


class Room(base):
    name: str 