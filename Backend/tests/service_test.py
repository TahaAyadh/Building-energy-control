from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import Mock, call
from uuid import uuid4

import pytest

from models.building import Building
from models.floor import Floor
from models.room import Room
from models.device import Device
from models.sensor import Sensor
from models.control import Control
from models.measures import Measure

from services.structure_service import StructureService
from services.sensor_service import SensorService
from services.device_service import DeviceService
from services.measure_service import MeasureService
from services.control_service import ControlService

from services.service_base import (
    NotFoundError,
    ConflictError,
    ConsistencyError
)


@pytest.fixture
def entities():
    return SimpleNamespace(
        building=Building(
            id="BTEST",
            address="Test address"
        ),
        floor=Floor(
            id="FTEST",
            floor_number=1
        ),
        room=Room(
            id="RTEST",
            name="Test room"
        ),
        device=Device(
            id="DTEST",
            name="Test device",
            status=True,
            rated_power_w=75.0,
            grade="E",
            policy_status=True
        ),
        sensor=Sensor(
            id="STEST",
            ip_address=None,
            status=True,
            mqtt_prefix="test_sensor"
        ),
        policy=Control(
            id="CPTEST",
            grade="E",
            approval_r=True,
            allowed_actions=[
                "ALERT",
                "REQUEST_APPROVAL",
                "CONTROLLED_SHUTDOWN",
                "POWER_OFF"
            ],
            auto_shutdown=True,
            deviation_threshold=30.0
        )
    )


@pytest.fixture
def ctx():

    c = SimpleNamespace(
        building_do=Mock(),
        floor_do=Mock(),
        room_do=Mock(),
        device_do=Mock(),
        sensor_do=Mock(),
        control_do=Mock(),
        measure_do=Mock(),
        structure_graph=Mock(),
        sensor_graph=Mock()
    )

    for dal in [
        c.building_do,
        c.floor_do,
        c.room_do,
        c.device_do,
        c.sensor_do,
        c.control_do
    ]:
        dal.find_by_id.return_value = None

    c.sensor_do.find_by_mqtt_prefix.return_value = None
    c.control_do.find_by_grade.return_value = None

    c.sensor_graph.find_assigned_device.return_value = None
    c.sensor_graph.find_assigned_sensor.return_value = None

    c.structure_graph.link_floor_to_building.return_value = True
    c.structure_graph.link_room_to_floor.return_value = True
    c.structure_graph.link_device_to_room.return_value = True

    c.structure = StructureService(
        c.building_do,
        c.floor_do,
        c.room_do,
        c.device_do,
        c.control_do,
        c.structure_graph
    )

    c.sensor = SensorService(
        c.sensor_do,
        c.device_do,
        c.sensor_graph
    )

    c.device = DeviceService(
        c.device_do,
        c.sensor_do,
        c.control_do,
        c.sensor_graph
    )

    c.measurement = MeasureService(
        c.measure_do,
        c.sensor_do,
        c.sensor_graph
    )

    c.control = ControlService(
        c.control_do,
        c.device_do
    )

    return c


def make_measure(sensor_id, timestamp):

    return Measure(
        sensor_id=sensor_id,
        day=timestamp.date(),
        time=timestamp,
        measure_id=uuid4(),
        power_w=75.0,
        voltage_v=230.0,
        current_a=0.5
    )


def test_structure_registration(ctx, entities):

    assert ctx.structure.register_building(
        entities.building
    ) == entities.building

    ctx.building_do.insert.assert_called_once_with(
        entities.building
    )

    ctx.structure_graph.create_building_node.assert_called_once_with(
        entities.building.id
    )

    ctx.building_do.find_by_id.return_value = entities.building

    assert ctx.structure.register_floor(
        entities.floor,
        entities.building.id
    ) == entities.floor

    ctx.structure_graph.link_floor_to_building.assert_called_once_with(
        entities.floor.id,
        entities.building.id
    )

    ctx.floor_do.find_by_id.return_value = entities.floor

    assert ctx.structure.register_room(
        entities.room,
        entities.floor.id
    ) == entities.room

    ctx.structure_graph.link_room_to_floor.assert_called_once_with(
        entities.room.id,
        entities.floor.id
    )

    ctx.room_do.find_by_id.return_value = entities.room
    ctx.control_do.find_by_grade.return_value = entities.policy

    assert ctx.structure.register_device(
        entities.device,
        entities.room.id
    ) == entities.device

    ctx.structure_graph.link_device_to_room.assert_called_once_with(
        entities.device.id,
        entities.room.id
    )


def test_missing_parent(ctx, entities):

    with pytest.raises(NotFoundError):
        ctx.structure.register_floor(
            entities.floor,
            "NONEXISTENT"
        )

    ctx.floor_do.insert.assert_not_called()


