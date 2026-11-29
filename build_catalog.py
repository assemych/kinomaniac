import os
import httpx
from dotenv import load_dotenv
from openai import OpenAI
import json
import re
from pathlib import Path

HERE = Path(__file__).parent
# Мировые фильмы. Год и длительность в комментариях для справки,
# в каталог они пойдут из OMDb.
IMDB_IDS = [
    # «Как Интерстеллар»: сам он и похожие по духу, но НЕ про космос
    "tt0816692",   # Интерстеллар, 2014, 169 мин (космос)
    "tt1375666",   # Начало, 2010, 148 мин
    "tt6723592",   # Довод, 2020, 150 мин
    "tt2543164",   # Прибытие, 2016, 116 мин
    "tt0088763",   # Назад в будущее, 1985, 115 мин
    "tt0338013",   # Вечное сияние чистого разума, 2004, 104 мин

    # Космос, чтобы было что отсекать в запросах «не про космос»
    "tt3659388",   # Марсианин, 2015, 141 мин
    "tt0069293",   # Солярис, 1972, 160 мин
    "tt0133093",   # Матрица, 1999, 136 мин (фантастика, не космос)

    # Мультфильмы
    "tt0245429",   # Унесённые призраками, 2001, 125 мин (японский)
    "tt0096283",   # Мой сосед Тоторо, 1988, 86 мин (японский)
    "tt0110357",   # Король Лев, 1994, 88 мин
    "tt2380307",   # Тайна Коко, 2017, 109 мин
    "tt1049413",   # Вверх, 2009, 96 мин
    "tt0910970",   # ВАЛЛ·И, 2008, 98 мин (мультфильм ПРО космос)
    "tt0114709",   # История игрушек, 1995, 80 мин

    # Ужасы, для запросов «без ужасов»
    "tt0081505",   # Сияние, 1980
    "tt5052448",   # Прочь, 2017, 104 мин
    "tt0054215",   # Психо, 1960, 109 мин
    "tt0078748",   # Чужой, 1979, 117 мин (ужасы В космосе)

    # Комедии
    "tt0099785",   # Один дома, 1990, 103 мин
    "tt0458352",   # Дьявол носит Prada, 2006, 109 мин
    "tt2278388",   # Отель «Гранд Будапешт», 2014, 99 мин
    "tt1675434",   # 1+1, 2011, 112 мин (французский)
    "tt0211915",   # Амели, 2001, 122 мин (французский)

    # Драмы и классика
    "tt0111161",   # Побег из Шоушенка, 1994, 142 мин
    "tt0109830",   # Форрест Гамп, 1994, 142 мин
    "tt0050083",   # 12 разгневанных мужчин, 1957, 95 мин
    "tt0047478",   # Семь самураев, 1954, 207 мин (японский, самый длинный)
    "tt0046250",   # Римские каникулы, 1953, 118 мин
    "tt0108052",   # Список Шиндлера, 1993, 195 мин
    "tt15398776",  # Оппенгеймер, 2023 (биография, самый свежий)

    # Мелодрамы и мюзикл
    "tt0120338",   # Титаник, 1997, 194 мин
    "tt3783958",   # Ла-Ла Ленд, 2016, 128 мин

    # Криминал и триллеры
    "tt0068646",   # Крёстный отец, 1972, 175 мин
    "tt0110912",   # Криминальное чтиво, 1994, 154 мин
    "tt6751668",   # Паразиты, 2019, 132 мин (корейский)
    "tt0457430",   # Лабиринт фавна, 2006, 119 мин (испанский)

    # Советское и русское кино
    "tt0118767",   # Брат, 1997, 95 мин
    "tt0079579",   # Москва слезам не верит, 1980, 140 мин
    "tt0073179",   # Ирония судьбы, или С лёгким паром!, 1976, 184 мин
]

# Новые казахстанские фильмы (5 из films_kz_example.json добавим отдельно)
KZ_IMDB_IDS = [
    "tt0436854",   # Тюльпан, 2008, 100 мин
    "tt0374089",   # Кочевник, 2005, 122 мин
    "tt0416044",   # Монгол, 2007, 120 мин (монгольский язык)
    "tt8305116",   # Айка, 2018, 114 мин
    "tt2522082",   # В ожидании моря, 2012, 103 мин
    "tt4564526",   # Аманат, 2016, 127 мин
]

# Словари перевода OMDb → каталог (REQ-D2)
GENRES = {
    "Action": "боевик",
    "Adventure": "приключения",
    "Animation": "мультфильм",
    "Biography": "биография",
    "Comedy": "комедия",
    "Crime": "криминал",
    "Drama": "драма",
    "Family": "семейный",
    "Fantasy": "фэнтези",
    "History": "исторический",
    "Horror": "ужасы",
    "Music": "музыка",
    "Mystery": "детектив",
    "Romance": "мелодрама",
    "Sci-Fi": "фантастика",
    "Thriller": "триллер",
    "War": "военный",
}

