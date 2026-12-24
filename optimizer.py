# -*- coding: utf-8 -*-
"""按 cost、助战礼装和固定编队，计算羁绊最高的从者与礼装组合。"""

from __future__ import annotations

import math
from typing import Any


PARTY_SIZE = 5
SLOT_COUNT = 6
RESULT_LIMIT = 8
BOND15_RATE = 0.25
NEG = -10**18


def _match_groups(traits: set[int], groups: list[list[int]]) -> bool:
    if not groups:
        return True
    return any(all(trait in traits for trait in group) for group in groups)


def _servant_bond(base: int, pos_rate: float, ce_rate: float, bond15_count: int, flat: int) -> int:
    pos_bonus = math.floor(base * pos_rate)
    gained = math.floor((base + pos_bonus) * (1.0 + ce_rate + BOND15_RATE * bond15_count))
    return gained + flat


def _slot_rates(support_front: bool) -> list[float]:
    if support_front:
        return [0.24, 0.24, 0.04, 0.04, 0.04]
    return [0.20, 0.20, 0.20, 0.0, 0.0]


def _own_pos_rate(index: int, support_index: int) -> float:
    if index == support_index:
        return 0.0
    if support_index < 3:
        return 0.24 if index < 3 else 0.04
    return 0.20 if index < 3 else 0.0


def _normalize_ce(ce: dict[str, Any]) -> dict[str, Any]:
    item = dict(ce)
    item["rate"] = float(item.get("rate") or 0)
    item["supportRate"] = float(item.get("supportRate") or item["rate"] or 0)
    item["flat"] = int(item.get("flat") or 0)
    item["groups"] = item.get("groups") or []
    item["cost"] = int(item.get("cost") or 0)
    item["traitText"] = item.get("traitText") or ("全体从者" if item.get("bond") else "无羁绊加成")
    item["face"] = item.get("face") or ""
    if "rewardCe" in item:
        item["rewardCe"] = bool(item.get("rewardCe"))
    else:
        item["rewardCe"] = bool(item.get("bond") or item["rate"] > 0 or item["flat"] > 0)
    return item


def _is_reward_ce(ce: dict[str, Any]) -> bool:
    return bool(ce.get("rewardCe"))


def _slot_ce_cost(ces: list[dict[str, Any]], grand: bool) -> int:
    if not ces:
        return 0
    if not grand:
        return sum(int(ce["cost"]) for ce in ces)
    # 冠位可额外装备一张报酬提升礼装，这张不占队伍 cost。
    if len(ces) == 1:
        return 0 if _is_reward_ce(ces[0]) else int(ces[0]["cost"])
    return int(ces[0]["cost"])


def _assign_own_ces(
    fixed_ce_slots: dict[int, list[dict[str, Any]]],
    extra_ces: list[dict[str, Any]],
    own_slot_indexes: list[int],
    own_grand_index: int | None,
) -> tuple[dict[int, list[dict[str, Any]]], int]:
    slot_ces = {index: list(fixed_ce_slots.get(index) or []) for index in own_slot_indexes}
    extras = list(extra_ces)
    reserved = None
    if own_grand_index is not None and len(slot_ces.get(own_grand_index) or []) < 2:
        reward_extras = [ce for ce in extras if _is_reward_ce(ce)]
        if reward_extras:
            reserved = max(reward_extras, key=lambda ce: (int(ce["cost"]), -int(ce["collectionNo"])))
            extras = [ce for ce in extras if ce is not reserved]
    for index in own_slot_indexes:
        while len(slot_ces[index]) < 1 and extras:
            slot_ces[index].append(extras.pop(0))
    if reserved is not None and own_grand_index is not None:
        slot_ces[own_grand_index].append(reserved)
    ce_cost = 0
    for index in own_slot_indexes:
        ce_cost += _slot_ce_cost(slot_ces[index], index == own_grand_index)
    return slot_ces, ce_cost


class _ServantView:
    def __init__(self, servant: dict[str, Any], ces: list[dict[str, Any]], rates: list[float]):
        self.raw = servant
        self.forms = servant["forms"]
        self.masks = []
        for form in self.forms:
            traits = set(form["traits"])
            mask = 0
            for index, ce in enumerate(ces):
                # 无礼绊效果的礼装不参与加成匹配。
                if float(ce.get("rate") or 0) <= 0 and int(ce.get("flat") or 0) <= 0:
                    continue
                if _match_groups(traits, ce["groups"]):
                    mask |= 1 << index
            self.masks.append(mask)
        self.rates = rates

    def best(self, selected_mask: int) -> tuple[int, float]:
        best_index = 0
        best_rate = -1.0
        for index, form_mask in enumerate(self.masks):
            bits = form_mask & selected_mask
            rate = 0.0
            cursor = bits
            while cursor:
                bit = cursor & -cursor
                rate += self.rates[bit.bit_length() - 1]
                cursor ^= bit
            if rate > best_rate:
                best_rate = rate
                best_index = index
        return best_index, best_rate


def _gains_bond(servant: dict[str, Any]) -> bool:
    return bool(servant.get("gainsBond", True)) and not servant.get("maxBond")