def test_duplicate_building_conflict(ctx, entities):

    ctx.building_do.find_by_id.return_value = (
        entities.building.model_copy(
            update={"address": "Different address"}
        )
    )

    with pytest.raises(ConflictError):
        ctx.structure.register_building(
            entities.building
        )


def test_graph_registration_failure(ctx, entities):

    ctx.building_do.find_by_id.return_value = entities.building

    ctx.structure_graph.link_floor_to_building.return_value = False

    with pytest.raises(ConsistencyError):
        ctx.structure.register_floor(
            entities.floor,
            entities.building.id
        )

    ctx.floor_do.insert.assert_called_once_with(
        entities.floor
    )


def test_structure_inconsistency(ctx):

    ctx.structure_graph.find_buildings.return_value = [
        "BTEST"
    ]

    ctx.building_do.find_by_ids.return_value = []

    with pytest.raises(ConsistencyError):
        ctx.structure.get_buildings()


def test_sensor_registration(ctx, entities):

    assert ctx.sensor.register_sensor(
        entities.sensor
    ) == entities.sensor

    ctx.sensor_do.insert.assert_called_once_with(
        entities.sensor
    )

    ctx.sensor_graph.create_sensor_node.assert_called_once_with(
        entities.sensor.id
    )


def test_sensor_pairing(ctx, entities):

    ctx.sensor_do.find_by_mqtt_prefix.return_value = (
        entities.sensor
    )

    ctx.device_do.find_by_id.return_value = entities.device

    ctx.sensor_graph.assign.return_value = True

    assert ctx.sensor.pair_sensor(
        entities.sensor.mqtt_prefix,
        entities.device.id
    ) is True

    ctx.sensor_graph.assign.assert_called_once_with(
        entities.sensor.id,
        entities.device.id
    )


@pytest.mark.parametrize(
    "scenario, expected_error",
    [
        ("unknown", NotFoundError),
        ("offline", ConflictError),
        ("already_assigned", ConflictError),
        ("device_occupied", ConflictError)
    ]
)
def test_invalid_sensor_pairing(
    ctx, entities, scenario, expected_error
):

    ctx.sensor_do.find_by_mqtt_prefix.return_value = (
        entities.sensor
    )

    ctx.device_do.find_by_id.return_value = entities.device

    if scenario == "unknown":
        ctx.sensor_do.find_by_mqtt_prefix.return_value = None

    elif scenario == "offline":
        ctx.sensor_do.find_by_mqtt_prefix.return_value = (
            entities.sensor.model_copy(
                update={"status": False}
            )
        )

    elif scenario == "already_assigned":
        ctx.sensor_graph.find_assigned_device.return_value = (
            "OTHER_DEVICE"
        )

    elif scenario == "device_occupied":
        ctx.sensor_graph.assign.return_value = False

    with pytest.raises(expected_error):
        ctx.sensor.pair_sensor(
            entities.sensor.mqtt_prefix,
            entities.device.id
        )


def test_sensor_unpairing(ctx, entities):

    ctx.sensor_do.find_by_mqtt_prefix.return_value = (
        entities.sensor
    )

    ctx.sensor_graph.find_assigned_device.return_value = (
        entities.device.id
    )

    ctx.sensor_graph.unassign.return_value = True

    assert ctx.sensor.unpair_sensor(
        entities.sensor.mqtt_prefix
    ) is True

    ctx.sensor_graph.unassign.assert_called_once_with(
        entities.sensor.id,
        entities.device.id
    )


def test_sensor_connectivity(ctx, entities):

    ctx.sensor_do.find_by_mqtt_prefix.return_value = (
        entities.sensor
    )

    ctx.sensor_do.update_status.return_value = True

    assert ctx.sensor.update_connectivity(
        entities.sensor.mqtt_prefix,
        False
    ) is True

    ctx.sensor_do.update_status.assert_called_once_with(
        entities.sensor.id,
        False
    )


def test_device_configuration(ctx, entities):

    updated = entities.device.model_copy(
        update={"rated_power_w": 100.0}
    )

    ctx.device_do.find_by_id.side_effect = [
        entities.device,
        updated
    ]

    ctx.control_do.find_by_grade.return_value = entities.policy

    ctx.device_do.update_configuration.return_value = True

    result = ctx.device.update_configuration(
        entities.device.id,
        entities.device.name,
        100.0,
        entities.device.grade
    )

    assert result == updated

    ctx.device_do.update_configuration.assert_called_once_with(
        updated
    )

    ctx.device_do.update_status.assert_not_called()


