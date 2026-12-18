# /// script
# requires-python = ">=3.11"
# ///
"""강의실 목록을 만든다: 강의 시간표의 강의실 문자열을 건물(buildings.csv)에 이어 붙인다.

학교 공개 자료에는 강의실 목록이 따로 없다. 강의실은 학기마다 모으는 강의 시간표(crawl/course)에
"대우관 301", "공A528" 같은 글자로 들어 있으므로, 그 글자를 건물 번호 + 호수로 나눈다.

    uv run crawl.py                      # 먼저 buildings.csv 를 만든다
    uv run classrooms.py                 # crawl/csv/class_times.csv 의 classroom 칸을 읽는다
    uv run classrooms.py <강의실.txt>    # 또는 한 줄에 강의실 문자열 하나인 파일

결과 (classrooms.csv 는 crawl/csv/, unmatched.csv 는 이 폴더)
    classrooms.csv   text, building_id, room, name  (강의실 문자열 하나에 한 줄. 같은 강의실이 여러 줄일 수 있다.
                     온라인 수업과 건물 위치를 모르는 곳은 building_id 가 빈 줄)
    unmatched.csv    건물을 찾지 못한 강의실 문자열 (스포츠 시설처럼 건물 위치를 모르는 것, T.B.A.)

강의실 문자열 다듬기 (parts)
    "상본B112/동영상(중복수강불가)" 처럼 강의실과 온라인 표기가 섞이면 온라인 표기를 빼고 강의실만 본다.
    "공D402공D402", "I진A301(I진A301)", "(I진A218)I진A218", "(I진C202)" 처럼 같은 강의실을
    두 번 적거나 괄호로 감싼 것은 하나로 줄인다. 강의실이 여럿이면 건물을 찾은 첫 강의실을 쓴다.
    온라인 표기만 있으면 건물 없는 온라인 강의실이다 (building_id 가 비고 room·name 이 원본 표기).
    건물을 찾지 못한 나머지 (체육 시설, 줄임말을 모르는 건물, 이름으로 적힌 곳) 는 건물 위치를 몰라서
    building_id 를 비우고 다듬은 문자열을 room·name 으로 둔다 (unmatched.csv 에도 남는다).
    "T.B.A." (아직 정하지 않음) 는 강의실이 없다 (unmatched.csv 에만 남고 DB 에서는 비운다).

건물 찾는 순서
    1. ABBR: 시간표가 쓰는 건물 줄임말 (과262 → 과학관 262, I진A408 → 진리관A 408, 백S204 → 백양관 S204).
       가장 긴 줄임말부터 보고, 나머지가 호수 꼴일 때만 쓴다
    2. buildings.csv 의 이름, 괄호를 뺀 이름, 괄호 속 줄임말(공A)과 정확히 같음
→ 그 이름으로 시작함 (가장 긴 것).
"""

import csv
import re
import sys
from pathlib import Path

HERE = Path(__file__).parent
# buildings.csv, class_times.csv 와 결과 classrooms.csv 는 crawl/csv/
OUT = HERE.parent / "csv"
# 건물 이름 + 호수. 호수는 B105, 301, 528-1, 103A 같은 꼴
# 시간표의 건물 줄임말 → buildings.csv 의 이름. 공A~공D 는 buildings.csv 이름의 괄호로 찾는다.
# 상본(상경 본관)은 지금의 대우관 본관, 체는 체육관으로 본 것은 추정이다
ABBR = {
    "과": "과학관",
    "교": "교육과학관",
    "백": "백양관",
    "경영": "경영관",
    "광": "광복관",
    "상본": "대우관 본관",
    "상별": "대우관 별관",
    "위": "위당관",
    "외": "외솔관",
    "연": "연희관",
    "삼": "삼성관",
    "체": "체육관",
    "새": "새천년관",
    "I종": "종합관",
    **{
        f"I{k}{w}": f"{v}{w}"
        for k, v in {"진": "진리관", "자": "자유관", "지": "지혜관"}.items()
        for w in "ABCD"
    },
}
# 줄임말 뒤에 오는 호수. S204, B101, SB202, 118A, 170E 같은 꼴
ROOM_ONLY = re.compile(r"^[A-Z]{0,2}\d{1,4}(?:-\d+)?[A-Z]?$")
# 강의실을 아직 정하지 않았다는 표기. 강의실을 만들지 않는다 (DB 에서 비운다)
UNDECIDED = {"T.B.A."}
# 건물이 아닌 온라인 수업 표기
ONLINE = re.compile(r"^(동영상콘텐츠|실시간온라인|동영상\(중복수강(불가|가능)\))$")
# 같은 강의실을 두 번 적은 꼴: X X, X(X), (X)X
DOUBLED = re.compile(r"^\(?(?P<room>[^()]+?)\)?\(?(?P=room)\)?$")
ROOM = re.compile(r"^(?P<building>.*?)\s*(?P<room>B?\d{1,4}(?:-\d+)?[A-Z]?)호?$")


