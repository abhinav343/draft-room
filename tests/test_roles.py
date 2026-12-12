from draftroom.roles import assign_roles, ROLES


def p(pid, slot, items=(), d=None):
    return {"id": pid, "slot": slot, "start_items": list(items), "lane_d": d}


def test_items_and_lane_positions_decide_roles_regardless_of_slot():
    players = [
        p("a", 0, ["World Atlas", "Health Potion"], -9000),
        p("b", 1, ["Doran's Blade"], -8000),
        p("c", 2, ["Doran's Shield"], 9000),
        p("d", 3, ["Gustwalker Hatchling"], 100),
        p("e", 4, ["Doran's Ring"], 200),
    ]
    assert assign_roles(players) == {"a": "support", "b": "bot", "c": "top", "d": "jungle", "e": "mid"}


def test_missing_evidence_falls_back_to_slot_order():
    players = [p(x, i) for i, x in enumerate("abcde")]
    assert assign_roles(players) == dict(zip("abcde", ROLES))


def test_result_is_always_a_permutation_even_with_two_support_items():
    players = [
        p("a", 0, ["World Atlas"]),
        p("b", 1, ["World Atlas"]),
        p("c", 2, ["Scorchclaw Pup"]),
        p("d", 3, [], 5000),
        p("e", 4, [], -5000),
    ]
    roles = assign_roles(players)
    assert sorted(roles.values()) == sorted(ROLES)
    assert roles["c"] == "jungle"


def test_partial_lane_evidence_uses_slots_for_the_rest():
    players = [
        p("a", 0, [], 8000),
        p("b", 1, ["Mosstomper Seedling"]),
        p("c", 2, [], None),
        p("d", 3, [], None),
        p("e", 4, ["World Atlas"]),
    ]
    roles = assign_roles(players)
    assert roles["b"] == "jungle" and roles["e"] == "support"
    assert sorted(roles.values()) == sorted(ROLES)
    assert roles["a"] == "top"
