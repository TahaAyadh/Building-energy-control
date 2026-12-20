from uuid import uuid4

import pytest
from config.settings import get_env

from connection.mongodb import create_mongo_client
from connection.neo4j import create_neo4j_driver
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
                        unique=index.get("unique", False),
                        **{
                            key: index[key]
                            for key in ("partialFilterExpression", "sparse")
                            if key in index
                        }
                    )

            yield database

        finally:
            client.drop_database(test_name)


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
