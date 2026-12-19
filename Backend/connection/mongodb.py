from pymongo import MongoClient
from config.settings import get_env


def create_mongo_client() -> MongoClient:
    return MongoClient(
        host=get_env("MONGO_HOST"),
        port=int(get_env("MONGO_PORT")),
        username=get_env("MONGO_USER"),
        password=get_env("MONGO_PASSWORD"),
        authSource="admin",
        serverSelectionTimeoutMS=5000
    )