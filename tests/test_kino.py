import json
from types import SimpleNamespace

import httpx
import openai
import pytest

import kino

MODEL = "fake-model"
REQUEST = httpx.Request("POST", "http://test.local/v1/chat/completions")

FILMS = [
    {"id": "f-001", "title": "Тестовый фильм один", "year": 2001, "minutes": 101,
     "genres": ["драма"], "countries": ["США"], "languages": ["английский"],
     "description": "Описание первого.", "source": "https://example.com/1"},
    {"id": "f-002", "title": "Тестовый фильм два", "year": 2002, "minutes": 102,
     "genres": ["комедия"], "countries": ["Франция"], "languages": ["французский"],
     "description": "Описание второго.", "source": "https://example.com/2"},
    {"id": "f-003", "title": "Тестовый фильм три", "year": 2003, "minutes": 103,
     "genres": ["ужасы"], "countries": ["Япония"], "languages": ["японский"],
     "description": "Описание третьего.", "source": "https://example.com/3"},
    {"id": "f-004", "title": "Тестовый фильм четыре", "year": 2004, "minutes": 104,
     "genres": ["драма"], "countries": ["Казахстан"], "languages": ["казахский"],
     "description": "Описание четвёртого.", "source": "https://example.com/4"},
]


# ---------- заглушка клиента ----------

def fake_completion(parsed=None, refusal=None):
    usage = SimpleNamespace(prompt_tokens=100, completion_tokens=10, total_tokens=110)
    message = SimpleNamespace(parsed=parsed, refusal=refusal)
    return SimpleNamespace(choices=[SimpleNamespace(message=message)], usage=usage)


class FakeClient:
    """Повторяет client.chat.completions.parse(...) без сети."""

    def __init__(self, answer=None, error=None, refusal=None):
        self.answer = answer
        self.error = error
        self.refusal = refusal
        self.calls = []
        self.chat = SimpleNamespace(completions=SimpleNamespace(parse=self.parse))

    def parse(self, **kwargs):
        self.calls.append(kwargs)
        if self.error is not None:
            raise self.error
        parsed = None if self.answer is None else kino.Choice.model_validate(self.answer)
        return fake_completion(parsed, self.refusal)


def answer(*ids, status="ok"):
    return {"status": status, "reason": "тест",
            "picks": [{"film_id": i, "why": "тест"} for i in ids]}


# ---------- фикстура: журнал во временный файл ----------

@pytest.fixture
def journal(tmp_path, monkeypatch):
    path = tmp_path / "calls.jsonl"
    monkeypatch.setattr(kino, "JOURNAL", path)
    return path


def rows(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


# ---------- обязательные тесты (REQ-T2) ----------

def test_alien_id_is_rejected(journal, capsys):
    client = FakeClient(answer("f-001", "f-00142"))
    assert kino.pick(client, MODEL, "запрос", FILMS) == ("invalid", [])
    assert rows(journal)[-1]["rejected"] == ["f-00142"]
    assert "Тестовый фильм один" not in capsys.readouterr().out


def test_duplicate_is_shown_once(journal, capsys):
    client = FakeClient(answer("f-002", "f-002"))
    assert kino.pick(client, MODEL, "запрос", FILMS) == ("ok", ["f-002"])
    assert capsys.readouterr().out.count("Тестовый фильм два") == 1


def test_no_match_returns_empty(journal):
    client = FakeClient(answer(status="no_match"))
    assert kino.pick(client, MODEL, "запрос", FILMS) == ("no_match", [])


# ---------- дополнительные тесты (REQ-T3) ----------

def test_ok_prints_film_from_catalog(journal, capsys):
    client = FakeClient(answer("f-003", "f-001"))
    assert kino.pick(client, MODEL, "запрос", FILMS) == ("ok", ["f-003", "f-001"])
    out = capsys.readouterr().out
    for text in ["Тестовый фильм три", "2003", "103", "Описание третьего."]:
        assert text in out
    assert out.index("Тестовый фильм три") < out.index("Тестовый фильм один")


def test_more_than_three_is_cut_to_three(journal):
    client = FakeClient(answer("f-001", "f-002", "f-003", "f-004"))
    assert kino.pick(client, MODEL, "запрос", FILMS) == ("ok", ["f-001", "f-002", "f-003"])


def test_ok_with_empty_picks_is_no_match(journal):
    client = FakeClient(answer(status="ok"))
    assert kino.pick(client, MODEL, "запрос", FILMS) == ("no_match", [])


def test_refusal(journal):
    client = FakeClient(refusal="Не могу.")
    assert kino.pick(client, MODEL, "запрос", FILMS) == ("refusal", [])


@pytest.mark.parametrize("error, outcome", [
    (openai.APIConnectionError(request=REQUEST), "no_connection"),
    (openai.APIStatusError("ошибка", response=httpx.Response(503, request=REQUEST), body=None), "error_503"),
    (openai.LengthFinishReasonError(completion=fake_completion()), "length"),
])
def test_errors_do_not_crash(journal, error, outcome):
    client = FakeClient(error=error)
    assert kino.pick(client, MODEL, "запрос", FILMS) == (outcome, [])
    assert rows(journal)[-1]["outcome"] == outcome


def test_answer_not_by_schema_is_invalid(journal):
    client = FakeClient({"status": "ok", "reason": "", "picks": "не список"})
    assert kino.pick(client, MODEL, "запрос", FILMS) == ("invalid", [])


def test_journal_row_per_call(journal):
    kino.pick(FakeClient(answer("f-001")), MODEL, "первый", FILMS)
    kino.pick(FakeClient(error=openai.APIConnectionError(request=REQUEST)), MODEL, "второй", FILMS)
    lines = rows(journal)
    assert len(lines) == 2
    assert all(line["model"] == MODEL for line in lines)
    assert lines[0]["request"]["query"] == "первый"


def test_prompt_has_catalog_without_source(journal):
    films_before = json.dumps(FILMS)
    client = FakeClient(answer("f-001"))
    kino.pick(client, MODEL, "мой запрос", FILMS)
    prompt = client.calls[0]["messages"][1]["content"]
    assert "<запрос>мой запрос</запрос>" in prompt
    assert '"Тестовый фильм четыре"' in prompt
    assert "example.com" not in prompt
    assert json.dumps(FILMS) == films_before