def test_device_policy_activation_without_policy(ctx, entities):

    ctx.device_do.find_by_id.return_value = entities.device

    with pytest.raises(NotFoundError):
        ctx.device.update_policy_status(
            entities.device.id,
            True
        )

    ctx.device_do.update_policy_status.assert_not_called()


def test_device_power_request(ctx, entities):

    ctx.device_do.find_by_id.return_value = entities.device

    ctx.sensor_do.find_by_id.return_value = entities.sensor

    ctx.sensor_graph.find_assigned_sensor.return_value = (
        entities.sensor.id
    )

    ctx.control_do.find_by_grade.return_value = entities.policy
    with pytest.raises(ConflictError, match="APPROVAL_REQUIRED"):
        ctx.device.prepare_power_request(entities.device.id, False)

    request = ctx.device.prepare_power_request(
        entities.device.id,
        False,
        approved=True
    )

    assert request.device_id == entities.device.id
    assert request.sensor_id == entities.sensor.id
    assert request.mqtt_prefix == entities.sensor.mqtt_prefix
    assert request.target_status is False

    ctx.device_do.update_status.assert_not_called()


def test_device_reported_status(ctx, entities):

    ctx.device_do.find_by_id.return_value = entities.device

    ctx.sensor_do.find_by_mqtt_prefix.return_value = (
        entities.sensor
    )

    ctx.sensor_graph.find_assigned_device.return_value = (
        entities.device.id
    )

    ctx.device_do.update_status.return_value = True

    assert ctx.device.record_reported_status(
        entities.sensor.mqtt_prefix,
        False
    ) is True

    ctx.device_do.update_status.assert_called_once_with(
        entities.device.id,
        False
    )


def test_measurement_storage(ctx, entities):

    ctx.sensor_do.find_by_mqtt_prefix.return_value = (
        entities.sensor
    )

    ctx.sensor_graph.find_assigned_device.return_value = (
        entities.device.id
    )

    measure = make_measure(
        entities.sensor.id,
        datetime.now(timezone.utc)
    )

    ctx.measurement.store_measurement(
        entities.sensor.mqtt_prefix,
        measure
    )

    ctx.measure_do.insert.assert_called_once_with(
        measure
    )


@pytest.mark.parametrize(
    "scenario, expected_error",
    [
        ("unknown", NotFoundError),
        ("wrong_id", ConflictError),
        ("offline", ConflictError),
        ("unassigned", NotFoundError)
    ]
)
def test_invalid_measurement(
    ctx, entities, scenario, expected_error
):

    ctx.sensor_do.find_by_mqtt_prefix.return_value = (
        entities.sensor
    )

    ctx.sensor_graph.find_assigned_device.return_value = (
        entities.device.id
    )

    sensor_id = entities.sensor.id

    if scenario == "unknown":
        ctx.sensor_do.find_by_mqtt_prefix.return_value = None

    elif scenario == "wrong_id":
        sensor_id = "OTHER_SENSOR"

    elif scenario == "offline":
        ctx.sensor_do.find_by_mqtt_prefix.return_value = (
            entities.sensor.model_copy(
                update={"status": False}
            )
        )

    elif scenario == "unassigned":
        ctx.sensor_graph.find_assigned_device.return_value = None

    measure = make_measure(
        sensor_id,
        datetime.now(timezone.utc)
    )

    with pytest.raises(expected_error):
        ctx.measurement.store_measurement(
            entities.sensor.mqtt_prefix,
            measure
        )

    ctx.measure_do.insert.assert_not_called()


def test_measurement_multi_day_retrieval(ctx, entities):

    ctx.sensor_do.find_by_id.return_value = entities.sensor

    start = datetime(
        2026, 12, 19, 23, 59, 57,
        tzinfo=timezone.utc
    )

    midnight = start + timedelta(seconds=3)
    end = midnight + timedelta(seconds=3)

    older = make_measure(entities.sensor.id, start)
    newer = make_measure(entities.sensor.id, midnight)

    ctx.measure_do.iter_between.side_effect = [
        [newer],
        [older]
    ]

    result = ctx.measurement.get_between(
        entities.sensor.id,
        start,
        end
    )

    assert result == [newer, older]

    assert ctx.measure_do.iter_between.call_args_list == [
        call(
            entities.sensor.id,
            midnight.date(),
            midnight,
            end
        ),
        call(
            entities.sensor.id,
            start.date(),
            start,
            midnight
        )
    ]


