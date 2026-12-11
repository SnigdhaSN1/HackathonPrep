import os
from contextlib import closing
from functools import lru_cache

from dotenv import load_dotenv


load_dotenv()


def _required_values(*names: str) -> dict[str, str]:
    missing = [name for name in names if not os.getenv(name)]
    if missing:
        raise ValueError("Missing .env settings: " + ", ".join(missing))
    return {name: os.environ[name] for name in names}


def _odbc_value(value: str) -> str:
    return "{" + value.replace("}", "}}") + "}"


@lru_cache(maxsize=1)
def get_schema() -> str:
    import pyodbc

    config = _required_values("SQL_SERVER", "SQL_DATABASE", "SQL_USER", "SQL_PASSWORD")
    connection_string = ";".join(
        (
            "DRIVER={ODBC Driver 18 for SQL Server}",
            "SERVER=" + _odbc_value(config["SQL_SERVER"]),
            "DATABASE=" + _odbc_value(config["SQL_DATABASE"]),
            "UID=" + _odbc_value(config["SQL_USER"]),
            "PWD=" + _odbc_value(config["SQL_PASSWORD"]),
            "Encrypt=yes",
        )
    )
    query = """
        SELECT c.TABLE_NAME, c.COLUMN_NAME, c.DATA_TYPE
        FROM INFORMATION_SCHEMA.COLUMNS AS c
        INNER JOIN INFORMATION_SCHEMA.TABLES AS t
            ON t.TABLE_SCHEMA = c.TABLE_SCHEMA
            AND t.TABLE_NAME = c.TABLE_NAME
        WHERE c.TABLE_SCHEMA = ?
            AND t.TABLE_TYPE = 'BASE TABLE'
        ORDER BY c.TABLE_NAME, c.ORDINAL_POSITION
    """

    tables: dict[str, list[str]] = {}
    with closing(pyodbc.connect(connection_string)) as connection:
        with closing(connection.cursor()) as cursor:
            for table_name, column_name, data_type in cursor.execute(query, ("dbo",)):
                tables.setdefault(table_name, []).append(
                    f"{column_name} {data_type.upper()}"
                )

    return "\n".join(
        f"{table_name}({', '.join(columns)})" for table_name, columns in tables.items()
    )
