"""시간표 후보 찾기 (첫 버전).

입력은 resolve() 가 만든 ResolvedRequest 와 개설 분반 목록이다. 시간표 규칙은 input.py 맨 위 참고.

알고리즘: 빔 탐색 (beam search)
    1. 층을 만든다. 한 층 = 과목 하나를 고르는 결정.
         - 필수 과목 묶음: 1층 (그 과목의 분반 중 하나)
         - 묶음 필수(영역 N과목): N층 (후보 과목 중 하나씩, 앞에서 고른 과목보다 뒤 순서만 → 같은 조합을 두 번 안 만든다)
         - 듣고 싶은 과목: 1층 (넣지 않기 또는 분반 하나)
       필수 묶음은 고를 수 있는 분반이 적은 것부터 (막히는 것을 일찍 안다), 듣고 싶은 과목은 중요도 큰 것부터.
    2. 상태 = 지금까지 고른 분반들. 층마다 모든 상태를 가능한 선택으로 넓힌다.
       어기면 버린다: 시간 겹침, 같은 날 다른 캠퍼스, 같은 과목 두 번, 최대 학점 초과.
    3. 넓힌 상태를 점수(아래)로 줄 세워 위에서 beam_width 개만 남긴다. 탐색 양이 층 수 × 빔 폭으로 묶인다.
    4. 학점 채우기: 고른 과목만으로 목표 학점(fill_to)에 못 미치면, 빔에서 서로 다른 상위 상태 fill_from 개마다
       채울 과목(fillers, 서비스가 고른 후보 분반)을 하나씩 더한다. 첫 과목만 상위 fill_branch 개로 갈라
       후보를 다양하게 하고, 그다음부터는 매번 더했을 때 점수가 가장 높은 분반을 고르고,
       넣을 것이 없으면 멈춘다 (탐욕법). 채운 학점은 점수의 '채운 학점' 항목으로 더한다.
    5. 최소 학점을 못 채운 것은 버리고, 과목이 2개 이상 다른 후보가 먼저 오게 top_k 개를 고른다.

점수 = 담은 비율 + 채운 학점 + Σ 우선순위 비중 × 항목 점수 − 벌점
    담은 비율     넣은 듣고 싶은 과목 중요도 합 / 전체 듣고 싶은 과목 중요도 합 (없으면 1)
    채운 학점     FILL_WEIGHT × 학점 합 / 목표 학점 (목표가 없으면 0)
    항목 점수 (0~1)
        admission   첫 버전 대리값: 과목이 적을수록 과목당 마일리지가 많다 → min(1, 예산/과목 수/36).
                    진짜 합격 확률은 bet 곡선으로 바꿀 자리
        rating      학생 선호도: 고른 분반들의 Section.rating 평균 (모르면 0.5)
        location    같은 날 이어지는 수업 사이 거리 + 앵커까지 거리. 가까울수록 1. 건물 좌표가 없으면 0.5
        time        피하고 싶은 칸에 든 비율은 깎고, 좋은 칸에 든 비율은 더한다
        free_day    고른 공강 요일을 지켰는지, 수업 없는 평일 수
    벌점 (학생이 고른 조건이라 우선순위와 상관없이 깎는다)
        점심을 못 비운 날, 하루 최대 수업 수 초과, 연강 제한 초과마다 0.1
"""
from dataclasses import dataclass, field

from timetable.input import (
    MEAL_PERIODS,
    Priority,
    ResolvedGroup,
    ResolvedRequest,
    Section,
    TimeSlot,
)

MAX_MILEAGE_PER_COURSE = 36
FILL_WEIGHT = 0.6
PENALTY = 0.1
WEEKDAYS = 5


def _bit(slot: TimeSlot) -> int:
    return 1 << (slot.day * 16 + slot.period)


# 캠퍼스·요일 칸은 시간 칸 (요일 × 16) 뒤에 둔다. 요일마다 캠퍼스 번호 칸 CAMPUS_SLOTS 개
CAMPUS_BASE = 7 * 16
CAMPUS_SLOTS = 16


def _campus_bit(day: int, campus: int) -> int:
    return 1 << (CAMPUS_BASE + day * CAMPUS_SLOTS + campus)


def _mask(section: Section, campuses: set[int]) -> tuple[int, int]:
    """(넣을 때 더하는 칸, 이미 있으면 못 넣는 칸).

    시간 칸은 둘 다 같다. 캠퍼스를 알면 수업이 있는 요일마다
    더하는 칸에는 그 캠퍼스를, 못 넣는 칸에는 다른 캠퍼스들을 둔다 (같은 날 다른 캠퍼스 금지).
    겹쳐도 되는 칸 (overlap_times) 의 요일은 보지 않는다.
    """
    m = 0
    for t in section.times:
        m |= _bit(t)
    add = check = m
    if section.campus is not None:
        for day in {t.day for t in section.times}:
            add |= _campus_bit(day, section.campus)
            for other in campuses - {section.campus}:
                check |= _campus_bit(day, other)
    return add, check


