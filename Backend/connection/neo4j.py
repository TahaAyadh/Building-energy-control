from neo4j import GraphDatabase, Driver
from config.settings import get_env


def create_neo4j_driver() -> Driver:
    return GraphDatabase.driver(
        get_env("NEO4J_URI"),
        auth=(
            get_env("NEO4J_USER"),
            get_env("NEO4J_PASSWORD")
        ),
        connection_timeout=5
    )