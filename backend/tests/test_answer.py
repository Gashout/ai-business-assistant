"""
Tests for answer.py - again with a FAKE Gemini, so no cost and no internet.

Run only these tests:   pytest tests/test_answer.py -v
"""

from app.answer import I_DONT_KNOW, SYSTEM_PROMPT, TRY_AGAIN, answer_question, build_prompt


class FakeInteraction:
    def __init__(self, text):
        self.output_text = text


class FakeInteractions:
    def __init__(self):
        self.calls = []

    def create(self, model, system_instruction, input, timeout=None):
        self.calls.append({"model": model, "system_instruction": system_instruction, "input": input, "timeout": timeout})
        return FakeInteraction("  On Saturday we are open from 8am to 4pm.  ")


class FakeClient:
    def __init__(self):
        self.interactions = FakeInteractions()


# ---------- Your challenge: the rules ----------

def test_rules_are_written():
    assert len(SYSTEM_PROMPT.strip()) > 50, "Write your rules in SYSTEM_PROMPT!"


def test_rules_say_use_only_the_context():
    assert "only" in SYSTEM_PROMPT.lower()


def test_rules_say_what_to_do_when_unknown():
    assert "don't have" in SYSTEM_PROMPT.lower() or "do not have" in SYSTEM_PROMPT.lower()


# ---------- How the answer is built ----------

def test_build_prompt_numbers_the_chunks_and_adds_the_question():
    prompt = build_prompt("When are you open?", ["Open 7am to 6pm", "Delivery is 15,000 IDR"])

    assert "[1] Open 7am to 6pm" in prompt
    assert "[2] Delivery is 15,000 IDR" in prompt
    assert "Customer question: When are you open?" in prompt
    assert prompt.endswith("Reply in the same language as the customer question above.")


def test_answer_uses_gemini_and_cleans_spaces():
    client = FakeClient()
    answer = answer_question("When are you open on Saturday?", ["Saturday 8am to 4pm"], client=client)

    assert answer == "On Saturday we are open from 8am to 4pm."
    assert len(client.interactions.calls) == 1


def test_no_chunks_means_i_dont_know_without_calling_ai():
    client = FakeClient()
    answer = answer_question("What is your WiFi password?", [], client=client)

    assert answer == I_DONT_KNOW
    assert client.interactions.calls == []  # no AI call, no cost, no invented answer


# ---------- Timeout and fallback ----------

class SlowInteractions:
    def create(self, **kwargs):
        raise TimeoutError("Gemini took too long")


class SlowClient:
    def __init__(self):
        self.interactions = SlowInteractions()


def test_gemini_call_has_a_timeout():
    client = FakeClient()
    answer_question("When are you open?", ["Open 7am"], client=client)

    assert client.interactions.calls[0]["timeout"] is not None


def test_slow_or_broken_gemini_gives_a_polite_message():
    answer = answer_question("When are you open?", ["Open 7am"], client=SlowClient())

    assert answer == TRY_AGAIN  # no crash, no endless wait


# ---------- Backup model ----------

class BusyThenOkInteractions:
    """The main model is busy (503). The backup model answers."""

    def __init__(self):
        self.models_tried = []

    def create(self, model, **kwargs):
        self.models_tried.append(model)
        if len(self.models_tried) == 1:
            raise RuntimeError("503 - model is currently experiencing high demand")
        return FakeInteraction("We open at 7am.")


class BusyThenOkClient:
    def __init__(self):
        self.interactions = BusyThenOkInteractions()


def test_backup_model_answers_when_main_model_is_busy():
    client = BusyThenOkClient()
    answer = answer_question("When do you open?", ["Open 7am"], client=client)

    assert answer == "We open at 7am."
    assert len(client.interactions.models_tried) == 2  # main failed, backup worked
    assert client.interactions.models_tried[0] != client.interactions.models_tried[1]
