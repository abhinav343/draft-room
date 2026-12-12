import pytest

from draftroom.draft import ORDER, Draft, IllegalAction


def test_order_is_the_standard_twenty_steps():
    assert len(ORDER) == 20
    assert [o["type"] for o in ORDER[:6]] == ["ban"] * 6
    assert [o["who"] for o in ORDER[6:12]] == ["first", "second", "second", "first", "first", "second"]
    assert [o["who"] for o in ORDER[16:20]] == ["second", "first", "first", "second"]


def test_blue_first_and_red_first_drafts():
    d = Draft("blue")
    assert d.next_step() == {"n": 1, "side": "blue", "type": "ban"}
    d = Draft("red")
    assert d.next_step() == {"n": 1, "side": "red", "type": "ban"}
    d.apply("Ashe")
    assert d.next_step() == {"n": 2, "side": "blue", "type": "ban"}


def test_draft_tracks_picks_and_bans_and_ends():
    d = Draft("blue")
    champs = [f"C{i}" for i in range(20)]
    for c in champs:
        d.apply(c)
    assert d.next_step() is None
    assert d.bans("blue") == ["C0", "C2", "C4", "C13", "C15"]
    assert d.picks("blue") == ["C6", "C9", "C10", "C17", "C18"]
    with pytest.raises(IllegalAction):
        d.apply("C99")


def test_repeat_and_fearless_locked_champions_are_rejected_with_a_reason():
    d = Draft("blue", locked={"Azir"})
    d.apply("Ashe")
    with pytest.raises(IllegalAction, match="already"):
        d.apply("Ashe")
    with pytest.raises(IllegalAction, match="Fearless"):
        d.apply("Azir")


def test_unknown_champion_is_rejected_when_a_list_is_given():
    d = Draft("blue", champions={"Ashe", "Azir"})
    with pytest.raises(IllegalAction, match="unknown"):
        d.apply("Ash")
    d.apply("Ashe")


def test_available_excludes_used_and_locked():
    d = Draft("blue", locked={"Azir"}, champions={"Ashe", "Azir", "Vi"})
    d.apply("Ashe")
    assert d.available() == {"Vi"}
