from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from threading import Barrier
from uuid import uuid4

import pytest
from pymongo.errors import DuplicateKeyError

from config.settings import get_env

from connection.mongodb import create_mongo_client
from connection.cassandra import create_cassandra_cluster
from connection.neo4j import create_neo4j_driver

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

from DAL.Graphs.sensor_graph import Sensor_Graph
from DAL.Graphs.structure_graph import Structure_Graph


@pytest.fixture(scope="module")
def mongo_database():

    with create_mongo_client() as client:

        source = client[get_env("MONGO_DATABASE")]
        test_name = f"smartenergy_test_{uuid4().hex}"
        database = client[test_name]

        collections = [
            "buildings",
            "floors",
            "rooms",
            "devices",
            "sensors",
            "control_policies"
        ]

        try:
            for name in collections:

                assert name in source.list_collection_names()

                options = source[name].options()

                validation = {
                    key: options[key]
                    for key in [
                        "validator",
                        "validationLevel",
                        "validationAction"
                    ]
                    if key in options
                }

                database.create_collection(
                    name,
                    **validation
                )

                for index_name, index in (
                    source[name].index_information().items()
                ):

                    if index_name == "_id_":
                        continue

                    database[name].create_index(
                        index["key"],
                        name=index_name,
                        unique=index.get("unique", False)
                    )

            yield database

        finally:
            client.drop_database(test_name)


@pytest.mark.parametrize(
    "do_class, model, document, changes",
    [
        (
            Building_DO,
            Building,
            {"_id": "BTEST", "address": "Test address"},
            {"address": "Updated address"}
        ),
        (
            Floor_DO,
            Floor,
            {"_id": "FTEST", "floor_number": 1},
            {"floor_number": 2}
        ),
        (
            Room_DO,
            Room,
            {"_id": "RTEST", "name": "Test room"},
            {"name": "Updated room"}
        ),
        (
            Device_DO,
            Device,
            {
                "_id": "DTEST",
                "name": "Test device",
                "status": False,
                "rated_power_w": 75.0,
                "grade": "E",
                "policy_status": True
            },
            {"rated_power_w": 100.0}
        ),
        (
            Control_DO,
            Control,
            {
                "_id": "CPTEST",
                "grade": "E",
                "approval_r": True,
                "allowed_actions": ["ALERT"],
                "auto_shutdown": False,
                "deviation_threshold": 30.0
            },
            {"deviation_threshold": 40.0}
        )
    ]
)
def test_mongo_entity_dal(
    mongo_database,
    do_class,
    model,
    document,
    changes
):

    dal = do_class(mongo_database)
    entity = model.model_validate(document)

    assert dal.insert(entity) == entity.id
    assert dal.find_by_id(entity.id) == entity
    assert entity in dal.find_all()
    assert entity in dal.find_by_ids([entity.id])

    updated = model.model_validate({
        **document,
        **changes
    })

    assert dal.update(updated) is True
    assert dal.find_by_id(entity.id) == updated
    assert dal.find_by_id("NONEXISTENT") is None


def test_sensor_dal(mongo_database):

    dal = Sensor_DO(mongo_database)

    sensor = Sensor(
        id="STEST",
        ip_address=None,
        status=False,
        mqtt_prefix="test_sensor"
    )

    assert dal.insert(sensor) == sensor.id
    assert dal.find_by_id(sensor.id) == sensor
    assert dal.find_by_mqtt_prefix(
        sensor.mqtt_prefix
    ) == sensor

    assert sensor in dal.find_all()

    assert dal.update_status(sensor.id, True) is True
    assert dal.find_by_id(sensor.id).status is True

    assert dal.update_status(
        "NONEXISTENT",
        True
    ) is False

    duplicate = Sensor(
        id="STEST_DUPLICATE",
        ip_address=None,
        status=False,
        mqtt_prefix="test_sensor"
    )

    with pytest.raises(DuplicateKeyError):
        dal.insert(duplicate)