def _bonus_sources(
    form: dict[str, Any],
    catalog: list[dict[str, Any]],
    selected_mask: int,
) -> list[dict[str, Any]]:
    traits = set(form.get("traits") or [])
    sources = []
    for index, ce in enumerate(catalog):
        if not (selected_mask & (1 << index)):
            continue
        rate = float(ce.get("rate") or 0)
        flat = int(ce.get("flat") or 0)
        if rate <= 0 and flat <= 0:
            sources.append(
                {
                    "collectionNo": ce["collectionNo"],
                    "name": ce["name"],
                    "support": bool(ce.get("onSupport")),
                    "matched": False,
                    "rate": 0.0,
                    "flat": 0,
                    "traitText": ce.get("traitText") or "无羁绊加成",
                    "reason": "这张礼装没有羁绊加成，只占用 cost。",
                }
            )
            continue
        matched = _match_groups(traits, ce.get("groups") or [])
        sources.append(
            {
                "collectionNo": ce["collectionNo"],
                "name": ce["name"],
                "support": bool(ce.get("onSupport")),
                "matched": matched,
                "rate": rate if matched else 0.0,
                "flat": flat if matched else 0,
                "traitText": ce.get("traitText") or "全体从者",
                "reason": "当前形态满足条件。" if matched else "当前形态不满足这张礼装的特性条件。",
            }
        )
    return sources


def _party_details(
    base: int,
    views: list[_ServantView],
    selected_mask: int,
    support_front: bool,
    flat: int,
    catalog: list[dict[str, Any]] | None = None,
) -> tuple[int, list[dict[str, Any]]]:
    bond15_count = sum(1 for view in views if view.raw.get("maxBond"))
    scored = []
    for view in views:
        form_index, ce_rate = view.best(selected_mask)
        gains = _gains_bond(view.raw)
        scored.append(
            {
                "view": view,
                "form": view.forms[form_index],
                "ceRate": ce_rate if gains else 0.0,
                "gains": gains,
            }
        )
    locked = all(getattr(item["view"], "posRate", None) is not None for item in scored)
    if locked:
        for item in scored:
            item["posRate"] = float(item["view"].posRate) if item["gains"] else 0.0
            slot_index = getattr(item["view"], "slotIndex", 5)
            item["row"] = "前排" if slot_index < 3 else "后排"
            item["slotIndex"] = slot_index
    else:
        earners = [item for item in scored if item["gains"]]
        earners.sort(key=lambda item: (-item["ceRate"], -int(item["view"].raw["cost"]), item["view"].raw["collectionNo"]))
        slots = _slot_rates(support_front)
        front_cut = 0.24 if support_front else 0.20
        for index, item in enumerate(earners):
            item["posRate"] = slots[index] if index < len(slots) else 0.0
            item["row"] = "前排" if item["posRate"] >= front_cut else "后排"
        for item in scored:
            if item["gains"]:
                continue
            item["posRate"] = 0.0
            item["row"] = "后排"

    total = 0
    details = []
    for item in scored:
        bond = 0
        if item["gains"]:
            bond = _servant_bond(base, item["posRate"], item["ceRate"], bond15_count, flat)
            total += bond
        servant = item["view"].raw
        pos_bonus = math.floor(base * item["posRate"]) if item["gains"] else 0
        bond15_rate = BOND15_RATE * bond15_count
        sources = _bonus_sources(item["form"], catalog or [], selected_mask) if catalog else []
        details.append(
            {
                "id": servant["id"],
                "collectionNo": servant["collectionNo"],
                "name": servant["name"],
                "className": servant.get("className") or "",
                "classLabel": servant["classLabel"],
                "rarity": servant["rarity"],
                "cost": servant["cost"],
                "face": item["form"].get("face") or servant["face"],
                "formLabel": item["form"]["label"],
                "row": item["row"],
                "slotIndex": item.get("slotIndex"),
                "ceRate": round(item["ceRate"] * 100, 1),
                "posRate": round(item["posRate"] * 100, 1),
                "bond": bond,
                "maxBond": bool(servant.get("maxBond")),
                "gainsBond": item["gains"],
                "breakdown": {
                    "baseBond": base,
                    "posRate": round(item["posRate"] * 100, 1),
                    "posBonus": pos_bonus,
                    "afterPos": base + pos_bonus,
                    "ceRate": round(item["ceRate"] * 100, 1),
                    "bond15Count": bond15_count,
                    "bond15Rate": round(bond15_rate * 100, 1),
                    "flat": flat if item["gains"] else 0,
                    "gainsBond": item["gains"],
                    "sources": sources,
                },
            }
        )
    details.sort(key=lambda item: (0 if item["row"] == "前排" else 1, -item["bond"], item["collectionNo"]))
    return total, details


