import json
import os
from contextlib import closing

from dotenv import load_dotenv
from openai import OpenAI, OpenAIError

from .schema import get_schema


load_dotenv()


def _required_values(*names: str) -> dict[str, str]:
    missing = [name for name in names if not os.getenv(name)]
    if missing:
        raise ValueError("Missing .env settings: " + ", ".join(missing))
    return {name: os.environ[name] for name in names}


def _odbc_value(value: str) -> str:
    return "{" + value.replace("}", "}}") + "}"


def _result(valid: bool, stage: str, error: str | None, sample_rows: list) -> dict:
    return {
        "valid": valid,
        "stage": stage,
        "error": error,
        "sample_rows": sample_rows,
    }


def validate(source_sql: str, dialect: str, translated_sql: str) -> dict:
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

    sample_rows = []
    connection = None
    try:
        connection = pyodbc.connect(
            connection_string,
            autocommit=False,
            timeout=30,
        )
        with closing(connection.cursor()) as cursor:
            cursor.execute(translated_sql)
            if cursor.description:
                sample_rows = [
                    [str(value) for value in row]
                    for row in cursor.fetchmany(5)
                ]
    except pyodbc.Error as error:
        return _result(False, "execution", str(error), sample_rows)
    finally:
        if connection is not None:
            try:
                connection.rollback()
            finally:
                connection.close()

    schema = get_schema()
    system_prompt = (
        "You are a database migration validator. Judge whether the translated "
        "Azure SQL query is equivalent in intent and results to the source query.\n"
        "Target database schema:\n"
        f"{schema}\n"
        "Treat these as EQUIVALENT: ROWNUM vs TOP without ORDER BY; "
        "SYSDATE vs GETDATE()/SYSDATETIME(); NVL vs ISNULL/COALESCE; "
        "TO_CHAR vs CONVERT/FORMAT when producing the same text; DECODE vs CASE; "
        "(+) vs LEFT JOIN; QUALIFY vs a subquery filter; and differences in "
        "formatting, aliases, or semicolons.\n"
        "Only mark NOT equivalent if the results would actually differ. "
        'Reply JSON only in this shape: {"equivalent": true/false, "reason": "..."}'
    )
    user_message = (
        f"Source dialect: {dialect}\n"
        f"Source SQL:\n{source_sql}\n\n"
        f"Translated Azure SQL:\n{translated_sql}\n\n"
        "Sample rows returned by executing the translated SQL:\n"
        f"{json.dumps(sample_rows)}"
    )

    try:
        with OpenAI(
            base_url=os.getenv("AZURE_OPENAI_ENDPOINT"),
            api_key=os.getenv("AZURE_OPENAI_API_KEY"),
        ) as client:
            response = client.chat.completions.create(
                model=os.getenv("AZURE_OPENAI_DEPLOYMENT"),
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_message},
                ],
                max_completion_tokens=1000,
                response_format={"type": "json_object"},
            )
    except OpenAIError as error:
        return _result(False, "semantic", str(error), sample_rows)

    content = response.choices[0].message.content if response.choices else None
    if content is None:
        return _result(False, "semantic", "Azure OpenAI returned no judgment", sample_rows)
    try:
        judgment = json.loads(content)
    except json.JSONDecodeError as error:
        return _result(False, "semantic", f"Invalid JSON judgment: {error}", sample_rows)

    equivalent = judgment.get("equivalent")
    reason = judgment.get("reason")
    if not isinstance(equivalent, bool) or not isinstance(reason, str):
        return _result(
            False,
            "semantic",
            'Judgment must contain a boolean "equivalent" and string "reason"',
            sample_rows,
        )
    if not equivalent:
        return _result(False, "semantic", reason, sample_rows)
    return _result(True, "semantic", None, sample_rows)