@dataclass(frozen=True)
class _Layer:
    group: int                      # 묶음 번호 (required 다음 optional 순서)
    options: tuple[tuple[int, int, int], ...]
    optional: bool                  # 넣지 않아도 되는 층인가
    ordered: bool                   # 영역 묶음: 앞에서 고른 과목보다 뒤 순서만


@dataclass(frozen=True)
class _State:
    keys: tuple[tuple[int, int, int], ...] = ()
    courses: frozenset[int] = frozenset()
    mask: int = 0
    credits: float = 0
    wanted: float = 0.0             # 넣은 듣고 싶은 과목 중요도 합
    last: dict = field(default_factory=dict, compare=False, hash=False)   # 영역 묶음별 마지막으로 고른 과목 순서


@dataclass
class Candidate:
    """시간표 후보 하나."""
    sections: list[tuple[int, int, int]]     # (학정 번호, 분반, 실습 분반)
    credits: float
    score: float
    parts: dict[str, float]             # 항목별 점수 (화면 설명용)
    penalties: list[str]                # 깎인 이유


@dataclass
class SearchResult:
    candidates: list[Candidate]
    # 후보가 없을 때 이유 (학생에게 보일 문장)
    reason: str | None = None


def _layers(request: ResolvedRequest, sections: dict[tuple[int, int, int], Section]) -> list[_Layer]:
    layers: list[_Layer] = []
    required = sorted(enumerate(request.required), key=lambda g: len(g[1].sections))
    for index, group in required:
        options = tuple(k for k in group.sections if k in sections)
        courses = {k[0] for k in options}
        if len(courses) <= 1:
            layers.append(_Layer(index, options, optional=False, ordered=False))
        else:
            # 영역 묶음: minCount 개 층. 과목 순서대로 정렬해 같은 조합을 한 번만 만든다
            options = tuple(sorted(options))
            layers += [_Layer(index, options, optional=False, ordered=True)] * group.minCount
    base = len(request.required)
    optional = sorted(enumerate(request.optional), key=lambda g: -g[1].weight)
    for index, group in optional:
        options = tuple(k for k in group.sections if k in sections)
        if options:
            layers.append(_Layer(base + index, options, optional=True, ordered=False))
    return layers


def _expand(state: _State, layer: _Layer, sections, masks, request: ResolvedRequest,
            group_of: list[ResolvedGroup]) -> list[_State]:
    out = []
    if layer.optional:
        out.append(state)
    group = group_of[layer.group]
    # 영역 묶음은 이미 고른 과목(필수 과목 등)이 그 영역에 들어 있으면 그만큼 덜 고른다
    if layer.ordered:
        in_group = {k[0] for k in layer.options}
        already = len(state.courses & in_group) - state.last.get(layer.group, (0, -1))[0]
        if already > 0:
            done, last = state.last.get(layer.group, (0, -1))
            return [_State(state.keys, state.courses, state.mask, state.credits, state.wanted,
                           {**state.last, layer.group: (done + 1, last)})]
    last_course = state.last.get(layer.group, (0, -1))[1]
    for key in layer.options:
        course = key[0]
        if course in state.courses:
            continue
        if layer.ordered and course <= last_course:
            continue
        m, check = masks[key]
        if check & state.mask:
            continue
        credits = state.credits + sections[key].credits
        if credits > request.maxCredits:
            continue
        last = state.last
        if layer.ordered:
            done, _ = state.last.get(layer.group, (0, -1))
            last = {**state.last, layer.group: (done + 1, course)}
        out.append(_State(
            keys=state.keys + (key,), courses=state.courses | {course}, mask=state.mask | m,
            credits=credits, wanted=state.wanted + (group.weight if layer.optional else 0.0), last=last))
    return out


