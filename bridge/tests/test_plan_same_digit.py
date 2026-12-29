"""A plan goes on after a press of a digit that the app showed already.

Windows Calculator adds up "1 + 2 +" and shows 3. The press of 3 that follows changes nothing on the screen, so a
``screen_change`` check can never hold. The plan stopped before "=", and the model cleared the entry and began again,
three times (Windows 11, 2026-12-29).
"""

import pytest

from muekwa_bridge.plan_runner import PlanRun

from .test_plan_input_own_way import Clock, Keypad

# As the driver writes them: the button is named in words, in the language of Windows, and its picture is the digit.
KEYS = "  56 button Plus, Visual label: 57\n  57 text (read-only) \n  67 button {}, Visual label: 68\n  68 text (read-only) 3\n"
FOLDED = ("Expression is 3 +", "Display is 3")
RESULT = ("Expression is 3 + 3=", "Display is 6")

THREE = {"kind": "click", "title": "Press 3", "element": 67, "label": "button Three", "expect": {"kind": "screen_change"}}
EQUALS = {"kind": "click", "title": "Press equals", "element": 4, "label": "button Equals",
          "expect": {"kind": "tree_text", "text": "Display is 6"}}


async def pressed(*steps, before=FOLDED, shows=(FOLDED, RESULT), name="Three", **options):
    steps = [step | {"label": f"button {name}"} if step["element"] == 67 else step for step in steps]
    desktop = Keypad(*shows, extra=KEYS.format(name), **options)
    desktop.lines = before
    clock = Clock()
    outcome = await PlanRun(desktop, clock=clock, sleep=clock.sleep)(
        {"app": "Keypad", "steps": list(steps), "done": True, "summary": "Done"})
    return outcome, desktop.ran


@pytest.mark.parametrize("name", ["Three", "สาม"])
async def test_the_plan_goes_on_to_equals(name):
    outcome, ran = await pressed(THREE, EQUALS, name=name)
    assert ran == ["Press 3", "Press equals"] and outcome.complete


async def test_the_model_decides_whether_the_task_is_done_as_the_press_may_be_lost():
    outcome, _ = await pressed(THREE, EQUALS)
    assert not outcome.finished
    assert "the app showed 3 before this press too" in outcome.text and "Display is 6" in outcome.text


@pytest.mark.parametrize("step,before", [
    (THREE, ("Expression is 4 +", "Display is 4")),  # the app shows another digit: the press did not arrive
    (THREE, ("Expression is 33 +", "Display is 33")),  # one more 3 would show
    (THREE, ("Expression is 1.3 +", "Display is 1.3")),
    (THREE, ("Expression is -3 +", "Display is -3")),
    (THREE | {"title": "Press plus", "element": 56, "label": "button Plus"}, FOLDED),  # no digit
])
async def test_another_press_that_changes_nothing_still_stops_the_plan(step, before):
    outcome, ran = await pressed(step, EQUALS, before=before, shows=(before, RESULT))
    assert ran == [step["title"]] and "did not hold" in outcome.text


async def test_the_digit_on_the_button_itself_is_not_what_the_app_shows():
    empty = ("Expression is", "Display is")
    _, ran = await pressed(THREE, EQUALS, before=empty, shows=(empty, RESULT))
    assert ran == ["Press 3"]


async def test_nothing_that_may_do_harm_runs_after_it():
    pay = {"kind": "click", "title": "Pay now", "element": 5, "label": "button Pay now", "expect": {"kind": "screen_change"}}
    _, ran = await pressed(THREE, pay)
    assert ran == ["Press 3"]


async def test_nothing_the_bridge_would_ask_about_runs_after_it():
    _, ran = await pressed(THREE, EQUALS, asking=("Press equals",))
    assert ran == ["Press 3"]
