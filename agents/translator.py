import os

from dotenv import load_dotenv
from openai import OpenAI

from .schema import get_schema


load_dotenv()

client = OpenAI(
    base_url=os.getenv("AZURE_OPENAI_ENDPOINT"),
    api_key=os.getenv("AZURE_OPENAI_API_KEY"),
)


def translate(source_sql: str, dialect: str, feedback: str | None = None) -> str:
    schema = get_schema()
    system_prompt = (
        "You are an expert database migration engineer; "
        f"convert the given {dialect} SQL to Azure SQL (T-SQL); "
        "keep the same meaning; target tables are employees and departments.\n"
        "Target database schema (use ONLY these tables and columns):\n"
        f"{schema}\n"
        "If the source references a column not in the schema, map it to the "
        "closest matching real column and never invent column names.\n"
        "return ONLY the SQL, with no explanation and no markdown fences."
    )
    user_message = f"Source SQL:\n{source_sql}"
    if feedback is not None:
        user_message = (
            f"The previous attempt failed with: {feedback}. Fix it.\n\n"
            f"{user_message}"
        )

    response = client.chat.completions.create(
        model=os.getenv("AZURE_OPENAI_DEPLOYMENT"),
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_message},
        ],
        max_completion_tokens=2000,
    )
    if not response.choices or response.choices[0].message.content is None:
        raise RuntimeError("Azure OpenAI returned no SQL translation")

    lines = response.choices[0].message.content.strip().splitlines()
    if lines and lines[0].strip().startswith("```"):
        lines = lines[1:]
    if lines and lines[-1].strip().endswith("```"):
        lines = lines[:-1]
    return "\n".join(lines).strip()
