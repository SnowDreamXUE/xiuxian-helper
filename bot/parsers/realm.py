from __future__ import annotations

import re

from bot.models.realm import ParsedSection, RealmParseResult, Reward
from bot.parsers.numbers import parse_amount, parse_percent

_SECTION_RE = re.compile(
    r"(?P<header>[【\[](?:进入|一|二|三|离开)[】\]])"
    r"(?P<body>.*?)"
    r"(?=(?:[【\[](?:进入|一|二|三|离开)[】\]])|此行探毕|$)",
    re.S,
)
_ROUTE_RE = re.compile(r"🗺️路线：(?P<route>.+)")
_REALM_RE = re.compile(r"秘域探险\s*[·•]\s*(?P<realm>[^\n]+)")
_SETTLEMENT_RE = re.compile(r"此行探毕[，,](?P<body>.*)$", re.S)
_REWARD_RE = re.compile(
    r"(?:[「『](?P<quoted_name>[^」』]+)[」』]|"
    r"(?P<plain_name>[\u4e00-\u9fff]{2,12}(?:诀|丹|符)))"
    r"(?:（(?P<quality>[^）]+)）)?"
)
_REWARD_CONTEXT_RE = re.compile(
    r"(?:获得|得到|收获|翻出|拾起|捡起|取出|寻得|发现|登记到你名下|送到你手中|换得|奖励|"
    r"一(?:件|枚|颗|本|册|把|柄|张|块|卷|株|只|瓶|份))[^。\n]{0,24}$"
)
_NON_REWARD_CONTEXT_RE = re.compile(r"(?:未用完的备药已带出|未用完.*带出|随行珍宝耐久|携带的珍宝|带入秘域)")
_ACHIEVEMENT_RE = re.compile(r"达成成就：([^\n]+)")


def _amount_after(pattern: str, body: str) -> int:
    match = re.search(pattern, body)
    return parse_amount(match.group(1)) if match else 0


def _parse_common(body: str, source_kind: str, phase: str, index: int | None) -> ParsedSection:
    section = ParsedSection(source_kind=source_kind, phase=phase, section_index=index, content=body.strip())
    section.spirit_stone_gain = _amount_after(r"(?:获得|获|得)灵石\s*([+\-]?[\d,，.]+(?:万|亿|兆)?)", body)
    section.spirit_stone_loss = _amount_after(r"(?:付出|损失)灵石\s*([\d,，.]+(?:万|亿|兆)?)", body)
    section.cultivation_gain = _amount_after(r"(?:获得)?修为\s*\+?([\d,，.]+(?:万|亿|兆)?)", body)
    section.cultivation_loss = _amount_after(r"(?:损失)修为\s*([\d,，.]+(?:万|亿|兆)?)", body)

    hp = re.search(r"气血(?:折损|损失)约?\s*([\d.]+)%", body)
    mp = re.search(r"真元(?:折损|损失)约?\s*([\d.]+)%", body)
    section.hp_loss_percent = parse_percent(hp.group(1)) if hp else None
    section.mp_loss_percent = parse_percent(mp.group(1)) if mp else None

    for reward_match in _REWARD_RE.finditer(body):
        name = (reward_match.group("quoted_name") or reward_match.group("plain_name")).strip()
        if name in {"探险", "秘域", "获得修为", "付出灵石"}:
            continue
        quality = reward_match.group("quality")
        line_start = body.rfind("\n", 0, reward_match.start()) + 1
        prefix = body[line_start:reward_match.start()]
        line_end = body.find("\n", reward_match.start())
        if line_end == -1:
            line_end = len(body)
        line = body[line_start:line_end]
        if _NON_REWARD_CONTEXT_RE.search(line):
            continue
        prefix = re.split(r"[。！？；，]", prefix)[-1]
        has_acquisition_context = bool(_REWARD_CONTEXT_RE.search(prefix))
        if not has_acquisition_context:
            continue
        category = "skill" if "诀" in name else "pill" if "丹" in name else "item"
        section.rewards.append(Reward(category=category, name=name, quality=quality))

    section.achievements.extend(match.group(1).strip() for match in _ACHIEVEMENT_RE.finditer(body))
    return section


def parse_realm_message(text: str) -> RealmParseResult:
    realm_match = _REALM_RE.search(text)
    route_match = _ROUTE_RE.search(text)
    realm_name = realm_match.group("realm").strip() if realm_match else None
    route_text = route_match.group("route").strip() if route_match else None
    sections: list[ParsedSection] = []

    for index, match in enumerate(_SECTION_RE.finditer(text)):
        header = match.group("header")
        phase = header.strip("[]【】")
        source_kind = "leave" if phase == "离开" else "event"
        sections.append(_parse_common(match.group("body"), source_kind, phase, index))

    settlement_match = _SETTLEMENT_RE.search(text)
    if settlement_match:
        sections.append(_parse_common(settlement_match.group("body"), "settlement", "settlement", None))

    achievements = [match.group(1).strip() for match in _ACHIEVEMENT_RE.finditer(text)]
    if achievements and sections:
        target = sections[-1]
        target.achievements.extend(item for item in achievements if item not in target.achievements)

    if not sections:
        return RealmParseResult(realm_name, route_text, [], "failed", ["没有识别到秘域结算内容"])

    status = "success" if settlement_match else "partial"
    return RealmParseResult(realm_name, route_text, sections, status)
