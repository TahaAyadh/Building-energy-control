from typing import Generic, TypeVar
from pymongo.database import Database
from models.base import base


T = TypeVar("T", bound=base)


class base_DO(Generic[T]):

    def __init__(
        self,
        database: Database,
        collection_name: str,
        model: type[T]
    ):
        self.collection = database[collection_name]
        self.model = model

    def insert(self, document: T) -> str:
        self.collection.insert_one(document.to_document())
        return document.id

    def find_by_id(self, document_id: str) -> T | None:
        document = self.collection.find_one({
            "_id": document_id
        })

        if document is None:
            return None

        return self.model.model_validate(document)

    def find_all(self) -> list[T]:
        return [
            self.model.model_validate(document)
            for document in self.collection.find()
        ]

    def find_by_ids(self, document_ids: list[str]) -> list[T]:
        documents = self.collection.find({
            "_id": {"$in": document_ids}
        })

        return [
            self.model.model_validate(document)
            for document in documents
        ]

    def update(self, document: T) -> bool:
        data = document.to_document()
        document_id = data.pop("_id")

        result = self.collection.update_one(
            {"_id": document_id},
            {"$set": data}
        )

        return result.matched_count == 1