COUNTRIES = {
    "Belgium": "Бельгия",
    "Canada": "Канада",
    "China": "Китай",
    "France": "Франция",
    "Germany": "Германия",
    "Hong Kong": "Гонконг",
    "Hungary": "Венгрия",
    "Italy": "Италия",
    "Japan": "Япония",
    "Jordan": "Иордания",
    "Kazakhstan": "Казахстан",
    "Mexico": "Мексика",
    "Mongolia": "Монголия",
    "Poland": "Польша",
    "Russia": "Россия",
    "South Korea": "Южная Корея",
    "Soviet Union": "СССР",
    "Spain": "Испания",
    "Switzerland": "Швейцария",
    "Tajikistan": "Таджикистан",
    "United Kingdom": "Великобритания",
    "United States": "США",
}

LANGUAGES = {
    "Cantonese": "кантонский",
    "Dutch": "нидерландский",
    "English": "английский",
    "French": "французский",
    "German": "немецкий",
    "Hebrew": "иврит",
    "Italian": "итальянский",
    "Japanese": "японский",
    "Kazakh": "казахский",
    "Korean": "корейский",
    "Kyrgyz": "киргизский",
    "Latin": "латынь",
    "Mandarin": "китайский",
    "Mongolian": "монгольский",
    "Norwegian": "норвежский",
    "Polish": "польский",
    "Russian": "русский",
    "Spanish": "испанский",
    "Swahili": "суахили",
    "Swedish": "шведский",
    "Ukrainian": "украинский",
    "Xhosa": "коса",
    "Zulu": "зулу",
}

# Русские названия из Wikidata (OMDb даёт только английские)
RU_TITLES = {
    "tt0816692": "Интерстеллар",
    "tt1375666": "Начало",
    "tt6723592": "Довод",
    "tt2543164": "Прибытие",
    "tt0088763": "Назад в будущее",
    "tt0338013": "Вечное сияние чистого разума",
    "tt3659388": "Марсианин",
    "tt0069293": "Солярис",
    "tt0133093": "Матрица",
    "tt0245429": "Унесённые призраками",
    "tt0096283": "Мой сосед Тоторо",
    "tt0110357": "Король Лев",
    "tt2380307": "Тайна Коко",
    "tt1049413": "Вверх",
    "tt0910970": "ВАЛЛ-И",
    "tt0114709": "История игрушек",
    "tt0081505": "Сияние",
    "tt5052448": "Прочь",
    "tt0054215": "Психо",
    "tt0078748": "Чужой",
    "tt0099785": "Один дома",
    "tt0458352": "Дьявол носит Prada",
    "tt2278388": "Отель «Гранд Будапешт»",
    "tt1675434": "1+1",
    "tt0211915": "Амели",
    "tt0111161": "Побег из Шоушенка",
    "tt0109830": "Форрест Гамп",
    "tt0050083": "12 разгневанных мужчин",
    "tt0047478": "Семь самураев",
    "tt0046250": "Римские каникулы",
    "tt0108052": "Список Шиндлера",
    "tt15398776": "Оппенгеймер",
    "tt0120338": "Титаник",
    "tt3783958": "Ла-Ла Ленд",
    "tt0068646": "Крёстный отец",
    "tt0110912": "Криминальное чтиво",
    "tt6751668": "Паразиты",
    "tt0457430": "Лабиринт фавна",
    "tt0118767": "Брат",
    "tt0079579": "Москва слезам не верит",
    "tt0073179": "Ирония судьбы, или С лёгким паром!",
    "tt0436854": "Тюльпан",
    "tt0374089": "Кочевник",
    "tt0416044": "Монгол",
    "tt8305116": "Айка",
    "tt2522082": "В ожидании моря",
    "tt4564526": "Аманат",
}


def fetch_omdb(imdb_id):
    key = os.getenv("OMDB_API_KEY")
    for attempt in range(3):
        try:
            response = httpx.get(
                "https://www.omdbapi.com/",
                params={"i": imdb_id, "apikey": key},
                timeout=30,
            )
            break
        except httpx.TransportError:
            if attempt == 2:
                raise
            print("  OMDb не ответил, пробую ещё раз")
    data = response.json()
    if data.get("Response") != "True":
        raise ValueError(f"OMDb: {data.get('Error')}")
    return data


WIKIDATA = "https://query.wikidata.org/sparql"


