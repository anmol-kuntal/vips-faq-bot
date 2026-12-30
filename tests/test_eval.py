from unittest.mock import Mock

import bot
from eval import run_eval


def test_cache_rejects_legacy_and_rescores_saved_answers(tmp_path, monkeypatch):
    monkeypatch.setattr(run_eval, "CACHE_FILE", tmp_path / "cache.json")
    monkeypatch.setattr(run_eval, "PAUSE", 0)
    model = Mock(return_value="75%")
    monkeypatch.setattr(bot, "answer", model)
    case = dict(id=1, question="Attendance?", category="normal", must_include=["75"])
    cache = {"v3:1": "outdated"}
    assert run_eval.run("v3", [case], cache)[0]["passed"]
    case["must_include"] = ["80"]
    assert not run_eval.run("v3", [case], run_eval.load_cache())[0]["passed"]
    model.assert_called_once_with("Attendance?", "v3")


def test_cache_tracks_generation_inputs(monkeypatch):
    case = dict(id=1, question="Fees?")
    monkeypatch.setattr(bot, "MODELS", ["first", "second"])

    def key():
        return run_eval.cache_key(case, "v3")

    keys = [key()]
    case["question"] = "Late fees?"
    keys.append(key())
    bot.MODELS.reverse()
    keys.append(key())
    monkeypatch.setitem(bot.PROMPTS, "v3", bot.PROMPTS["v3"] + " Be brief.")
    keys.append(key())
    monkeypatch.setattr(bot, "KNOWLEDGE_BASE", "Updated facts")
    keys.append(key())
    assert len(set(keys)) == 5
