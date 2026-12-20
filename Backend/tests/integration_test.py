from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest

from services.service_base import ConsistencyError
from config.settings import get_env
from connection.cassandra import create_cassandra_cluster
from models.building import Building
from models.floor import Floor
from models.room import Room
from models.device import Device
from models.sensor import Sensor
from models.control import Control
from models.measures import Measure
from DAL.building_DO import Building_DO
from DAL.floor_DO import Floor_DO
from DAL.room_DO import Room_DO
from DAL.device_DO import Device_DO
from DAL.sensor_DO import Sensor_DO
from DAL.control_DO import Control_DO
from DAL.measure_DO import Measure_DO
from services.structure_service import StructureService
from services.sensor_service import SensorService
from services.device_service import DeviceService
from services.measure_service import MeasureService
from services.control_service import ControlService


def test_complete_service_pipeline(
    mongo_database,
    graph_context
):

    structure_graph, sensor_graph, ids = graph_context

    building_do = Building_DO(mongo_database)
    floor_do = Floor_DO(mongo_database)
    room_do = Room_DO(mongo_database)
    device_do = Device_DO(mongo_database)
    sensor_do = Sensor_DO(mongo_database)
    control_do = Control_DO(mongo_database)

    structure_service = StructureService(
        building_do,
        floor_do,
        room_do,
        device_do,
        control_do,
        structure_graph
    )

    sensor_service = SensorService(
        sensor_do,
        device_do,
        sensor_graph
    )

    device_service = DeviceService(
        device_do,
        sensor_do,
        control_do,
        sensor_graph
    )

    control_service = ControlService(
        control_do,
        device_do
    )

    policy = Control(
        id=f"CP_{ids['B1']}",
        grade="D",
        approval_r=True,
        allowed_actions=["ALERT", "POWER_OFF"],
        auto_shutdown=True,
        deviation_threshold=30.0
    )

    control_service.register_policy(policy)

    building = Building(
        id=ids["B1"],
        address="Integration test address"
    )

    floor = Floor(
        id=ids["F1"],
        floor_number=1
    )

    room = Room(
        id=ids["R1"],
        name="Integration test room"
    )

    device = Device(
        id=ids["D1"],
        name="Integration test device",
        status=True,
        rated_power_w=75.0,
        grade="D",
        policy_status=True
    )

    sensor = Sensor(
        id=ids["S1"],
        ip_address=None,
        status=False,
        mqtt_prefix=f"prefix_{ids['S1']}"
    )

    structure_service.register_building(building)

    structure_service.register_floor(
        floor,
        building.id
    )

    structure_service.register_room(
        room,
        floor.id
    )

    structure_service.register_device(
        device,
        room.id
    )

    assert structure_service.get_floors(
        building.id
    ) == [floor]

    assert structure_service.get_rooms(
        floor.id
    ) == [room]

    assert structure_service.get_devices(
        room.id
    ) == [device]

    sensor_service.register_sensor(sensor)

    assert sensor_service.update_connectivity(
        sensor.mqtt_prefix,
        True
    ) is True

    assert sensor_service.pair_sensor(
        sensor.mqtt_prefix,
        device.id
    ) is True

    location = structure_graph.find_sensor_location(
        sensor.id
    )

    assert location == {
        "building_id": building.id,
        "floor_id": floor.id,
        "room_id": room.id,
        "device_id": device.id,
        "sensor_id": sensor.id
    }

    assert sensor_graph.find_assigned_sensor(
        device.id
    ) == sensor.id

    updated = device_service.update_configuration(
        device.id,
        device.name,
        100.0,
        device.grade
    )

    assert updated.rated_power_w == 100.0
    assert updated.status is True

    cluster = create_cassandra_cluster()

    try:

        session = cluster.connect(
            get_env("CASSANDRA_KEYSPACE")
        )

        measure_do = Measure_DO(session)

        measure_service = MeasureService(
            measure_do,
            sensor_do,
            sensor_graph
        )

        timestamp = datetime(
            2026, 12, 19, 23, 59, 57,
            tzinfo=timezone.utc
        )

        next_timestamp = timestamp + timedelta(seconds=3)

        cleanup = session.prepare("""
            DELETE FROM measurements_by_sensor_day
            WHERE sensor_id = ? AND day = ?
        """)

        first = Measure(
            sensor_id=sensor.id,
            day=timestamp.date(),
            time=timestamp,
            measure_id=uuid4(),
            power_w=75.0,
            voltage_v=230.0,
            current_a=0.5
        )

        second = Measure(
            sensor_id=sensor.id,
            day=next_timestamp.date(),
            time=next_timestamp,
            measure_id=uuid4(),
            power_w=120.0,
            voltage_v=230.0,
            current_a=0.5
        )

        try:

            measure_service.store_measurement(
                sensor.mqtt_prefix,
                first
            )

            measure_service.store_measurement(
                sensor.mqtt_prefix,
                second
            )

            latest = measure_service.get_latest(
                sensor.id,
                second.day
            )

            assert latest is not None
            assert latest.measure_id == second.measure_id

            measurements = measure_service.get_between(
                sensor.id,
                timestamp,
                next_timestamp + timedelta(seconds=3)
            )

            assert len(measurements) == 2

            assert [
                measure.measure_id
                for measure in measurements
            ] == [
                second.measure_id,
                first.measure_id
            ]

        finally:

            session.execute(
                cleanup,
                (sensor.id, first.day)
            )

            session.execute(
                cleanup,
                (sensor.id, second.day)
            )

    finally:
        cluster.shutdown()

    decision = control_service.evaluate_action(
        device.id,
        "POWER_OFF"
    )

    assert decision.status == "APPROVAL_REQUIRED"

    decision = control_service.evaluate_action(
        device.id,
        "POWER_OFF",
        approved=True
    )

    assert decision.status == "ALLOWED"

    request = device_service.prepare_power_request(
        device.id,
        False,
        approved=True
    )

    assert request.sensor_id == sensor.id
    assert request.target_status is False

    assert device_service.get_device(
        device.id
    ).status is True

    assert device_service.record_reported_status(
        sensor.mqtt_prefix,
        False
    ) is True

    assert device_service.get_device(
        device.id
    ).status is False

    assert device_service.update_policy_status(
        device.id,
        False
    ) is True

    decision = control_service.evaluate_action(
        device.id,
        "POWER_OFF",
        approved=True
    )

    assert decision.status == "DENIED"

    assert sensor_service.unpair_sensor(
        sensor.mqtt_prefix
    ) is True

    assert sensor_graph.find_assigned_device(
        sensor.id
    ) is None


def test_repair_missing_floor_link(mongo_database, graph_context, monkeypatch):
    graph, _, ids = graph_context
    service = StructureService(
        Building_DO(mongo_database),
        Floor_DO(mongo_database),
        Room_DO(mongo_database),
        Device_DO(mongo_database),
        Control_DO(mongo_database),
        graph
    )
    building = Building(id=ids["B1"], address="Recovery test")
    floor = Floor(id=ids["F1"], floor_number=2)
    service.register_building(building)

    with monkeypatch.context() as patch:
        patch.setattr(graph, "link_floor_to_building", lambda *_: False)
        with pytest.raises(ConsistencyError):
            service.register_floor(floor, building.id)

    stored = service.floor_do.find_by_id(floor.id)
    assert stored == floor
    assert service.get_floors(building.id) == []
    service.register_floor(stored, building.id)
    service.register_floor(stored, building.id)
    assert service.get_floors(building.id) == [floor]
    assert mongo_database.floors.count_documents({"_id": floor.id}) == 1
