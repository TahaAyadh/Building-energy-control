from threading import Event
from uuid import uuid4
import paho.mqtt.client as mqtt

from config.settings import get_env
from connection.mongodb import create_mongo_client
from connection.cassandra import create_cassandra_cluster
from connection.neo4j import create_neo4j_driver
from connection.mqtt import create_mqtt_client, connect_mqtt_client


def test_mongodb_connection():
    with create_mongo_client() as client:
        database = client[get_env("MONGO_DATABASE")]

        result = database.command("ping")

        assert result["ok"] == 1
        assert "sensors" in database.list_collection_names()


def test_cassandra_connection():
    with create_cassandra_cluster() as cluster:
        session = cluster.connect(
            get_env("CASSANDRA_KEYSPACE")
        )

        result = session.execute(
            "SELECT release_version FROM system.local"
        ).one()

        assert result is not None

        session.execute(
            "SELECT sensor_id FROM measurements_by_sensor_day LIMIT 1"
        )


def test_neo4j_connection():
    with create_neo4j_driver() as driver:
        driver.verify_connectivity()

        with driver.session(
            database=get_env("NEO4J_DATABASE")
        ) as session:
            result = session.run("RETURN 1 AS ok").single()

            assert result is not None
            assert result["ok"] == 1


def test_mqtt_connection():
    test_id = uuid4().hex
    topic = f"smartenergy/test/{test_id}"
    payload = "SmartEnergy MQTT test"

    connected = Event()
    subscribed = Event()
    received = Event()

    connection_codes = []
    subscription_codes = []

    client = create_mqtt_client(
        client_id=f"test-{test_id}"
    )

    def on_connect(client, userdata, flags, reason_code, properties):
        connection_codes.append(reason_code)
        connected.set()

    def on_subscribe(client, userdata, mid, reason_codes, properties):
        subscription_codes.extend(reason_codes)
        subscribed.set()

    def on_message(client, userdata, message):
        if message.topic == topic and message.payload == payload.encode():
            received.set()

    client.on_connect = on_connect
    client.on_subscribe = on_subscribe
    client.on_message = on_message

    try:
        result = connect_mqtt_client(client)

        assert result == mqtt.MQTT_ERR_SUCCESS
        client.loop_start()

        assert connected.wait(timeout=5)
        assert connection_codes[0] == 0

        result, _ = client.subscribe(topic, qos=1)

        assert result == mqtt.MQTT_ERR_SUCCESS
        assert subscribed.wait(timeout=5)
        assert all(not code.is_failure for code in subscription_codes)

        message = client.publish(topic, payload, qos=1)

        assert message.rc == mqtt.MQTT_ERR_SUCCESS

        message.wait_for_publish(timeout=5)

        assert message.is_published()
        assert received.wait(timeout=5)

    finally:
        client.disconnect()
        client.loop_stop()