def test_device_operations(mongo_database):

    dal = Device_DO(mongo_database)

    device = Device(
        id="DSTATUS",
        name="Test device",
        status=False,
        rated_power_w=100.0,
        grade="B",
        policy_status=False
    )

    dal.insert(device)

    assert device in dal.find_by_grade("B")

    assert dal.update_status(device.id, True) is True
    assert dal.update_policy_status(
        device.id,
        True
    ) is True

    updated = dal.find_by_id(device.id)

    assert updated.status is True
    assert updated.policy_status is True


def test_control_policy_grade_unique(mongo_database):

    dal = Control_DO(mongo_database)

    policy = Control(
        id="CPTEST_A",
        grade="A",
        approval_r=True,
        allowed_actions=["ALERT"],
        auto_shutdown=False,
        deviation_threshold=10.0
    )

    dal.insert(policy)

    assert dal.find_by_grade("A") == policy

    duplicate = Control(
        id="CPTEST_DUPLICATE",
        grade="A",
        approval_r=True,
        allowed_actions=["ALERT"],
        auto_shutdown=False,
        deviation_threshold=20.0
    )

    with pytest.raises(DuplicateKeyError):
        dal.insert(duplicate)


def test_measurement_dal():

    cluster = create_cassandra_cluster()

    try:

        session = cluster.connect(
            get_env("CASSANDRA_KEYSPACE")
        )

        dal = Measure_DO(session)

        sensor_id = f"TEST_{uuid4().hex}"

        timestamp = datetime(
            2026, 12, 18, 10, 0,
            tzinfo=timezone.utc
        )

        day = timestamp.date()

        cleanup = session.prepare("""
            DELETE FROM measurements_by_sensor_day
            WHERE sensor_id = ? AND day = ?
        """)

        first = Measure(
            sensor_id=sensor_id,
            day=day,
            time=timestamp,
            measure_id=uuid4(),
            power_w=75.0,
            voltage_v=230.0,
            current_a=0.5
        )

        second = Measure(
            sensor_id=sensor_id,
            day=day,
            time=timestamp + timedelta(seconds=3),
            measure_id=uuid4(),
            power_w=100.0,
            voltage_v=230.0,
            current_a=0.5
        )

        try:

            dal.insert(first)
            dal.insert(second)

            measurements = dal.find_by_day(
                sensor_id,
                day
            )

            assert len(measurements) == 2

            assert measurements[0].measure_id == second.measure_id
            assert measurements[1].measure_id == first.measure_id

            latest = dal.find_latest(sensor_id, day)

            assert latest.measure_id == second.measure_id

            interval = dal.find_between(
                sensor_id,
                day,
                timestamp,
                timestamp + timedelta(seconds=3)
            )

            assert len(interval) == 1

            assert interval[0].measure_id == first.measure_id

        finally:
            session.execute(cleanup, (sensor_id, day))

    finally:
        cluster.shutdown()


@pytest.fixture
def graph_context():

    suffix = uuid4().hex
    database = get_env("NEO4J_DATABASE")

    ids = {
        key: f"TEST_{key}_{suffix}"
        for key in [
            "B1", "B2",
            "F1", "F2",
            "R1", "R2",
            "D1", "D2",
            "S1", "S2"
        ]
    }

    with create_neo4j_driver() as driver:

        try:

            structure = Structure_Graph(
                driver,
                database
            )

            sensors = Sensor_Graph(
                driver,
                database
            )

            yield structure, sensors, ids

        finally:

            driver.execute_query("""
                MATCH (n)
                WHERE n.id IN $ids
                AND (
                    n:Building OR
                    n:Floor OR
                    n:Room OR
                    n:Device OR
                    n:Sensor
                )
                DETACH DELETE n
            """,
                ids=list(ids.values()),
                database_=database
            )


