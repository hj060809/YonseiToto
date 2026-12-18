"""학생이 직접 고친 시간표 검사."""
from timetable.input import Section, TimeSlot


def first_overlap(sections: list[Section]) -> tuple[int, int, TimeSlot] | None:
    """수업 시간이 겹치는 첫 쌍 (앞 분반 순번, 뒤 분반 순번, 겹친 칸). 없으면 None.

    overlap_times (겹쳐도 되는 칸) 는 보지 않는다. 같은 날 다른 캠퍼스 수업은 막지 않는다 (추천에서만 뺀다).
    """
    taken: dict[TimeSlot, int] = {}
    for i, section in enumerate(sections):
        for slot in section.times:
            if slot in taken:
                return taken[slot], i, slot
            taken[slot] = i
    return None
