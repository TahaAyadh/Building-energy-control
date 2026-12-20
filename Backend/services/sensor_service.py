from models.sensor import Sensor

from DAL.sensor_DO import Sensor_DO
from DAL.device_DO import Device_DO
from DAL.Graphs.sensor_graph import Sensor_Graph

from services.service_base import (
    require_entity,
    ensure_registered,
    register_graph,
    ConflictError,
    ConsistencyError
)


class SensorService:

    def __init__(
        self,
        sensor_do: Sensor_DO,
        device_do: Device_DO,
        sensor_graph: Sensor_Graph
    ):
        self.sensor_do = sensor_do
        self.device_do = device_do
        self.sensor_graph = sensor_graph

    def register_sensor(
        self, sensor: Sensor
    ) -> Sensor:

        sensor = ensure_registered(
            self.sensor_do,
            sensor
        )

        register_graph(
            sensor,
            lambda: self.sensor_graph.create_sensor_node(
                sensor.id
            )
        )

        return sensor

    def get_sensors(self) -> list[Sensor]:
        return self.sensor_do.find_all()

    def get_sensor(self, sensor_id: str) -> Sensor:

        return require_entity(
            self.sensor_do.find_by_id(sensor_id),
            "Sensor does not exist"
        )

    def identify_sensor(self, mqtt_prefix: str) -> Sensor:

        return require_entity(
            self.sensor_do.find_by_mqtt_prefix(mqtt_prefix),
            "Unknown MQTT prefix"
        )

    def pair_sensor(
        self,
        mqtt_prefix: str,
        device_id: str
    ) -> bool:

        sensor = self.identify_sensor(mqtt_prefix)

        require_entity(
            self.device_do.find_by_id(device_id),
            "Device does not exist"
        )

        if not sensor.status:
            raise ConflictError("Sensor is offline")

        current_device = (
            self.sensor_graph.find_assigned_device(sensor.id)
        )

        if current_device is not None:
            if current_device != device_id:
                raise ConflictError(
                    "Sensor is already assigned to another device"
                )

        assigned = self.sensor_graph.assign(
            sensor.id,
            device_id
        )

        if not assigned:
            raise ConflictError(
                "Assignment rejected by the graph"
            )

        return True

    def unpair_sensor(self, mqtt_prefix: str) -> bool:

        sensor = self.identify_sensor(mqtt_prefix)

        device_id = self.sensor_graph.find_assigned_device(
            sensor.id
        )

        if device_id is None:
            return False

        return self.sensor_graph.unassign(
            sensor.id,
            device_id
        )

    def update_connectivity(
        self, mqtt_prefix: str, status: bool
    ) -> bool:

        if type(status) is not bool:
            raise ValueError("Status must be a boolean")

        sensor = self.identify_sensor(mqtt_prefix)

        updated = self.sensor_do.update_status(
            sensor.id,
            status
        )

        if not updated:
            raise ConsistencyError(
                "Sensor connectivity could not be updated"
            )

        return True
