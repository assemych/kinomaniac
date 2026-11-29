import argparse
import json
import os
from collections import Counter
from pathlib import Path

from dotenv import load_dotenv

import kino

QUERIES = Path(__file__).parent / "queries.json"


def journal_rows():
    if not kino.JOURNAL.exists():
        return []
    lines = kino.JOURNAL.read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines if line.strip()]


def passed(expect, outcome, ids):
    if expect.get("no_match"):
        return outcome == "no_match"
    if expect.get("must"):
        if outcome != "ok" or not set(ids) & set(expect["must"]):
            return False
    if set(ids) & set(expect.get("forbid", [])):
        return False
    return True


def main():
    load_dotenv()
    parser = argparse.ArgumentParser(description="Прогон queries.json через pick")
    parser.add_argument("--model", default=os.getenv("KINO_MODEL") or "qwen3.5:4b")
    parser.add_argument("--runs", type=int, default=1)
    args = parser.parse_args()

    films = json.loads(kino.FILMS.read_text(encoding="utf-8"))
    queries = json.loads(QUERIES.read_text(encoding="utf-8"))
    client = kino.make_client(args.model)

    before = len(journal_rows())
    outcomes = Counter()
    with_expect = 0
    passed_count = 0

    for run in range(1, args.runs + 1):
        for number, item in enumerate(queries, start=1):
            print(f"\n=== Прогон {run}, запрос {number}/{len(queries)}: {item['query']}")
            outcome, ids = kino.pick(client, args.model, item["query"], films)
            outcomes[outcome] += 1
            if "expect" in item:
                with_expect += 1
                ok = passed(item["expect"], outcome, ids)
                passed_count += ok
                print("Ожидание:", "пройдено" if ok else "НЕ пройдено")

    new_rows = journal_rows()[before:]
    aliens = sum(len(row.get("rejected") or []) for row in new_rows)

    print()
    print("Модель:", args.model)
    print("Исходы:", dict(outcomes))
    print("Чужих id поймано:", aliens)
    print(f"Пройдено: {passed_count} из {with_expect} запросов с ожиданием")


if __name__ == "__main__":
    main()