def build_test_structure(structure, ids):

    assert structure.create_building_node(ids["B1"]) == ids["B1"]
    structure.create_building_node(ids["B2"])

    assert structure.create_floor_node(ids["F1"]) == ids["F1"]
    structure.create_floor_node(ids["F2"])

    assert structure.create_room_node(ids["R1"]) == ids["R1"]
    structure.create_room_node(ids["R2"])

    assert structure.create_device_node(ids["D1"]) == ids["D1"]
    structure.create_device_node(ids["D2"])

    assert structure.link_floor_to_building(
        ids["F1"], ids["B1"]
    )

    assert structure.link_floor_to_building(
        ids["F2"], ids["B2"]
    )

    assert structure.link_room_to_floor(
        ids["R1"], ids["F1"]
    )

    assert structure.link_room_to_floor(
        ids["R2"], ids["F2"]
    )

    assert structure.link_device_to_room(
        ids["D1"], ids["R1"]
    )

    assert structure.link_device_to_room(
        ids["D2"], ids["R2"]
    )


def test_structure_graph(graph_context):

    structure, _, ids = graph_context

    build_test_structure(structure, ids)

    assert ids["B1"] in structure.find_buildings()

    assert structure.find_floors(
        ids["B1"]
    ) == [ids["F1"]]

    assert structure.find_rooms(
        ids["F1"]
    ) == [ids["R1"]]

    assert structure.find_devices(
        ids["R1"]
    ) == [ids["D1"]]

    assert structure.link_floor_to_building(
        ids["F1"], ids["B1"]
    ) is True

    assert structure.link_floor_to_building(
        ids["F1"], ids["B2"]
    ) is False

    assert structure.link_room_to_floor(
        ids["R1"], ids["F2"]
    ) is False

    assert structure.link_device_to_room(
        ids["D1"], ids["R2"]
    ) is False


def test_sensor_graph(graph_context):

    structure, sensors, ids = graph_context

    build_test_structure(structure, ids)

    assert sensors.create_sensor_node(
        ids["S1"]
    ) == ids["S1"]

    sensors.create_sensor_node(ids["S2"])

    assert sensors.find_assigned_device(
        ids["S1"]
    ) is None

    assert sensors.assign(
        ids["S1"], ids["D1"]
    ) is True

    assert sensors.find_assigned_device(
        ids["S1"]
    ) == ids["D1"]

    assert sensors.assign(
        ids["S1"], ids["D1"]
    ) is True

    assert sensors.assign(
        ids["S1"], ids["D2"]
    ) is False

    assert sensors.assign(
        ids["S2"], ids["D1"]
    ) is False

    location = structure.find_sensor_location(
        ids["S1"]
    )

    assert location == {
        "building_id": ids["B1"],
        "floor_id": ids["F1"],
        "room_id": ids["R1"],
        "device_id": ids["D1"],
        "sensor_id": ids["S1"]
    }

    assert sensors.unassign(
        ids["S1"], ids["D1"]
    ) is True

    assert sensors.find_assigned_device(
        ids["S1"]
    ) is None

    assert sensors.assign(
        ids["S2"], ids["D1"]
    ) is True


def test_concurrent_sensor_assignment(graph_context):

    structure, sensors, ids = graph_context

    build_test_structure(structure, ids)

    sensors.create_sensor_node(ids["S1"])
    sensors.create_sensor_node(ids["S2"])

    barrier = Barrier(2, timeout=10)

    def assign_sensor(sensor_id):
        barrier.wait()

        return sensors.assign(
            sensor_id,
            ids["D1"]
        )

    with ThreadPoolExecutor(max_workers=2) as executor:

        first = executor.submit(
            assign_sensor,
            ids["S1"]
        )

        second = executor.submit(
            assign_sensor,
            ids["S2"]
        )

        results = [
            first.result(),
            second.result()
        ]

    assert results.count(True) == 1
    assert results.count(False) == 1