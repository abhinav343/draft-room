from draftroom.roles import ROLES, assign_roles, bot_side, game_bot_sign


def p(pid, slot, items=(), d=None, camps=0, gold=None):
    return {"id": pid, "slot": slot, "start_items": list(items), "lane_d": d, "camps": camps, "gold": gold}


EXPECTED = {"a": "top", "b": "jungle", "c": "mid", "d": "bot", "e": "support"}


def team(sign=1, support_item=True, gold=True):
    """Bot lane at d * sign > 0. Players listed in a shuffled slot order."""
    return [
        p("e", 0, ["World Atlas"] if support_item else ["Health Potion"], 2500 * sign, gold=1400 if gold else None),
        p("a", 1, ["Doran's Shield"], -9500 * sign, gold=2100 if gold else None),
        p("d", 2, ["Doran's Blade"], 9300 * sign, gold=2300 if gold else None),
        p("b", 3, [], -1500 * sign, camps=6, gold=2000 if gold else None),
        p("c", 4, ["Doran's Ring"], 150 * sign, gold=2200 if gold else None),
    ]


def test_positions_camps_and_items_decide_roles_regardless_of_slot():
    assert assign_roles(team()) == EXPECTED


def test_mirrored_map_gives_the_same_roles():
    assert assign_roles(team(-1)) == EXPECTED


def test_support_without_support_item_is_the_poorer_bot_laner():
    assert assign_roles(team(support_item=False)) == EXPECTED
    assert assign_roles(team(-1, support_item=False)) == EXPECTED


def test_roaming_support_near_the_middle_still_reads_as_bot_side():
    t = team()
    t[0]["lane_d"] = 800
    assert bot_side(t) == 1
    assert assign_roles(t) == EXPECTED


def test_unclear_split_uses_the_game_sign():
    t = team()
    t[2]["lane_d"] = 1000  # bot carry not clearly in lane: no split from this team
    assert bot_side(t) is None
    assert assign_roles(t, bot_sign=1)["a"] == "top"


def test_game_bot_sign_combines_both_teams():
    assert game_bot_sign([team(-1), team(-1)]) == -1
    t = team(-1)
    t[0]["lane_d"] = 0
    assert game_bot_sign([t, team(-1)]) == -1


def test_missing_evidence_falls_back_to_slot_order():
    players = [p(x, i) for i, x in enumerate("abcde")]
    assert assign_roles(players) == dict(zip("abcde", ROLES))


def test_result_is_always_a_permutation():
    players = [
        p("a", 0, ["World Atlas"]),
        p("b", 1, ["World Atlas"]),
        p("c", 2, [], camps=5),
        p("d", 3, [], 5000),
        p("e", 4, [], -5000),
    ]
    roles = assign_roles(players)
    assert sorted(roles.values()) == sorted(ROLES)
    assert roles["c"] == "jungle"


def test_camp_kill_tie_gives_no_camp_evidence():
    players = [p("a", 0, camps=3), p("b", 1, camps=3), p("c", 2), p("d", 3), p("e", 4)]
    assert assign_roles(players) == dict(zip("abcde", ROLES))


def test_a_sixth_listed_player_gets_no_role_instead_of_crashing():
    players = [p(x, i) for i, x in enumerate("abcdef")]
    roles = assign_roles(players)
    assert roles["f"] is None
    assert sorted(r for r in roles.values() if r) == sorted(ROLES)


def test_one_bot_laner_and_no_clear_top_does_not_crash():
    players = [
        p("a", 0, [], 9000), p("b", 1, [], 0, camps=5), p("c", 2, [], 100),
        p("d", 3, [], -1500), p("e", 4, [], -2000),
    ]
    roles = assign_roles(players, bot_sign=1)
    assert sorted(roles.values()) == sorted(ROLES)


def _game(roles_by_player):
    return {"complete": True, "teams": {
        "blue": {"players": [{"id": pid, "role": r} for pid, r in roles_by_player.items()]},
        "red": {"players": []}}}


def test_settle_roles_uses_each_players_usual_role():
    from draftroom.roles import settle_roles
    usual = {"a": "top", "b": "jungle", "c": "mid", "d": "bot", "e": "support"}
    games = [_game(usual) for _ in range(4)]
    games.append(_game({"a": "bot", "b": "jungle", "c": "mid", "d": "top", "e": "support"}))  # noisy guess
    settle_roles(games)
    assert {p["id"]: p["role"] for p in games[-1]["teams"]["blue"]["players"]} == usual


def test_settle_roles_keeps_game_guess_when_usual_roles_clash():
    from draftroom.roles import settle_roles
    games = [_game({"a": "top", "b": "jungle", "c": "mid", "d": "bot", "e": "support"}) for _ in range(3)]
    games += [_game({"x": "top", "b": "jungle", "c": "mid", "d": "bot", "e": "support"}) for _ in range(3)]
    games.append(_game({"a": "top", "x": "mid", "b": "jungle", "d": "bot", "e": "support"}))  # x and a both usually top
    settle_roles(games)
    roles = {p["id"]: p["role"] for p in games[-1]["teams"]["blue"]["players"]}
    assert sorted(roles.values()) == sorted(ROLES)
    assert roles["b"] == "jungle" and roles["d"] == "bot" and roles["e"] == "support"
