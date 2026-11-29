import argparse
import json
import os
from pathlib import Path

from dotenv import load_dotenv
from pydantic import BaseModel

import kino

MEMORY = Path(__file__).parent / "memory.jsonl"
TOLERANCE = 5  # минут: разные версии фильма могут чуть отличаться по длине


class Facts(BaseModel):
    year: int
    minutes: int


def ask(client, model, title):
    completion = client.chat.completions.parse(
        model=model,
        messages=[
            {"role": "system", "content": (
                "Ты знаток кино. Назови год выхода фильма (первая премьера) и его "
                "длительность в минутах. Отвечай по памяти, даже если не уверен."
            )},
            {"role": "user", "content": f"Фильм: «{title}»"},
        ],
        response_format=Facts,
        reasoning_effort="none",
    )
    return completion.choices[0].message.parsed


def main():
    load_dotenv()
    parser = argparse.ArgumentParser(description="Опыт: что модель помнит о фильмах без каталога")
    parser.add_argument("--model", default=os.getenv("KINO_MODEL") or "qwen3.5:4b")
    args = parser.parse_args()

    films = json.loads(kino.FILMS.read_text(encoding="utf-8"))
    sample = films[::5][:10]  # каждый пятый фильм: разные годы, жанры и страны
    client = kino.make_client(args.model)

    year_errors = 0
    minute_errors = 0
    for film in sample:
        facts = ask(client, args.model, film["title"])
        year_ok = facts.year == film["year"]
        minutes_ok = abs(facts.minutes - film["minutes"]) <= TOLERANCE
        year_errors += not year_ok
        minute_errors += not minutes_ok
        print(f"{'✅' if year_ok else '❌'} {facts.year} (в каталоге {film['year']})   "
              f"{'✅' if minutes_ok else '❌'} {facts.minutes} мин (в каталоге {film['minutes']})   "
              f"{film['title']}")
        row = {
            "model": args.model, "id": film["id"], "title": film["title"],
            "model_year": facts.year, "catalog_year": film["year"],
            "model_minutes": facts.minutes, "catalog_minutes": film["minutes"],
        }
        with open(MEMORY, "a", encoding="utf-8") as file:
            file.write(json.dumps(row, ensure_ascii=False) + "\n")

    print()
    print("Модель:", args.model)
    print(f"Расхождений по году: {year_errors} из {len(sample)}")
    print(f"Расхождений по длительности (больше {TOLERANCE} мин): {minute_errors} из {len(sample)}")


if __name__ == "__main__":
    main()