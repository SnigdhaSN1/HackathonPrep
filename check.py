import os
import sys
from contextlib import closing

from dotenv import load_dotenv


load_dotenv()


def required_values(*names):
    missing = [name for name in names if not os.getenv(name)]
    if missing:
        raise ValueError("Missing .env settings: " + ", ".join(missing))
    return {name: os.environ[name] for name in names}


def test_azure_openai():
    from openai import OpenAI

    config = required_values(
        "AZURE_OPENAI_ENDPOINT",
        "AZURE_OPENAI_API_KEY",
        "AZURE_OPENAI_DEPLOYMENT",
    )
    with OpenAI(
        base_url=config["AZURE_OPENAI_ENDPOINT"],
        api_key=config["AZURE_OPENAI_API_KEY"],
        timeout=20.0,
        max_retries=0,
    ) as client:
        response = client.responses.create(
            model=config["AZURE_OPENAI_DEPLOYMENT"],
            input="Reply with OK.",
            store=False,
        )
        if response.status != "completed":
            raise RuntimeError(f"Response status: {response.status}")


def _odbc_value(value):
    return "{" + value.replace("}", "}}") + "}"


def test_azure_sql():
    import pyodbc

    config = required_values("SQL_SERVER", "SQL_DATABASE", "SQL_USER", "SQL_PASSWORD")
    available_drivers = pyodbc.drivers()
    driver = os.getenv("SQL_DRIVER")
    if not driver:
        driver = next(
            (
                candidate
                for candidate in (
                    "ODBC Driver 18 for SQL Server",
                    "ODBC Driver 17 for SQL Server",
                )
                if candidate in available_drivers
            ),
            None,
        )
    if not driver:
        raise RuntimeError(
            "Microsoft ODBC Driver 17 or 18 for SQL Server is not installed; "
            "or set SQL_DRIVER to an installed driver name"
        )

    connection_string = ";".join(
        (
            "DRIVER=" + _odbc_value(driver),
            "SERVER=" + _odbc_value(config["SQL_SERVER"]),
            "DATABASE=" + _odbc_value(config["SQL_DATABASE"]),
            "UID=" + _odbc_value(config["SQL_USER"]),
            "PWD=" + _odbc_value(config["SQL_PASSWORD"]),
            "Encrypt=yes",
            "TrustServerCertificate=no",
            "Connection Timeout=10",
        )
    )
    with closing(pyodbc.connect(connection_string, autocommit=True)) as connection:
        result = connection.cursor().execute("SELECT 1").fetchone()
        if result is None or result[0] != 1:
            raise RuntimeError("Azure SQL did not return the expected test result")


def test_cosmos_db():
    from azure.cosmos import CosmosClient

    config = required_values("COSMOS_ENDPOINT", "COSMOS_KEY")
    client = CosmosClient(config["COSMOS_ENDPOINT"], credential=config["COSMOS_KEY"])
    client.get_database_account()


def _safe_error(error):
    message = str(error)
    for name, value in os.environ.items():
        if value and any(secret in name.upper() for secret in ("KEY", "PASSWORD", "SECRET")):
            message = message.replace(value, "[redacted]")
    return message


def run_check(name, check):
    try:
        check()
    except Exception as error:
        print(f"FAIL {name}: {type(error).__name__}: {_safe_error(error)}")
        return False
    print(f"PASS {name}")
    return True


def main():
    checks = (
        ("Azure OpenAI", test_azure_openai),
        ("Azure SQL", test_azure_sql),
        ("Cosmos DB", test_cosmos_db),
    )
    results = [run_check(name, check) for name, check in checks]
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
