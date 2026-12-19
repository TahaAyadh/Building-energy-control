from cassandra.cluster import Cluster
from config.settings import get_env


def create_cassandra_cluster() -> Cluster:
    return Cluster(
        contact_points=[get_env("CASSANDRA_HOST")],
        port=int(get_env("CASSANDRA_PORT")),
        connect_timeout=5
    )