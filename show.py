import json
from collections import Counter, defaultdict

from kino import JOURNAL


def main():
    lines = JOURNAL.read_text(encoding="utf-8").splitlines()
    rows = [json.loads(line) for line in lines if line.strip()]
    print("Строк в журнале:", len(rows))

    by_model = defaultdict(list)
    for row in rows:
        by_model[row["model"]].append(row)

    for model, items in by_model.items():
        requests = [row for row in items if row.get("step", "choice") == "choice"]
        tokens = sum(row.get("usage", {}).get("total_tokens", 0) for row in items)
        usd = sum(row.get("usd", 0) for row in items)
        seconds = sum(row.get("seconds", 0) for row in items)

        print()
        print("Модель:", model)
        print("  Строк:", len(items), "| запросов (step=choice):", len(requests))
        print("  Исходы:", dict(Counter(row["outcome"] for row in requests)))
        print("  Токенов:", tokens)
        print(f"  Цена всего: ${usd:.4f}")
        if requests:
            print(f"  Цена одного запроса: ${usd / len(requests):.6f}")
            print(f"  Секунд на запрос: {seconds / len(requests):.1f}")


if __name__ == "__main__":
    main()