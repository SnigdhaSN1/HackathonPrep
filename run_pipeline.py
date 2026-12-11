import argparse

from pipeline import run_pipeline
from samples import SAMPLES


BROKEN_SAMPLE = {
    "name": "Broken Oracle query (wrong column)",
    "dialect": "Oracle",
    "sql": "SELECT emp_name, NVL(salary,0) FROM employees WHERE ROWNUM <= 3",
}


def _print_summary(rows):
    headers = ("name", "status", "attempts", "optimized")
    values = [
        (
            name,
            result["status"],
            str(result["attempt_count"]),
            str(result["optimized"]),
        )
        for name, result in rows
    ]
    widths = [
        max(len(headers[index]), *(len(row[index]) for row in values))
        for index in range(len(headers))
    ]

    def format_row(row):
        return " | ".join(value.ljust(widths[index]) for index, value in enumerate(row))

    print(format_row(headers))
    print("-+-".join("-" * width for width in widths))
    for row in values:
        print(format_row(row))


def main(argv=None):
    parser = argparse.ArgumentParser(description="Translate and validate SQL samples")
    parser.add_argument(
        "--broken",
        action="store_true",
        help="also run a sample with an intentionally incorrect source column",
    )
    args = parser.parse_args(argv)

    samples = list(SAMPLES)
    if args.broken:
        samples.append(BROKEN_SAMPLE)

    results = []
    for sample in samples:
        print(f"Running pipeline for: {sample['name']}")
        result = run_pipeline(sample["sql"], sample["dialect"])
        results.append((sample["name"], result))

    print("\nSummary")
    _print_summary(results)
    return 0 if all(result["status"] == "success" for _, result in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