def load_buildings() -> list[dict]:
    with open(OUT / "buildings.csv", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def by_abbr(text: str, buildings: list[dict]) -> tuple[dict, str] | None:
    """줄임말로 시작하는 강의실 문자열 → (건물, 호수)."""
    names = {b["name"]: b for b in buildings}
    for abbr in sorted(ABBR, key=len, reverse=True):
        rest = text[len(abbr) :]
        if text.startswith(abbr) and ROOM_ONLY.match(rest) and ABBR[abbr] in names:
            return names[ABBR[abbr]], rest
    return None


def parts(text: str) -> list[str]:
    """강의실 문자열 → 강의실 후보들 (온라인 표기를 빼고, 두 번 적은 것과 괄호를 정리)."""
    out = []
    for part in text.split("/"):
        part = part.strip()
        while re.fullmatch(r"\([^()]*(\([^()]*\))?[^()]*\)", part):
            part = part[1:-1].strip()
        if not part or ONLINE.match(part):
            continue
        m = DOUBLED.match(part)
        part = m["room"] if m else part
        if part not in out:
            out.append(part)
    return out


def online_label(text: str) -> str | None:
    """온라인 표기만 있는 문자열 → 첫 온라인 표기 (예: '실시간온라인/동영상(중복수강불가)' → 실시간온라인)."""
    labels = [p.strip() for p in text.split("/") if p.strip()]
    labels = [p[1:-1] if p.startswith("(") and ONLINE.match(p[1:-1]) else p for p in labels]
    return labels[0] if labels and all(ONLINE.match(p) for p in labels) else None


def locate(text: str, buildings: list[dict]) -> tuple[dict, str] | None:
    """강의실 하나 → (건물, 호수)."""
    hit = by_abbr(text, buildings)
    if hit:
        return hit
    m = ROOM.match(text.replace(" ", " "))
    b = m and find_building(m["building"].strip(), buildings)
    return (b, m["room"]) if b else None


def find_building(text: str, buildings: list[dict]) -> dict | None:
    for b in buildings:
        short = re.search(r"\((.+?)\)$", b["name"])
        base = re.sub(r"\(.*?\)$", "", b["name"])
        if text in (b["name"], base) or (short and text == short.group(1)):
            return b
    starts = [b for b in buildings if b["name"].startswith(text) or text.startswith(b["name"])]
    return max(starts, key=lambda b: len(b["name"]), default=None)


def read_texts(path: str | None) -> list[str]:
    if path:
        with open(path, encoding="utf-8-sig") as f:
            lines = f.read().splitlines()
    else:
        with open(OUT / "class_times.csv", encoding="utf-8-sig") as f:
            lines = [r["classroom"] for r in csv.DictReader(f)]
    return sorted({line.strip() for line in lines if line.strip()})


def main(path: str | None) -> None:
    buildings = load_buildings()
    texts = read_texts(path)
    found, missing = {}, []
    for text in texts:
        hit = next(filter(None, (locate(p, buildings) for p in parts(text))), None)
        online = online_label(text)
        if not hit and online:
            found[text] = [text, "", online, online]
            continue
        if not hit:
            missing.append([text])
            if text not in UNDECIDED:
                # 건물 위치를 모르는 곳 (체육 시설, 줄임말을 모르는 건물 등): 건물 없이 이름만 둔다
                name = "/".join(parts(text)) or text
                found[text] = [text, "", name, name]
            continue
        b, room = hit
        found[text] = [text, b["id"], room, f"{b['name']} {room}"]

    rows = [found[t] for t in sorted(found)]
    write(OUT / "classrooms.csv", ["text", "building_id", "room", "name"], rows)
    write(HERE / "unmatched.csv", ["text"], missing)
    rooms = len({(r[1], r[2]) for r in rows})
    print(f"강의실 {rooms}개 (문자열 {len(rows)}개), 건물을 못 찾은 문자열 {len(missing)}개")


def write(path: Path, header: list[str], rows: list[list]) -> None:
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) > 2:
        sys.exit("사용법: uv run classrooms.py [강의실 문자열 파일]")
    main(sys.argv[1] if len(sys.argv) == 2 else None)
