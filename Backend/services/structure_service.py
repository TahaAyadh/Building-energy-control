from models.building import Building
from models.floor import Floor
from models.room import Room
from models.device import Device

from DAL.building_DO import Building_DO
from DAL.floor_DO import Floor_DO
from DAL.room_DO import Room_DO
from DAL.device_DO import Device_DO
from DAL.control_DO import Control_DO
from DAL.Graphs.structure_graph import Structure_Graph

from services.service_base import (
    require_entity,
    ensure_registered,
    register_graph,
    retrieve_entities
)


class StructureService:

    def __init__(
        self,
        building_do: Building_DO,
        floor_do: Floor_DO,
        room_do: Room_DO,
        device_do: Device_DO,
        control_do: Control_DO,
        structure_graph: Structure_Graph
    ):
        self.building_do = building_do
        self.floor_do = floor_do
        self.room_do = room_do
        self.device_do = device_do
        self.control_do = control_do
        self.structure_graph = structure_graph

    def register_building(
        self, building: Building
    ) -> Building:

        building = ensure_registered(
            self.building_do,
            building
        )

        register_graph(
            building,
            lambda: self.structure_graph.create_building_node(
                building.id
            )
        )

        return building

    def register_floor(
        self, floor: Floor, building_id: str
    ) -> Floor:

        require_entity(
            self.building_do.find_by_id(building_id),
            "Building does not exist"
        )

        floor = ensure_registered(
            self.floor_do,
            floor
        )

        register_graph(
            floor,
            lambda: self.structure_graph.create_floor_node(
                floor.id
            ),
            lambda: self.structure_graph.link_floor_to_building(
                floor.id,
                building_id
            ),
            parent_id=building_id
        )

        return floor

    def register_room(
        self, room: Room, floor_id: str
    ) -> Room:

        require_entity(
            self.floor_do.find_by_id(floor_id),
            "Floor does not exist"
        )

        room = ensure_registered(
            self.room_do,
            room
        )

        register_graph(
            room,
            lambda: self.structure_graph.create_room_node(
                room.id
            ),
            lambda: self.structure_graph.link_room_to_floor(
                room.id,
                floor_id
            ),
            parent_id=floor_id
        )

        return room

    def register_device(
        self, device: Device, room_id: str
    ) -> Device:

        require_entity(
            self.room_do.find_by_id(room_id),
            "Room does not exist"
        )

        if device.policy_status:
            require_entity(
                self.control_do.find_by_grade(device.grade),
                "No control policy exists for this grade"
            )

        device = ensure_registered(
            self.device_do,
            device
        )

        register_graph(
            device,
            lambda: self.structure_graph.create_device_node(
                device.id
            ),
            lambda: self.structure_graph.link_device_to_room(
                device.id,
                room_id
            ),
            parent_id=room_id
        )

        return device

    def get_buildings(self) -> list[Building]:

        ids = self.structure_graph.find_buildings()

        return retrieve_entities(
            self.building_do,
            ids
        )

    def get_floors(
        self, building_id: str
    ) -> list[Floor]:

        require_entity(
            self.building_do.find_by_id(building_id),
            "Building does not exist"
        )

        ids = self.structure_graph.find_floors(building_id)

        return retrieve_entities(
            self.floor_do,
            ids
        )

    def get_rooms(
        self, floor_id: str
    ) -> list[Room]:

        require_entity(
            self.floor_do.find_by_id(floor_id),
            "Floor does not exist"
        )

        ids = self.structure_graph.find_rooms(floor_id)

        return retrieve_entities(
            self.room_do,
            ids
        )

    def get_devices(
        self, room_id: str
    ) -> list[Device]:

        require_entity(
            self.room_do.find_by_id(room_id),
            "Room does not exist"
        )

        ids = self.structure_graph.find_devices(room_id)

        return retrieve_entities(
            self.device_do,
            ids
        )
