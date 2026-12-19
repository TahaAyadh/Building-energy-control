from pydantic import Field
from models.base import base


class Building(base):
    address: str 