@pytest.mark.parametrize(
    "policy_status, auto_shutdown, approval_r, approved, action, expected",
    [
        (True, True, True, False, "POWER_OFF", "APPROVAL_REQUIRED"),
        (True, True, True, True, "POWER_OFF", "ALLOWED"),
        (True, True, False, False, "POWER_OFF", "ALLOWED"),
        (False, True, False, False, "POWER_OFF", "DENIED"),
        (True, False, False, False, "POWER_OFF", "DENIED"),
        (True, False, True, True, "POWER_OFF", "DENIED"),
        (False, False, True, False, "ALERT", "ALLOWED"),
        (True, True, False, False, "UNKNOWN", "DENIED"),
        (True, True, True, False, "CONTROLLED_SHUTDOWN", "APPROVAL_REQUIRED")
    ]
)
def test_control_decision(
    ctx,
    entities,
    policy_status,
    auto_shutdown,
    approval_r,
    approved,
    action,
    expected
):

    ctx.device_do.find_by_id.return_value = (
        entities.device.model_copy(
            update={"policy_status": policy_status}
        )
    )

    ctx.control_do.find_by_grade.return_value = (
        entities.policy.model_copy(
            update={
                "auto_shutdown": auto_shutdown,
                "approval_r": approval_r
            }
        )
    )

    decision = ctx.control.evaluate_action(
        entities.device.id,
        action,
        approved
    )

    assert decision.status == expected


def test_control_without_policy(ctx, entities):

    ctx.device_do.find_by_id.return_value = entities.device

    decision = ctx.control.evaluate_action(
        entities.device.id,
        "POWER_OFF"
    )

    assert decision.status == "DENIED"


def test_control_grade_change(ctx, entities):

    ctx.control_do.find_by_id.return_value = entities.policy

    updated = entities.policy.model_copy(
        update={"grade": "D"}
    )

    with pytest.raises(ConflictError):
        ctx.control.update_policy(updated)

    ctx.control_do.update.assert_not_called()

def test_denied_automatic_request(ctx, entities):
    ctx.device_do.find_by_id.return_value = entities.device
    with pytest.raises(ConflictError, match="DENIED"):
        ctx.device.prepare_power_request(entities.device.id, False, approved=True)
    ctx.sensor_graph.find_assigned_sensor.assert_not_called()


def test_graph_replay(ctx, entities):
    from neo4j.exceptions import ServiceUnavailable

    ctx.building_do.find_by_id.return_value = entities.building
    link = ctx.structure_graph.link_floor_to_building
    link.side_effect = [ServiceUnavailable("offline"), True]
    ctx.structure.register_floor(entities.floor, entities.building.id)
    assert link.call_count == 2
    ctx.floor_do.insert.assert_called_once_with(entities.floor)


def test_registration_repair(ctx, entities):
    ctx.building_do.find_by_id.return_value = entities.building
    ctx.floor_do.find_by_id.side_effect = [None, entities.floor]
    ctx.structure_graph.link_floor_to_building.side_effect = [False, True]
    with pytest.raises(ConsistencyError, match="FTEST"):
        ctx.structure.register_floor(entities.floor, entities.building.id)
    ctx.structure.register_floor(entities.floor, entities.building.id)
    ctx.floor_do.insert.assert_called_once_with(entities.floor)


def test_interval_bounds(ctx, entities):
    ctx.sensor_do.find_by_id.return_value = entities.sensor
    start = datetime(2026, 1, 1, microsecond=101, tzinfo=timezone.utc)
    with pytest.raises(ValueError, match="maximum"):
        ctx.measurement.get_between("STEST", start, start + timedelta(days=32))
    ctx.measure_do.iter_between.assert_not_called()
    ctx.measure_do.iter_between.return_value = []
    ctx.measurement.get_between("STEST", start, start + timedelta(milliseconds=1))
    ctx.measure_do.iter_between.assert_called_once_with(
        "STEST", start.date(), start.replace(microsecond=1000),
        start.replace(microsecond=2000)
    )


def test_measurement_precision_and_magnitudes():
    from pydantic import ValidationError

    time = datetime(2026, 1, 1, microsecond=123456, tzinfo=timezone.utc)
    measure = make_measure("STEST", time)
    assert measure.time.microsecond == 123000
    for field in ("voltage_v", "current_a"):
        with pytest.raises(ValidationError):
            Measure.model_validate({**measure.model_dump(), field: -1.0})


def test_manual_power_on_is_separate(ctx, entities):
    ctx.device_do.find_by_id.return_value = entities.device
    ctx.sensor_graph.find_assigned_sensor.return_value = entities.sensor.id
    ctx.sensor_do.find_by_id.return_value = entities.sensor
    with pytest.raises(ConflictError, match="power-on"):
        ctx.device.prepare_power_request(entities.device.id, True)
    request = ctx.device.prepare_manual_power_request(entities.device.id, True)
    assert request.target_status is True
    ctx.device_do.update_status.assert_not_called()
