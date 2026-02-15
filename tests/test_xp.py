from core.services.xp import apply_order_xp, self_employed_bonus_for_newcomer


def test_self_employed_bonus():
    assert self_employed_bonus_for_newcomer(1) == 80


def test_apply_order_xp_levels_up():
    xp, level = apply_order_xp(95, 1, False)
    assert level == 2
    assert xp == 15