def fetch_wikidata_years(imdb_ids):
    values = " ".join(f'"{imdb_id}"' for imdb_id in imdb_ids)
    query = f"""
SELECT ?imdb (MIN(YEAR(?date)) AS ?year) WHERE {{
  VALUES ?imdb {{ {values} }}
  ?film wdt:P345 ?imdb ;
        wdt:P577 ?date .
}}
GROUP BY ?imdb
"""
    response = httpx.get(
        WIKIDATA,
        params={"query": query},
        headers={
            "Accept": "application/sparql-results+json",
            "User-Agent": "kino-catalog/0.1 (course project)",
        },
        timeout=60,
    )
    response.raise_for_status()
    years = {}
    for row in response.json()["results"]["bindings"]:
        years[row["imdb"]["value"]] = int(row["year"]["value"])
    missing = [imdb_id for imdb_id in imdb_ids if imdb_id not in years]
    if missing:
        raise ValueError(f"Wikidata: нет года для {missing}")
    return years

def parse_minutes(runtime):
    return int(runtime.split()[0])


def translate_list(text, table):
    return [table[word] for word in text.split(", ")]


# Латинские буквы, которые выглядят как русские
LOOKALIKES = str.maketrans("aceopxyABCEHKMOPTX", "асеорхуАВСЕНКМОРТХ")


def fix_letters(text):
    # Чинит слова, где кириллица смешана с похожими латинскими буквами: «Ондaс» → «Ондас»
    def fix(match):
        word = match.group()
        if re.search("[А-Яа-яЁё]", word):
            return word.translate(LOOKALIKES)
        return word
    return re.sub(r"\w+", fix, text)

def describe(client, model, title, plot):     
    response = client.chat.completions.create(
        model=model,                     
        messages=[
            {
                "role": "system",
                "content": (
                    "Ты пишешь короткие описания фильмов для каталога. "
                    "Ответ: 1–2 предложения по-русски, без названия фильма в начале и без спойлеров. "
                    "Используй только то, что есть в сюжете, ничего не добавляй от себя."
                ),
            },
            {"role": "user", "content": f"Фильм: {title}\nСюжет (по-английски): {plot}"},
        ],
        reasoning_effort="none",
    )
    return fix_letters(response.choices[0].message.content.strip()) 


def make_film(client, model, film_id, imdb_id, years):
    data = fetch_omdb(imdb_id)
    title = RU_TITLES[imdb_id]
    return {
        "id": film_id,
        "title": title,
        "year": years[imdb_id],
        "minutes": parse_minutes(data["Runtime"]),
        "genres": translate_list(data["Genre"], GENRES),
        "countries": translate_list(data["Country"], COUNTRIES),
        "languages": translate_list(data["Language"], LANGUAGES),
        "description": describe(client, model, title, data["Plot"]),
        "source": f"https://www.imdb.com/title/{imdb_id}/",
    }


def validate(films):
    assert 40 <= len(films) <= 60, f"фильмов {len(films)}, а нужно 40–60"

    ids = [film["id"] for film in films]
    assert len(ids) == len(set(ids)), "есть повторяющиеся id"

    kz = [film for film in films if "Казахстан" in film["countries"]]
    assert len(kz) >= 5, f"казахстанских {len(kz)}, а нужно ≥ 5"

    types = {
        "id": str, "title": str, "year": int, "minutes": int,
        "genres": list, "countries": list, "languages": list, "description": str,
    }
    for film in films:
        for field, kind in types.items():
            assert isinstance(film.get(field), kind), f"{film.get('id')}: поле {field} не {kind.__name__}"
        assert film.get("source"), f"{film['id']}: нет source"
        for word in re.findall(r"\w+", film["title"] + " " + film["description"]):
            mixed = re.search("[A-Za-z]", word) and re.search("[А-Яа-яЁё]", word)
            assert not mixed, f"{film['id']}: слово «{word}» смешивает латиницу и кириллицу"


if __name__ == "__main__":
    load_dotenv()
    client = OpenAI()                          
    model = "gpt-6-luna"
    years = fetch_wikidata_years(IMDB_IDS + KZ_IMDB_IDS)         
    films = []

    # 1) Мировые фильмы: f-001, f-002, ...
    for number, imdb_id in enumerate(IMDB_IDS, start=1):
        film_id = f"f-{number:03d}"
        print(film_id, RU_TITLES[imdb_id])
        films.append(make_film(client, model, film_id, imdb_id, years))

    # 2) Пять казахстанских из примера, как есть: kz-01 ... kz-05
    example = json.loads((HERE / "films_kz_example.json").read_text(encoding="utf-8"))
    films.extend(example)

    # 3) Новые казахстанские: kz-06, kz-07, ...
    for number, imdb_id in enumerate(KZ_IMDB_IDS, start=len(example) + 1):
        film_id = f"kz-{number:02d}"
        print(film_id, RU_TITLES[imdb_id])
        films.append(make_film(client, model, film_id, imdb_id, years))

    validate(films)
    text = json.dumps(films, ensure_ascii=False, indent=2)
    (HERE / "films.json").write_text(text + "\n", encoding="utf-8")
    print("Сохранено фильмов:", len(films))