def _select_party(
    fixed_views: list[_ServantView],
    pool_views: list[_ServantView],
    remain_slots: int,
    budget: int,
    selected_mask: int,
    base: int,
    support_front: bool,
    bond15_count: int,
    flat: int,
    empty_rates: list[float] | None = None,
) -> tuple[int, list[_ServantView]] | None:
    if remain_slots == 0:
        party = list(fixed_views)
        total, _ = _party_details(base, party, selected_mask, support_front, flat)
        return total, party

    fixed_earners = []
    for view in fixed_views:
        if not _gains_bond(view.raw):
            continue
        _, rate = view.best(selected_mask)
        fixed_earners.append((rate, int(view.raw["cost"]), int(view.raw["collectionNo"]), view, True))

    optional = []
    for view in pool_views:
        cost = int(view.raw["cost"])
        if cost > budget:
            continue
        _, rate = view.best(selected_mask)
        optional.append((rate, cost, int(view.raw["collectionNo"]), view, False))

    optional.sort(key=lambda item: (-item[0], item[1], item[2]))
    kept = []
    for index, item in enumerate(optional):
        rate, cost, _, _, _ = item
        better = 0
        for other_rate, other_cost, _, _, _ in optional[:index]:
            if other_cost <= cost and other_rate >= rate:
                better += 1
                if better >= remain_slots:
                    break
        if better < remain_slots:
            kept.append(item)
    if len(kept) < remain_slots:
        return None

    ordered = fixed_earners + kept
    ordered.sort(key=lambda item: (-item[0], -item[1], 0 if item[4] else 1, item[2]))

    slots = _slot_rates(support_front)
    width = budget + 1
    dp = [[NEG] * width for _ in range(remain_slots + 1)]
    dp[0][0] = 0
    history: list[list[list[tuple[int, int, bool] | None]]] = []
    fixed_seen = 0

    for index, (rate, cost, _, _view, is_fixed) in enumerate(ordered):
        next_dp = [[NEG] * width for _ in range(remain_slots + 1)]
        next_prev: list[list[tuple[int, int, bool] | None]] = [[None] * width for _ in range(remain_slots + 1)]
        if is_fixed:
            for taken in range(remain_slots + 1):
                if empty_rates is None:
                    rank = fixed_seen + taken
                    pos = slots[rank] if rank < len(slots) else 0.0
                else:
                    pos = float(getattr(_view, "posRate", 0.0) or 0.0)
                bond = _servant_bond(base, pos, rate, bond15_count, flat)
                for spent in range(width):
                    current = dp[taken][spent]
                    if current <= NEG:
                        continue
                    next_dp[taken][spent] = current + bond
                    next_prev[taken][spent] = (taken, spent, True)
            fixed_seen += 1
        else:
            for taken in range(remain_slots + 1):
                for spent in range(width):
                    current = dp[taken][spent]
                    if current <= NEG:
                        continue
                    next_dp[taken][spent] = current
                    next_prev[taken][spent] = (taken, spent, False)
            for taken in range(remain_slots):
                for spent in range(budget - cost + 1):
                    current = dp[taken][spent]
                    if current <= NEG:
                        continue
                    if empty_rates is None:
                        rank = fixed_seen + taken
                        pos = slots[rank] if rank < len(slots) else 0.0
                    else:
                        pos = empty_rates[taken] if taken < len(empty_rates) else 0.0
                    bond = _servant_bond(base, pos, rate, bond15_count, flat)
                    next_cost = spent + cost
                    next_score = current + bond
                    if next_score > next_dp[taken + 1][next_cost]:
                        next_dp[taken + 1][next_cost] = next_score
                        next_prev[taken + 1][next_cost] = (taken, spent, True)
        dp = next_dp
        history.append(next_prev)

    best_cost = None
    best_score = NEG
    for spent, score in enumerate(dp[remain_slots]):
        if score > best_score:
            best_score = score
            best_cost = spent
    if best_cost is None or best_score <= NEG:
        return None

    chosen: list[_ServantView] = []
    taken = remain_slots
    spent = best_cost
    for step in range(len(ordered) - 1, -1, -1):
        record = history[step][taken][spent]
        if record is None:
            return None
        prev_taken, prev_spent, took = record
        if took and not ordered[step][4]:
            chosen.append(ordered[step][3])
        taken, spent = prev_taken, prev_spent
    if len(chosen) != remain_slots or taken != 0 or spent != 0:
        return None
    chosen.reverse()
    party = list(fixed_views) + chosen
    total, _ = _party_details(base, party, selected_mask, support_front, flat)
    return total, party


def _ce_signature(ce: dict[str, Any]) -> tuple[Any, ...]:
    groups = tuple(tuple(group) for group in (ce.get("groups") or []))
    return (int(ce["cost"]), float(ce["rate"]), int(ce.get("flat") or 0), groups)


def _ce_brief(ce: dict[str, Any], support: bool = False, free_cost: bool = False) -> dict[str, Any]:
    return {
        "collectionNo": ce["collectionNo"],
        "name": ce["name"],
        "cost": ce["cost"],
        "rate": ce["supportRate"] if support else ce["rate"],
        "flat": ce.get("flat") or 0,
        "traitText": ce.get("traitText") or "",
        "face": ce.get("face") or "",
        "bond": bool(ce.get("bond") or ce.get("rate") or ce.get("flat")),
        "rewardCe": _is_reward_ce(ce),
        "freeCost": bool(free_cost),
    }


def _effect_key(ce: dict[str, Any], support: bool = False) -> tuple[Any, ...]:
    rate = float(ce.get("supportRate") if support else ce.get("rate") or 0)
    groups = tuple(tuple(group) for group in (ce.get("groups") or []))
    return (round(rate, 4), int(ce.get("flat") or 0), groups)


def _combo_key(own_ces: list[dict[str, Any]], support_ces: list[dict[str, Any]]) -> tuple[Any, ...]:
    own = tuple(sorted(_effect_key(ce) for ce in own_ces))
    support = tuple(sorted(_effect_key(ce, support=True) for ce in support_ces))
    return (own, support)


def _jaccard(left: tuple[Any, ...], right: tuple[Any, ...]) -> float:
    left_set = set(left)
    right_set = set(right)
    if not left_set and not right_set:
        return 1.0
    return len(left_set & right_set) / len(left_set | right_set)


