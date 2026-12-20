import logging

from neo4j.exceptions import ServiceUnavailable, SessionExpired, TransientError
from pymongo.errors import DuplicateKeyError


class ServiceError(Exception):
    pass


class NotFoundError(ServiceError):
    pass


class ConflictError(ServiceError):
    pass


class ConsistencyError(ServiceError):
    pass


def require_entity(entity, message: str):
    if entity is None:
        raise NotFoundError(message)

    return entity


def ensure_registered(dal, entity):

    existing = dal.find_by_id(entity.id)

    if existing is None:
        try:
            dal.insert(entity)
            return entity

        except DuplicateKeyError as error:
            existing = dal.find_by_id(entity.id)

            if existing is None:
                raise ConflictError(
                    "A unique attribute is already registered"
                ) from error

    if existing != entity:
        raise ConflictError(
            f"Identifier {entity.id} is already registered "
            "with different attributes"
        )

    return existing


def register_graph(entity, create_node, link_node=None, *, parent_id=None):
    # Neo4j retries individual queries. Replay the complete idempotent pair once
    # if the connection is lost between the node and relationship writes.
    for attempt in range(2):
        try:
            create_node()
            if link_node is not None and not link_node():
                raise ConsistencyError("Relationship could not be created")
            return
        except Exception as error:
            if attempt == 0 and isinstance(
                error, (ServiceUnavailable, SessionExpired, TransientError)
            ):
                continue
            message = (
                f"Graph registration incomplete for {type(entity).__name__} "
                f"{entity.id!r}, parent={parent_id!r}. Replay registration "
                "with the stored MongoDB entity and the same parent."
            )
            logging.getLogger(__name__).exception(message)
            raise ConsistencyError(message) from error


def retrieve_entities(dal, ids: list[str]):

    entities = dal.find_by_ids(ids)

    indexed = {
        entity.id: entity
        for entity in entities
    }

    if any(entity_id not in indexed for entity_id in ids):
        raise ConsistencyError(
            "Graph references a missing MongoDB document"
        )

    return [indexed[entity_id] for entity_id in ids]
