import paho.mqtt.client as mqtt
from config.settings import get_env


def create_mqtt_client(client_id: str = "") -> mqtt.Client:
    client = mqtt.Client(
        callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
        client_id=client_id,
        protocol=mqtt.MQTTv311
    )
    client.username_pw_set(
        username=get_env("MQTT_USER"),
        password=get_env("MQTT_PASSWORD")
    )

    return client


def connect_mqtt_client(client: mqtt.Client):
    return client.connect(
        host=get_env("MQTT_HOST"),
        port=int(get_env("MQTT_PORT")),
        keepalive=60
    )