def _diversify(records: list[dict[str, Any]], limit: int = RESULT_LIMIT) -> list[dict[str, Any]]:
    records = sorted(records, key=lambda item: (-item["totalBond"], item["totalCost"], item["comboLabel"]))
    selected: list[dict[str, Any]] = []
    by_bond: list[list[dict[str, Any]]] = []
    for record in records:
        if not by_bond or by_bond[-1][0]["totalBond"] != record["totalBond"]:
            by_bond.append([record])
        else:
            by_bond[-1].append(record)
    for group in by_bond:
        pool = list(group)
        chosen: list[dict[str, Any]] = []
        while pool and len(selected) < limit and len(chosen) < 2:
            if not chosen:
                pick = min(pool, key=lambda item: (item["totalCost"], item["comboLabel"]))
            else:
                pick = min(
                    pool,
                    key=lambda item: (
                        max(_jaccard(item["effectKeys"], other["effectKeys"]) for other in chosen),
                        item["totalCost"],
                        item["comboLabel"],
                    ),
                )
                similarity = max(_jaccard(pick["effectKeys"], other["effectKeys"]) for other in chosen)
                if similarity >= 0.5:
                    break
            pool.remove(pick)
            chosen.append(pick)
            selected.append(pick)
        if len(selected) >= limit:
            break
    if len(selected) < limit:
        seen = {id(item) for item in selected}
        for record in records:
            if id(record) in seen:
                continue
            selected.append(record)
            if len(selected) >= limit:
                break
    return selected


def _as_int(value: Any) -> int | None:
    if value in (None, "", 0, "0"):
        return None
    return int(value)


def _assign_party_slots(
    party: list[_ServantView],
    details: list[dict[str, Any]],
    fixed_servant_slots: dict[int, int],
    empty_indexes: list[int],
    support_index: int,
) -> None:
    detail_by_id = {int(item["id"]): item for item in details}
    auto_views = [view for view in party if int(view.raw["id"]) not in fixed_servant_slots]
    auto_views.sort(
        key=lambda view: (
            -float(detail_by_id.get(int(view.raw["id"]), {}).get("ceRate") or 0),
            -int(view.raw["cost"]),
            int(view.raw["collectionNo"]),
        )
    )
    empty_sorted = sorted(
        empty_indexes,
        key=lambda index: (-_own_pos_rate(index, support_index), index),
    )
    for view in party:
        servant_id = int(view.raw["id"])
        if servant_id in fixed_servant_slots:
            slot_index = fixed_servant_slots[servant_id]
        else:
            slot_index = empty_sorted[auto_views.index(view)]
        view.slotIndex = slot_index
        view.posRate = _own_pos_rate(slot_index, support_index)


def _build_formation(
    servants: list[dict[str, Any]],
    support_ces: list[dict[str, Any]],
    support_index: int,
    grand_indexes: set[int],
    support_servant: dict[str, Any] | None,
    slot_ces: dict[int, list[dict[str, Any]]],
) -> list[dict[str, Any]]:
    placed = {int(item["slotIndex"]): item for item in servants if item.get("slotIndex") is not None}
    slots = []
    for index in range(SLOT_COUNT):
        row = "前排" if index < 3 else "后排"
        grand = index in grand_indexes
        if index == support_index:
            slots.append(
                {
                    "index": index,
                    "row": row,
                    "support": True,
                    "grand": grand,
                    "servant": support_servant,
                    "ces": [
                        _ce_brief(ce, support=True, free_cost=True)
                        for ce in support_ces
                    ],
                }
            )
            continue
        slots.append(
            {
                "index": index,
                "row": row,
                "support": False,
                "grand": grand,
                "servant": placed.get(index),
                "ces": [
                    _ce_brief(
                        ce,
                        free_cost=(
                            grand
                            and _is_reward_ce(ce)
                            and (ce_index == 1 or len(slot_ces.get(index, [])) == 1)
                        ),
                    )
                    for ce_index, ce in enumerate(slot_ces.get(index, []))
                ],
            }
        )
    return slots


def _legacy_slots(payload: dict[str, Any]) -> list[dict[str, Any]]:
    support_ce_ids = payload.get("supportCeIds")
    if support_ce_ids is None:
        support_ce_id = payload.get("supportCeId")
        support_ce_ids = [] if support_ce_id in (None, "", 0, "0") else [support_ce_id]
    support_ce_ids = [int(x) for x in support_ce_ids if x not in (None, "", 0, "0")]
    support_front = bool(payload.get("supportFront", True))
    support_index = 0 if support_front else 5
    slots = []
    own_servants = [int(x) for x in (payload.get("fixedServantIds") or [])]
    own_ces = [int(x) for x in (payload.get("fixedCeIds") or [])]
    servant_cursor = 0
    ce_cursor = 0
    for index in range(SLOT_COUNT):
        if index == support_index:
            slots.append(
                {
                    "servantId": None,
                    "ceIds": support_ce_ids[:1],
                    "grand": len(support_ce_ids) > 1,
                    "support": True,
                }
            )
            if len(support_ce_ids) > 1:
                slots[-1]["ceIds"] = support_ce_ids[:2]
            continue
        servant_id = own_servants[servant_cursor] if servant_cursor < len(own_servants) else None
        servant_cursor += 1 if servant_id else 0
        ce_id = own_ces[ce_cursor] if ce_cursor < len(own_ces) else None
        ce_cursor += 1 if ce_id else 0
        slots.append(
            {
                "servantId": servant_id,
                "ceIds": [] if ce_id is None else [ce_id],
                "grand": False,
                "support": False,
            }
        )
    return slots


def _support_rate(ce: dict[str, Any]) -> float:
    return float(ce.get("supportRate") or 0)


def _party_wide_ce(ce: dict[str, Any]) -> bool:
    return not (ce.get("groups") or [])


def _support_dominates(left: dict[str, Any], right: dict[str, Any]) -> bool:
    if not _party_wide_ce(left):
        return False
    left_rate = _support_rate(left)
    right_rate = _support_rate(right)
    left_flat = int(left.get("flat") or 0)
    right_flat = int(right.get("flat") or 0)
    if left_flat < right_flat or left_rate < right_rate:
        return False
    if left_flat > right_flat or left_rate > right_rate:
        return True
    return not _party_wide_ce(right)


