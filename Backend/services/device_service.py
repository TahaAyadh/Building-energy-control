from dataclasses import dataclass

from models.device import Device
from services.control_service import ControlService

from DAL.device_DO import Device_DO
from DAL.sensor_DO import Sensor_DO
from DAL.control_DO import Control_DO
from DAL.Graphs.sensor_graph import Sensor_Graph

from services.service_base import (
    require_entity,
    ConflictError,
    ConsistencyError
)


@dataclass(frozen=True)
class PowerRequest:
    device_id: str
    sensor_id: str
    mqtt_prefix: str
    target_status: bool


class DeviceService:

    def __init__(
        self,
        device_do: Device_DO,
        sensor_do: Sensor_DO,
        control_do: Control_DO,
        sensor_graph: Sensor_Graph
    ):
        self.device_do = device_do
        self.sensor_do = sensor_do
        self.control_do = control_do
        self.sensor_graph = sensor_graph

    def get_device(self, device_id: str) -> Device:

        return require_entity(
            self.device_do.find_by_id(device_id),
            "Device does not exist"
        )

    def get_devices(self) -> list[Device]:
        return self.device_do.find_all()

    def get_devices_by_grade(
        self, grade: str
    ) -> list[Device]:

        if grade not in ("A", "B", "C", "D", "E"):
            raise ValueError("Invalid device grade")

        return self.device_do.find_by_grade(grade)

    def update_configuration(
        self,
        device_id: str,
        name: str,
        rated_power_w: int | float,
        grade: str
    ) -> Device:

        current = self.get_device(device_id)

        document = current.to_document()

        document.update({
            "name": name,
            "rated_power_w": rated_power_w,
            "grade": grade
        })

        updated = Device.model_validate(document)

        if updated.policy_status:
            require_entity(
                self.control_do.find_by_grade(updated.grade),
                "No control policy exists for this grade"
            )

        if not self.device_do.update_configuration(updated):
            raise ConsistencyError(
                "Device configuration could not be updated"
            )

        return self.get_device(device_id)

    def update_policy_status(
        self, device_id: str, status: bool
    ) -> bool:

        if type(status) is not bool:
            raise ValueError("Policy status must be a boolean")

        device = self.get_device(device_id)

        if status:
            require_entity(
                self.control_do.find_by_grade(device.grade),
                "No control policy exists for this grade"
            )

        return self.device_do.update_policy_status(
            device_id,
            status
        )

    def prepare_power_request(
        self, device_id: str, target_status: bool, *, approved: bool = False
    ) -> PowerRequest:
        """Automatic control supports POWER_OFF only."""
        if type(target_status) is not bool:
            raise ValueError("Target status must be a boolean")
        if target_status:
            raise ConflictError("Automatic power-on is unsupported")
        decision = ControlService(self.control_do, self.device_do).evaluate_action(
            device_id, "POWER_OFF", approved=approved
        )
        if decision.status != "ALLOWED":
            raise ConflictError(f"{decision.status} - {decision.reason}")
        return self.prepare_manual_power_request(device_id, target_status)

    def prepare_manual_power_request(
        self, device_id: str, target_status: bool
    ) -> PowerRequest:

        if type(target_status) is not bool:
            raise ValueError("Target status must be a boolean")

        device = self.get_device(device_id)

        sensor_id = require_entity(
            self.sensor_graph.find_assigned_sensor(device_id),
            "Device has no assigned sensor"
        )

        sensor = require_entity(
            self.sensor_do.find_by_id(sensor_id),
            "Assigned sensor does not exist"
        )

        if not sensor.status:
            raise ConflictError("Assigned sensor is offline")

        if not sensor.mqtt_prefix:
            raise ConflictError("Sensor has no MQTT prefix")

        return PowerRequest(
            device_id=device.id,
            sensor_id=sensor.id,
            mqtt_prefix=sensor.mqtt_prefix,
            target_status=target_status
        )

    def record_reported_status(
        self, mqtt_prefix: str, status: bool
    ) -> bool:

        if type(status) is not bool:
            raise ValueError("Status must be a boolean")

        sensor = require_entity(
            self.sensor_do.find_by_mqtt_prefix(mqtt_prefix),
            "Unknown sensor"
        )

        device_id = require_entity(
            self.sensor_graph.find_assigned_device(sensor.id),
            "Sensor is not assigned to a device"
        )

        self.get_device(device_id)

        return self.device_do.update_status(
            device_id,
            status
        )
