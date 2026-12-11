from datetime import datetime, timezone
from uuid import uuid4

from agents.optimizer import optimize
from agents.translator import translate
from agents.validator import validate
import storage


def run_pipeline(source_sql: str, dialect: str, max_attempts: int = 3) -> dict:
    try:
        if max_attempts < 1:
            raise ValueError("max_attempts must be at least 1")

        attempts = []
        feedback = None
        valid = False
        final_sql = ""
        sample_rows = []

        for attempt_number in range(1, max_attempts + 1):
            print(f"Attempt {attempt_number}/{max_attempts}: translating {dialect} SQL")
            translated_sql = translate(source_sql, dialect, feedback)
            final_sql = translated_sql

            print(f"Attempt {attempt_number}/{max_attempts}: validating translated SQL")
            validation = validate(source_sql, dialect, translated_sql)
            valid = validation["valid"]
            sample_rows = validation.get("sample_rows", [])
            attempts.append(
                {
                    "attempt": attempt_number,
                    "translated_sql": translated_sql,
                    "valid": valid,
                    "stage": validation["stage"],
                    "error": validation["error"],
                }
            )

            if valid:
                print(f"Attempt {attempt_number}: validation passed")
                break

            feedback = validation["error"] or "Validation failed without an error message"
            print(
                f"Attempt {attempt_number}: validation failed "
                f"({validation['stage']}): {feedback}"
            )

        optimized = False
        optimizer_notes = None
        if valid:
            unoptimized_sql = final_sql
            try:
                print("Optimizing validated SQL")
                optimization = optimize(unoptimized_sql)
                optimized_sql = optimization["sql"]

                print("Revalidating optimized SQL")
                optimized_validation = validate(
                    source_sql,
                    dialect,
                    optimized_sql,
                )
                if not optimized_validation["valid"]:
                    optimizer_notes = (
                        optimized_validation.get("error")
                        or "Optimized SQL failed "
                        f"{optimized_validation['stage']} validation"
                    )
                    print(f"Optimization rejected: {optimizer_notes}")
                else:
                    final_sql = optimized_sql
                    sample_rows = optimized_validation.get("sample_rows", sample_rows)
                    optimizer_notes = optimization.get("notes", "")
                    optimized = True
                    print("Optimized SQL validated successfully")
            except Exception as error:
                optimizer_notes = str(error) or type(error).__name__
                print(f"Optimization skipped: {optimizer_notes}")
                final_sql = unoptimized_sql

        result = {
            "id": str(uuid4()),
            "dialect": dialect,
            "source_sql": source_sql,
            "final_sql": final_sql,
            "optimized": optimized,
            "optimizer_notes": optimizer_notes,
            "status": "success" if valid else "failed",
            "attempts": attempts,
            "attempt_count": len(attempts),
            "sample_rows": sample_rows,
            "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        }
        storage.save_run(result)
        return result
    except Exception as error:
        storage.save_error("run_pipeline", str(error))
        raise
