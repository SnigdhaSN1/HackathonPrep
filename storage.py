import os
from datetime import datetime, timezone
from uuid import uuid4

from azure.cosmos import CosmosClient
from dotenv import load_dotenv


load_dotenv()

_DATABASE_NAME = "sqlmigrate"
_CONTAINER_NAME = "runs"
_client = None
_container = None


def _get_container():
    global _client, _container

    if _container is None:
        endpoint = os.getenv("COSMOS_ENDPOINT")
        key = os.getenv("COSMOS_KEY")
        if not endpoint or not key:
            raise ValueError("Missing .env settings: COSMOS_ENDPOINT and/or COSMOS_KEY")
        _client = CosmosClient(endpoint, credential=key)
        _container = _client.get_database_client(
            _DATABASE_NAME
        ).get_container_client(_CONTAINER_NAME)
    return _container


def _warn(operation: str, error: Exception) -> None:
    print(f"Warning: Cosmos DB {operation} failed: {error}")


def save_run(run: dict) -> None:
    try:
        item = {**run, "type": "run"}
        _get_container().upsert_item(item)
    except Exception as error:
        _warn("save_run", error)


def save_error(context: str, error: str) -> None:
    try:
        item = {
            "id": str(uuid4()),
            "type": "error",
            "context": context,
            "error": error,
            "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        }
        _get_container().upsert_item(item)
    except Exception as exception:
        _warn("save_error", exception)


def list_runs(limit: int = 20) -> list:
    try:
        items = _get_container().query_items(
            query=(
                "SELECT TOP @limit * FROM c "
                "WHERE c.type = 'run' ORDER BY c.timestamp DESC"
            ),
            parameters=[{"name": "@limit", "value": limit}],
            enable_cross_partition_query=True,
        )
        return list(items)
    except Exception as error:
        _warn("list_runs", error)
        return []


def get_stats() -> dict:
    try:
        items = _get_container().query_items(
            query=(
                "SELECT c.status, c.attempt_count FROM c "
                "WHERE c.type = 'run'"
            ),
            enable_cross_partition_query=True,
        )
        runs = list(items)
        attempt_counts = [
            item["attempt_count"]
            for item in runs
            if isinstance(item.get("attempt_count"), (int, float))
        ]
        return {
            "total_runs": len(runs),
            "successes": sum(item.get("status") == "success" for item in runs),
            "failures": sum(item.get("status") == "failed" for item in runs),
            "average_attempt_count": (
                sum(attempt_counts) / len(attempt_counts) if attempt_counts else 0
            ),
        }
    except Exception as error:
        _warn("get_stats", error)
        return {
            "total_runs": 0,
            "successes": 0,
            "failures": 0,
            "average_attempt_count": 0,
        }