def _distance(a: tuple[float, float], b: tuple[float, float]) -> float:
    return ((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5


def score(keys, sections: dict[tuple[int, int, int], Section], request: ResolvedRequest, wanted: float,
          budget: int | None = None, building_points: dict[int, tuple[float, float]] | None = None,
          fill_to: int | None = None) -> tuple[float, dict[str, float], list[str]]:
    """시간표 하나(분반 키 목록)의 (점수, 항목별 점수, 벌점 이유)."""
    pref = request.preferences
    chosen = [sections[k] for k in keys]
    slots = [t for s in chosen for t in s.times]
    total_wanted = sum(g.weight for g in request.optional)
    coverage = wanted / total_wanted if total_wanted else 1.0
    credits = sum(s.credits for s in chosen)
    filled = FILL_WEIGHT * min(1.0, credits / fill_to) if fill_to else 0.0

    parts: dict[str, float] = {}
    n = max(len(chosen), 1)
    parts[Priority.ADMISSION.value] = min(1.0, (budget / n) / MAX_MILEAGE_PER_COURSE) if budget else 0.5
    parts[Priority.RATING.value] = sum(s.rating for s in chosen) / len(chosen) if chosen else 0.5

    # 시간: 피하고 싶은 칸은 깎고 좋은 칸은 더한다
    if slots and (pref.avoidSlots or pref.preferredSlots):
        avoid = sum(t in pref.avoidSlots for t in slots) / len(slots)
        liked = sum(t in pref.preferredSlots for t in slots) / len(slots)
        parts[Priority.TIME.value] = max(0.0, min(1.0, 1.0 - avoid + (0.3 * liked if pref.preferredSlots else 0)))
    else:
        parts[Priority.TIME.value] = 1.0

    # 공강: 고른 요일을 지켰는가 + 수업 없는 평일 수
    used = {t.day for t in slots}
    free = [d for d in range(WEEKDAYS) if d not in used]
    if pref.freeDays:
        kept = sum(d not in used for d in pref.freeDays) / len(pref.freeDays)
        parts[Priority.FREE_DAY.value] = 0.7 * kept + 0.3 * min(1.0, len(free) / 2)
    else:
        parts[Priority.FREE_DAY.value] = min(1.0, len(free) / 2)

    # 위치: 같은 날 이어지는 수업 사이 거리 + 앵커까지 거리
    points = building_points or {}
    located = [(s, points.get(s.building)) for s in chosen if s.building in points]
    if located:
        span = 10 * 2 ** 0.5        # 0~10 격자의 대각선
        moves, count = 0.0, 0
        for day in used:
            today = sorted(((min(t.period for t in s.times if t.day == day), p) for s, p in located
                            if any(t.day == day for t in s.times)))
            for (_, a), (_, b) in zip(today, today[1:]):
                moves += _distance(a, b)
                count += 1
        move = (moves / count / span) if count else 0.0
        if pref.anchorPoint is not None:
            near = sum(_distance(p, pref.anchorPoint) for _, p in located) / len(located) / span
            parts[Priority.LOCATION.value] = max(0.0, 1.0 - 0.5 * move - 0.5 * near)
        else:
            parts[Priority.LOCATION.value] = max(0.0, 1.0 - move)
    else:
        parts[Priority.LOCATION.value] = 0.5

    # 벌점
    penalties: list[str] = []
    by_day: dict[int, list[int]] = {}
    for t in slots:
        by_day.setdefault(t.day, []).append(t.period)
    for day, periods in by_day.items():
        if pref.keepMealTime and all(p in periods for p in MEAL_PERIODS):
            penalties.append(f"{'월화수목금토'[day]} 점심")
        if pref.maxClassesPerDay is not None:
            classes = sum(any(t.day == day for t in s.times) for s in chosen)
            if classes > pref.maxClassesPerDay:
                penalties.append(f"{'월화수목금토'[day]} 수업 {classes}개")
        if pref.maxConsecutive is not None:
            run = best = 0
            for p in range(1, max(periods) + 1):
                run = run + 1 if p in periods else 0
                best = max(best, run)
            if best > pref.maxConsecutive:
                penalties.append(f"{'월화수목금토'[day]} {best}시간 연속")

    total = (coverage + filled + sum(w * parts[p.value] for p, w in pref.priorityWeights.items())
             - PENALTY * len(penalties))
    return total, {"coverage": coverage, **parts}, penalties


def _fill(state: _State, tiers: list[list[tuple[int, int, int]]], by_key, masks, request: ResolvedRequest,
          fill_to: int, rank) -> _State:
    """목표 학점까지 채울 과목을 하나씩 더한다. 매번 더했을 때 점수가 가장 높은 분반.

    학생이 정한 최대 학점이 목표라서, 점수가 조금 내려가도 넣을 수 있으면 넣는다.
    tiers 는 앞 묶음부터 본다 (예: 내 전공 과목 → 교양). 앞 묶음에 넣을 것이 있으면 뒤 묶음은 보지 않는다.
    """
    while state.credits < fill_to:
        best, best_score = None, float("-inf")
        for key in next((t for t in tiers if any(_fits(state, k, by_key, masks, request) for k in t)), []):
            if key[0] in state.courses or masks[key][1] & state.mask:
                continue
            credits = state.credits + by_key[key].credits
            if credits > request.maxCredits:
                continue
            nxt = _State(state.keys + (key,), state.courses | {key[0]}, state.mask | masks[key][0],
                         credits, state.wanted, state.last)
            value = rank(nxt)
            if value > best_score:
                best, best_score = nxt, value
        if best is None:
            break
        state = best
    return state


def _add(state: _State, key, by_key, masks) -> _State:
    return _State(state.keys + (key,), state.courses | {key[0]}, state.mask | masks[key][0],
                  state.credits + by_key[key].credits, state.wanted, state.last)


def _first_picks(state: _State, tiers, by_key, masks, request: ResolvedRequest, rank, branch: int) -> list[_State]:
    """채우기의 첫 과목을 점수 순으로 branch 개 (서로 다른 과목). 후보를 다양하게 만드는 갈림길."""
    tier = next((t for t in tiers if any(_fits(state, k, by_key, masks, request) for k in t)), [])
    options = sorted((_add(state, k, by_key, masks) for k in tier if _fits(state, k, by_key, masks, request)),
                     key=rank, reverse=True)
    picked, courses = [], set()
    for o in options:
        if o.keys[-1][0] not in courses:
            picked.append(o)
            courses.add(o.keys[-1][0])
        if len(picked) == branch:
            break
    return picked or [state]


def _fits(state: _State, key, by_key, masks, request: ResolvedRequest) -> bool:
    return (key[0] not in state.courses and not masks[key][1] & state.mask
            and state.credits + by_key[key].credits <= request.maxCredits)


def search(request: ResolvedRequest, sections: list[Section], budget: int | None = None,
           building_points: dict[int, tuple[float, float]] | None = None,
           fillers: list[list[tuple[int, int, int]]] = (), fill_to: int | None = None, fill_from: int = 30,
           fill_branch: int = 6,
           beam_width: int = 300, top_k: int = 5) -> SearchResult:
    """시간표 후보를 점수 순으로 top_k 개까지. 서로 다른 과목 조합이 먼저 온다.

    fillers: 학점을 채울 때 넣어도 되는 분반 묶음들. 앞 묶음이 먼저 (서비스가 고른다). 블랙리스트 분반은 뺀다.
    fill_to: 채울 목표 학점. None 이면 채우지 않는다.
    """
    by_key = {s.key: s for s in sections if s.times or s.overlap_times}
    campuses = {s.campus for s in by_key.values() if s.campus is not None}
    masks = {k: _mask(s, campuses) for k, s in by_key.items()}
    groups = [*request.required, *request.optional]
    layers = _layers(request, by_key)

    def rank(state: _State) -> float:
        return score(state.keys, by_key, request, state.wanted, budget, building_points, fill_to)[0]

    beam = [_State()]
    for layer in layers:
        nxt = []
        for state in beam:
            nxt += _expand(state, layer, by_key, masks, request, groups)
        if not nxt:
            label = groups[layer.group].label
            return SearchResult([], f"{label}을(를) 다른 과목과 시간이 겹치지 않게"
                                    " (같은 날 다른 캠퍼스 수업 없이) 넣을 수 없어요.")
        # 같은 분반 조합은 하나만
        unique = {tuple(sorted(s.keys)): s for s in nxt}
        beam = sorted(unique.values(), key=rank, reverse=True)[:beam_width]

    tiers = [[k for k in tier if k in by_key and k not in request.blacklist] for tier in fillers]
    if fill_to and any(tiers):
        # 과목 조합이 다른 상위 상태들만 채운다 (같은 조합을 여러 번 채우면 비슷한 후보만 나온다)
        starts, seen = [], set()
        for state in beam:
            if state.courses not in seen:
                starts.append(state)
                seen.add(state.courses)
            if len(starts) == fill_from:
                break
        # 채운 후보만 남긴다 (채우기 전 상태가 다시 뽑히지 않게)
        seeds = [p for s in starts for p in
                 (_first_picks(s, tiers, by_key, masks, request, rank, fill_branch)
                  if s.credits < fill_to else [s])]
        beam = [_fill(s, tiers, by_key, masks, request, fill_to, rank) for s in seeds]

    finished = [s for s in beam if s.credits >= request.minCredits]
    if not finished:
        return SearchResult([], f"최소 {request.minCredits}학점을 채우는 시간표가 없어요.")

    scored = []
    for s in finished:
        total, parts, penalties = score(s.keys, by_key, request, s.wanted, budget, building_points, fill_to)
        scored.append(Candidate(sorted(s.keys), s.credits, round(total, 4), parts, penalties))
    scored.sort(key=lambda c: c.score, reverse=True)

    # 다양하게: 이미 고른 후보와 과목이 2개 이상 다른 것 → 과목 조합이 다른 것 → 나머지 순서로 채운다
    picked: list[Candidate] = []
    sets: list[frozenset[int]] = []
    for min_diff in (2, 1, 0):
        for c in scored:
            if len(picked) == top_k:
                break
            courses = frozenset(k[0] for k in c.sections)
            if c in picked or any(len(courses ^ other) < min_diff * 2 for other in sets):
                continue
            picked.append(c)
            sets.append(courses)
    return SearchResult(picked)