def _support_candidates(
    fixed_support_ces: list[dict[str, Any]],
    common_bond_ces: list[dict[str, Any]],
    missing: int,
) -> list[dict[str, Any]]:
    used = {int(ce["collectionNo"]) for ce in fixed_support_ces}
    ranked = sorted(
        common_bond_ces,
        key=lambda ce: (
            0 if _party_wide_ce(ce) else 1,
            -(_support_rate(ce) + int(ce.get("flat") or 0) / 10.0),
            ce["collectionNo"],
        ),
    )
    unique: list[dict[str, Any]] = []
    seen = set()
    for ce in ranked:
        ce_no = int(ce["collectionNo"])
        if ce_no in used:
            continue
        if _support_rate(ce) <= 0 and int(ce.get("flat") or 0) <= 0:
            continue
        key = _effect_key(ce, support=True)
        if key in seen:
            continue
        seen.add(key)
        item = dict(ce)
        item["rate"] = item["supportRate"]
        item["onSupport"] = True
        unique.append(item)

    party_wide = [ce for ce in unique if _party_wide_ce(ce)]
    kept: list[dict[str, Any]] = []
    for ce in unique:
        dominators = [other for other in party_wide if _support_dominates(other, ce)]
        # 只空一个助战栏时，被全体礼装全面压过的候选可以直接丢掉。
        # 空两个栏时，较弱的全体礼装仍可能和最强礼装配对，所以至少保留两张能压过它的全体礼装。
        limit = 1 if missing <= 1 else 2
        if len(dominators) >= limit and not (
            missing > 1 and _party_wide_ce(ce) and int(ce.get("flat") or 0) > 0
        ):
            continue
        kept.append(ce)
    return kept


def _support_options(
    fixed_support_ces: list[dict[str, Any]],
    missing: int,
    common_bond_ces: list[dict[str, Any]],
) -> list[list[dict[str, Any]]]:
    if missing <= 0:
        return [fixed_support_ces]
    candidates = _support_candidates(fixed_support_ces, common_bond_ces, missing)
    if not candidates:
        return [fixed_support_ces]
    options: list[list[dict[str, Any]]] = []
    if missing == 1:
        for ce in candidates:
            options.append(fixed_support_ces + [ce])
        return options
    for left in range(len(candidates)):
        for right in range(left + 1, len(candidates)):
            options.append(fixed_support_ces + [candidates[left], candidates[right]])
    if missing > 2:
        for ce in candidates:
            options.append(fixed_support_ces + [ce])
    return options or [fixed_support_ces]


def _optimistic_ce_rate(servant: dict[str, Any], always: list[dict[str, Any]], optional: list[dict[str, Any]], slots: int) -> tuple[float, int]:
    best_rate = 0.0
    best_flat = 0
    for form in servant.get("forms") or []:
        traits = set(form.get("traits") or [])
        rate = 0.0
        flat = 0
        for ce in always:
            if float(ce.get("rate") or 0) <= 0 and int(ce.get("flat") or 0) <= 0:
                continue
            if _match_groups(traits, ce.get("groups") or []):
                rate += float(ce.get("rate") or 0) / 100.0
                flat += int(ce.get("flat") or 0)
        extras = []
        for ce in optional:
            if float(ce.get("rate") or 0) <= 0 and int(ce.get("flat") or 0) <= 0:
                continue
            if _match_groups(traits, ce.get("groups") or []):
                extras.append((float(ce.get("rate") or 0) / 100.0, int(ce.get("flat") or 0)))
        extras.sort(reverse=True)
        for extra_rate, extra_flat in extras[: max(slots, 0)]:
            rate += extra_rate
            flat += extra_flat
        if rate > best_rate or (rate == best_rate and flat > best_flat):
            best_rate = rate
            best_flat = flat
    return best_rate, best_flat


def _optimistic_support_bond(
    base: int,
    fixed_servants: list[dict[str, Any]],
    pool_raw: list[dict[str, Any]],
    fixed_ces: list[dict[str, Any]],
    candidate_ces: list[dict[str, Any]],
    support_ces: list[dict[str, Any]],
    remain_ce_slots: int,
    remain_slots: int,
    empty_rates: list[float],
    bond15_count: int,
) -> int:
    always = list(fixed_ces) + list(support_ces)
    # 实际计分把已选礼装的固定羁绊加给所有得分从者，上界也按同样方式取最大可能固定值。
    flat = sum(int(ce.get("flat") or 0) for ce in always)
    extra_flats = sorted((int(ce.get("flat") or 0) for ce in candidate_ces), reverse=True)
    flat += sum(extra_flats[: max(remain_ce_slots, 0)])
    total = 0
    for servant in fixed_servants:
        if not _gains_bond(servant):
            continue
        rate, _flat = _optimistic_ce_rate(servant, always, candidate_ces, remain_ce_slots)
        total += _servant_bond(base, float(servant.get("posRate") or 0), rate, bond15_count, flat)
    if remain_slots <= 0:
        return total
    scored = []
    for servant in pool_raw:
        rate, _flat = _optimistic_ce_rate(servant, always, candidate_ces, remain_ce_slots)
        scored.append((rate, int(servant.get("cost") or 0), servant))
    scored.sort(key=lambda item: (-item[0], -item[1], int(item[2].get("collectionNo") or 0)))
    chosen = scored[:remain_slots]
    rates = sorted(empty_rates, reverse=True)
    for index, (rate, _cost, _servant) in enumerate(chosen):
        pos = rates[index] if index < len(rates) else 0.0
        total += _servant_bond(base, pos, rate, bond15_count, flat)
    return total


