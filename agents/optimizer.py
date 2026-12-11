import json
import os

from dotenv import load_dotenv
from openai import OpenAI


load_dotenv()

client = OpenAI(
    base_url=os.getenv("AZURE_OPENAI_ENDPOINT"),
    api_key=os.getenv("AZURE_OPENAI_API_KEY"),
)


def optimize(tsql: str) -> dict:
    response = client.chat.completions.create(
        model=os.getenv("AZURE_OPENAI_DEPLOYMENT"),
        messages=[
            {
                "role": "system",
                "content": (
                    "You are an Azure SQL performance expert. Improve readability "
                    "and performance using explicit column lists, avoiding SELECT *, "
                    "sargable WHERE clauses, and proper JOINs, WITHOUT changing "
                    'results. Reply JSON only in this shape: {"sql": "...", "notes": "..."}'
                ),
            },
            {"role": "user", "content": f"Optimize this Azure SQL query:\n{tsql}"},
        ],
        response_format={"type": "json_object"},
    )
    content = response.choices[0].message.content if response.choices else None
    if content is None:
        raise ValueError("Azure OpenAI returned no optimization")

    result = json.loads(content)
    if not isinstance(result, dict):
        raise ValueError("Optimization response must be a JSON object")

    sql = result.get("sql")
    if not isinstance(sql, str) or not sql.strip():
        raise ValueError("Optimization response must include non-empty SQL")

    notes = result.get("notes", "")
    if isinstance(notes, list):
        if not all(isinstance(note, str) for note in notes):
            raise ValueError("Optimization notes list must contain only strings")
        notes = "; ".join(notes)
    elif not isinstance(notes, str):
        raise ValueError("Optimization notes must be a string or list of strings")

    return {"sql": sql.strip(), "notes": notes}
