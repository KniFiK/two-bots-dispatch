def xp_threshold_for_level(level: int) -> int:
    return 100 * level


def apply_order_xp(current_xp: int, current_level: int, is_self_employed: bool) -> tuple[int, int]:
    gained = 20
    if is_self_employed:
        gained = int(gained * 1.2)
    xp = current_xp + gained
    level = current_level
    while xp >= xp_threshold_for_level(level):
        xp -= xp_threshold_for_level(level)
        level += 1
    return xp, level


def self_employed_bonus_for_newcomer(level: int) -> int:
    if level <= 1:
        return int(xp_threshold_for_level(1) * 0.8)
    return 0