def optimize_party(dataset: dict[str, Any], payload: dict[str, Any]) -> dict[str, Any]:
    team_cost = int(payload.get("teamCost") or 0)
    base_bond = int(payload.get("baseBond") or 1000)
    owned_servant_ids = payload.get("ownedServantIds")
    owned_servants = None if owned_servant_ids is None else set(int(x) for x in owned_servant_ids)
    max_bond_ids = set(int(x) for x in (payload.get("maxBondServantIds") or []))
    owned_ce_ids = payload.get("ownedCeIds")
    owned_ces = None if owned_ce_ids is None else set(int(x) for x in owned_ce_ids)
    raw_slots = payload.get("slots")
    slots = raw_slots if isinstance(raw_slots, list) and raw_slots else _legacy_slots(payload)

    if team_cost <= 0:
        return {"ok": False, "error": "请填写有效的队伍 cost。"}
    if base_bond <= 0:
        return {"ok": False, "error": "请填写有效的关卡基础羁绊。"}
    if len(slots) != SLOT_COUNT:
        return {"ok": False, "error": "编队需要正好 6 个位置。"}

    support_indexes = [index for index, slot in enumerate(slots) if slot.get("support")]
    if len(support_indexes) != 1:
        return {"ok": False, "error": "请指定一个助战位置。"}
    support_index = support_indexes[0]
    own_grand_indexes = [
        index for index, slot in enumerate(slots)
        if slot.get("grand") and index != support_index
    ]
    if len(own_grand_indexes) > 1:
        return {"ok": False, "error": "己方冠位只能设置一个位置。"}
    support_grand = bool(slots[support_index].get("grand"))
    own_grand_index = own_grand_indexes[0] if own_grand_indexes else None
    grand_indexes = set(own_grand_indexes)
    if support_grand:
        grand_indexes.add(support_index)
    support_front = support_index < 3

    servants_by_id = {int(item["id"]): item for item in dataset["servants"]}
    equips = [_normalize_ce(item) for item in (dataset.get("equips") or [])]
    if not equips:
        equips = [_normalize_ce(item) for item in (dataset.get("bondCes") or [])]
    equips_by_no = {int(item["collectionNo"]): item for item in equips}
    common_bond_ces = [item for item in equips if item.get("commonBond")]
    if not common_bond_ces:
        common_bond_ces = [
            _normalize_ce(item) for item in (dataset.get("bondCes") or [])
            if item.get("commonBond", True)
        ]

    support_servant = None
    fixed_servants = []
    fixed_servant_ids = []
    fixed_servant_slots: dict[int, int] = {}
    fixed_ces = []
    fixed_ce_ids = []
    fixed_ce_slots: dict[int, list[dict[str, Any]]] = {}
    fixed_support_ces = []
    own_ce_capacity = 0
    own_slot_indexes: list[int] = []

    for index, slot in enumerate(slots):
        capacity = 2 if slot.get("grand") else 1
        ce_ids = []
        for raw in slot.get("ceIds") or []:
            ce_no = _as_int(raw)
            if ce_no is None:
                continue
            ce_ids.append(ce_no)
        if len(ce_ids) > capacity:
            return {"ok": False, "error": "该位置的礼装数量超过上限。"}
        if len(set(ce_ids)) != len(ce_ids):
            return {"ok": False, "error": "同一位置不能重复装备同一张礼装。"}
        servant_id = _as_int(slot.get("servantId"))
        if slot.get("support"):
            if servant_id is not None:
                servant = servants_by_id.get(servant_id)
                if not servant:
                    return {"ok": False, "error": f"找不到助战从者 {servant_id}。"}
                support_servant = {
                    "id": servant["id"],
                    "collectionNo": servant["collectionNo"],
                    "name": servant["name"],
                    "className": servant["className"],
                    "classLabel": servant["classLabel"],
                    "rarity": servant["rarity"],
                    "cost": servant["cost"],
                    "face": servant["face"],
                }
            for ce_no in ce_ids:
                found = equips_by_no.get(ce_no)
                if not found:
                    return {"ok": False, "error": f"找不到助战礼装 No.{ce_no}。"}
                support_ce = dict(found)
                support_ce["rate"] = support_ce["supportRate"]
                support_ce["onSupport"] = True
                fixed_support_ces.append(support_ce)
            if slot.get("grand") and len(fixed_support_ces) == 2 and not _is_reward_ce(fixed_support_ces[1]):
                return {"ok": False, "error": "冠位第二张礼装必须是报酬提升礼装。"}
            continue

        own_ce_capacity += capacity
        own_slot_indexes.append(index)
        fixed_ce_slots[index] = []
        if servant_id is not None:
            if servant_id in fixed_servant_ids:
                return {"ok": False, "error": "固定从者存在重复。"}
            servant = servants_by_id.get(servant_id)
            if not servant:
                return {"ok": False, "error": f"找不到从者 {servant_id}。"}
            if owned_servants is not None and servant_id not in owned_servants:
                return {"ok": False, "error": f"{servant['name']} 未标记为持有，不能固定上场。"}
            item = dict(servant)
            item["maxBond"] = servant_id in max_bond_ids
            item["slotIndex"] = index
            item["posRate"] = _own_pos_rate(index, support_index)
            fixed_servants.append(item)
            fixed_servant_ids.append(servant_id)
            fixed_servant_slots[servant_id] = index
        for ce_no in ce_ids:
            if ce_no in fixed_ce_ids:
                return {"ok": False, "error": "己方固定礼装存在重复。"}
            ce = equips_by_no.get(ce_no)
            if not ce:
                return {"ok": False, "error": f"找不到礼装 No.{ce_no}。"}
            if owned_ces is not None and ce_no not in owned_ces:
                return {"ok": False, "error": f"{ce['name']} 未标记为持有，不能固定到己方。"}
            fixed_ces.append(dict(ce))
            fixed_ce_ids.append(ce_no)
            fixed_ce_slots[index].append(dict(ce))
        if slot.get("grand") and len(fixed_ce_slots[index]) == 2 and not _is_reward_ce(fixed_ce_slots[index][1]):
            return {"ok": False, "error": "冠位第二张礼装必须是报酬提升礼装。"}

    if len(fixed_ces) > own_ce_capacity:
        return {"ok": False, "error": "己方礼装数量超过可装备上限。"}

    candidate_ces = []
    fixed_ce_set = set(fixed_ce_ids)
    for ce in common_bond_ces:
        ce_no = int(ce["collectionNo"])
        if owned_ces is not None and ce_no not in owned_ces:
            continue
        if ce_no in fixed_ce_set:
            continue
        candidate_ces.append(dict(ce))

    candidate_ces.sort(
        key=lambda ce: (
            -(ce["rate"] + ce.get("flat", 0) / max(base_bond, 1) * 100),
            ce["cost"],
            ce["collectionNo"],
        )
    )

    pool_raw = []
    fixed_ids = set(fixed_servant_ids)
    for servant in dataset["servants"]:
        servant_id = int(servant["id"])
        if servant_id in fixed_ids:
            continue
        if owned_servants is not None and servant_id not in owned_servants:
            continue
        if servant_id in max_bond_ids:
            continue
        if not servant.get("gainsBond", True):
            continue
        item = dict(servant)
        item["maxBond"] = False
        pool_raw.append(item)

    _, fixed_ce_cost = _assign_own_ces(fixed_ce_slots, [], own_slot_indexes, own_grand_index)
    servant_fixed_cost = sum(int(item["cost"]) for item in fixed_servants)
    fixed_cost = servant_fixed_cost + fixed_ce_cost
    if fixed_cost > team_cost:
        return {"ok": False, "error": "固定从者和固定礼装的 cost 已经超过队伍上限。"}

    remain_slots = PARTY_SIZE - len(fixed_servants)
    remain_ce_slots = own_ce_capacity - len(fixed_ces)
    empty_indexes = [index for index in own_slot_indexes if index not in fixed_servant_slots.values()]
    empty_rates = sorted((_own_pos_rate(index, support_index) for index in empty_indexes), reverse=True)
    if remain_slots < 0:
        return {"ok": False, "error": "己方从者数量超过 5 人。"}
    if remain_slots > len(pool_raw):
        return {"ok": False, "error": "可上场的未满绊持有从者不足，无法补满己方 5 人。"}

    support_missing = (2 if support_grand else 1) - len(fixed_support_ces)
    support_cases = _support_options(fixed_support_ces, max(support_missing, 0), common_bond_ces)
    if support_missing > 0:
        support_cases = sorted(
            support_cases,
            key=lambda ces: -_optimistic_support_bond(
                base_bond,
                fixed_servants,
                pool_raw,
                fixed_ces,
                candidate_ces,
                ces,
                remain_ce_slots,
                remain_slots,
                empty_rates,
                sum(1 for item in fixed_servants if item.get("maxBond")),
            ),
        )
    pool: dict[tuple[Any, ...], dict[str, Any]] = {}
    evaluated = 0
    best_seen = NEG

    for support_ces in support_cases:
        if support_missing > 0 and best_seen > NEG:
            bound = _optimistic_support_bond(
                base_bond,
                fixed_servants,
                pool_raw,
                fixed_ces,
                candidate_ces,
                support_ces,
                remain_ce_slots,
                remain_slots,
                empty_rates,
                sum(1 for item in fixed_servants if item.get("maxBond")),
            )
            if bound < best_seen:
                continue
        catalog = fixed_ces + candidate_ces + support_ces
        rates = [float(ce["rate"]) / 100.0 for ce in catalog]
        fixed_mask = 0
        for index in range(len(fixed_ces)):
            fixed_mask |= 1 << index
        support_offset = len(fixed_ces) + len(candidate_ces)
        for index in range(len(support_ces)):
            fixed_mask |= 1 << (support_offset + index)
        candidate_offset = len(fixed_ces)

        pool_views = [_ServantView(servant, catalog, rates) for servant in pool_raw]
        fixed_views = [_ServantView(servant, catalog, rates) for servant in fixed_servants]
        for view in fixed_views:
            view.slotIndex = int(view.raw["slotIndex"])
            view.posRate = float(view.raw["posRate"])
        bond15_count = sum(1 for item in fixed_servants if item.get("maxBond"))

        groups: list[dict[str, Any]] = []
        for index, ce in enumerate(candidate_ces):
            signature = _ce_signature(ce)
            if groups and groups[-1]["signature"] == signature:
                groups[-1]["indices"].append(index)
            else:
                groups.append({"signature": signature, "indices": [index], "ce": ce})

        def consider(candidate_indices: tuple[int, ...], support_ces=support_ces, catalog=catalog, fixed_mask=fixed_mask, candidate_offset=candidate_offset, pool_views=pool_views, fixed_views=fixed_views, bond15_count=bond15_count) -> None:
            nonlocal evaluated, best_seen
            selected_mask = fixed_mask
            extra_ces = []
            flat = sum(int(ce.get("flat") or 0) for ce in fixed_ces)
            flat += sum(int(ce.get("flat") or 0) for ce in support_ces)
            for index in candidate_indices:
                selected_mask |= 1 << (candidate_offset + index)
                extra_ces.append(candidate_ces[index])
                flat += int(candidate_ces[index].get("flat") or 0)
            slot_ces, ce_cost = _assign_own_ces(fixed_ce_slots, extra_ces, own_slot_indexes, own_grand_index)
            budget = team_cost - servant_fixed_cost - ce_cost
            if budget < 0:
                return
            picked = _select_party(
                fixed_views,
                pool_views,
                remain_slots,
                budget,
                selected_mask,
                base_bond,
                support_front,
                bond15_count,
                flat,
                empty_rates,
            )
            if picked is None:
                return
            _, party = picked
            evaluated += 1
            _, preview = _party_details(base_bond, party, selected_mask, support_front, flat, catalog)
            _assign_party_slots(party, preview, fixed_servant_slots, empty_indexes, support_index)
            total, details = _party_details(base_bond, party, selected_mask, support_front, flat, catalog)
            servant_cost = sum(int(view.raw["cost"]) for view in party)
            own_ces = [ce for index in own_slot_indexes for ce in slot_ces.get(index, [])]
            combo = _combo_key(own_ces, support_ces)
            effect_keys = tuple(sorted(set(_effect_key(ce) for ce in own_ces) | set(_effect_key(ce, True) for ce in support_ces)))
            combo_label = " / ".join(ce["name"] for ce in own_ces) + " | " + " / ".join(ce["name"] for ce in support_ces)
            record = {
                "totalBond": total,
                "totalCost": servant_cost + ce_cost,
                "servantCost": servant_cost,
                "ceCost": ce_cost,
                "servants": details,
                "ces": [_ce_brief(ce) for ce in own_ces],
                "supportCes": [_ce_brief(ce, support=True) for ce in support_ces],
                "supportCe": None if not support_ces else _ce_brief(support_ces[0], support=True),
                "formation": _build_formation(details, support_ces, support_index, grand_indexes, support_servant, slot_ces),
                "comboLabel": combo_label,
                "effectKeys": effect_keys,
            }
            previous = pool.get(combo)
            if previous is None or total > previous["totalBond"] or (
                total == previous["totalBond"] and record["totalCost"] < previous["totalCost"]
            ):
                pool[combo] = record
            if total > best_seen:
                best_seen = total

        def search(group_index: int, slots_left: int, chosen: list[int], ce_cost: int) -> None:
            if slots_left == 0 or group_index >= len(groups):
                consider(tuple(chosen))
                return
            group = groups[group_index]
            max_take = min(slots_left, len(group["indices"]))
            for take in range(max_take, -1, -1):
                chosen.extend(group["indices"][:take])
                extra = [candidate_ces[index] for index in chosen]
                _, next_cost = _assign_own_ces(fixed_ce_slots, extra, own_slot_indexes, own_grand_index)
                if servant_fixed_cost + next_cost > team_cost:
                    if take:
                        del chosen[-take:]
                    continue
                search(group_index + 1, slots_left - take, chosen, next_cost)
                if take:
                    del chosen[-take:]

        consider(())
        if remain_ce_slots > 0 and groups:
            search(0, remain_ce_slots, [], 0)

    if not pool:
        return {"ok": False, "error": "在当前 cost 和持有条件下，找不到可用编队。"}

    selected = _diversify(list(pool.values()))
    for record in selected:
        record.pop("effectKeys", None)
        record.pop("comboLabel", None)
    best = selected[0]
    notes = [
        "计算会补满助战以外的己方空位，并按全队羁绊选择方案。",
        "加成相同或接近时，会列出不同的礼装组合，避免前面全是相近方案。",
        "已固定的从者和礼装会留在原来的位置。",
        "自动补位时，礼装加成相同则高 cost 从者优先放在前排空位。",
        "自动补位只使用已持有的常用羁绊礼装，礼装效果按满破计算。",
        "固定礼装可以是任意礼装；没有羁绊加成的礼装只占用 cost。",
        "未持有礼装不会进入己方计算结果，但仍可作为助战礼装。",
        "助战礼装不占队伍 cost，并且可以和己方固定礼装重复。午茶时光在助战时按 15% 计算。自动补助战礼装时，全体加成和特性加成都会比较。",
        "己方冠位和助战冠位可以同时设置，互不影响。冠位位置可以装备两张礼装。",
        "冠位第二张礼装必须是报酬提升礼装，并且不占队伍 cost。只装备一张报酬提升礼装时，也可以放入该免费栏位。",
        "满绊从者自身不再获得羁绊；若被固定上场，会按梦火的引导给其他从者 +25%。",
        "英灵肖像：玛修·基列莱特会参与自动补位；其余英灵肖像、英灵极点这类大量同效果礼装不参与自动补位。",
    ]
    return {
        "ok": True,
        "baseBond": base_bond,
        "teamCost": team_cost,
        "supportFront": support_front,
        "supportIndex": support_index,
        "evaluated": evaluated,
        "resultCount": len(selected),
        "results": selected,
        "totalBond": best["totalBond"],
        "totalCost": best["totalCost"],
        "servantCost": best["servantCost"],
        "ceCost": best["ceCost"],
        "servants": best["servants"],
        "ces": best["ces"],
        "supportCes": best["supportCes"],
        "supportCe": best["supportCe"],
        "formation": best["formation"],
        "notes": notes,
    }
