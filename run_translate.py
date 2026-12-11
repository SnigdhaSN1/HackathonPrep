from agents.translator import translate
from samples import SAMPLES


def main():
    for sample in SAMPLES:
        print(f"=== {sample['name']} ({sample['dialect']}) ===")
        print("Original SQL:")
        print(sample["sql"])
        print("\nTranslated SQL:")
        print(translate(sample["sql"], sample["dialect"]))
        print()


if __name__ == "__main__":
    main()
