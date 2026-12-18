# /// script
# requires-python = ">=3.11"
# ///
"""건물과 기준 위치(정문, 동문 등)를 학교 공식 캠퍼스맵에서 모은다.

출처: 연세대 대표 홈페이지 캠퍼스맵 (https://www.yonsei.ac.kr/campusMap/sc/view.do)
캠퍼스맵 화면이 건물 목록을 불러올 때 쓰는 요청(buildList)을 캠퍼스마다 한 번씩 보낸다.

    uv run crawl.py            # 신촌(sc), 국제(kj)

결과 (CSV 는 crawl/csv/)
    raw/buildList_<캠퍼스>.json   받은 그대로
    buildings.csv                 id, name, campus, latitude, longitude
    anchors.csv                   campus, code, name, latitude, longitude  (정문·동문·서문·북문·남문)

buildings.csv 정리 규칙
    id      캠퍼스-건물 번호 (예: sc-212). 두 캠퍼스의 번호가 겹치므로 캠퍼스를 붙인다
    name    괄호 속 별칭은 뺀다 (백양누리(금호아트홀 연세) → 백양누리).
            공학관만 강의실 표기에 쓰는 줄임말을 붙인다 (제1공학관 → 제1공학관(공A))
    빼는 것  정문·동문 같은 출입문 (anchors.csv 로 간다),
            번호가 숫자로 시작하지 않는 시설 (광장, 정류장, 홀 등). 단 이름이 '관'으로 끝나면 건물로 둔다
"""

import csv
import json
import re
import sys
import urllib.parse
import urllib.request
from pathlib import Path

HERE = Path(__file__).parent
# 결과 CSV 는 crawl/csv/ 에 둔다
OUT = HERE.parent / "csv"
BASE = "https://www.yonsei.ac.kr/campusMap/sc/buildList.do"
CAMPUSES = {"sc": "신촌", "kj": "국제"}
GATE = re.compile(r"^(정문|동문|서문|남문|북문)$")
HEADERS = {"User-Agent": "Mozilla/5.0 (yonpick data collection)"}


def fetch(campus: str) -> list[dict]:
    url = f"{BASE}?srchCampsFilter={campus}"
    data = urllib.parse.urlencode({"findWord": ""}).encode()
    req = urllib.request.Request(url, data=data, headers=HEADERS, method="POST")
    with urllib.request.urlopen(req, timeout=30) as res:
        body = res.read().decode("utf-8")
    (HERE / "raw").mkdir(exist_ok=True)
    (HERE / "raw" / f"buildList_{campus}.json").write_text(body, encoding="utf-8")
    return json.loads(body)


def clean_name(name: str) -> str:
    name = re.sub(r"\s*\(.*?\)", "", name).strip()
    if m := re.fullmatch(r"제([1-4])공학관", name):
        return f"{name}(공{'ABCD'[int(m.group(1)) - 1]})"
    return name


def main() -> None:
    buildings, anchors = [], []
    for campus in CAMPUSES:
        for x in fetch(campus):
            code, name = x["buildCode"].strip(), clean_name(x["nm"])
            lat, lng = float(x["latitude"]), float(x["longitude"])
            if GATE.match(name):
                anchors.append([campus, code, name, lat, lng])
            elif code[:1].isdigit() or re.search(r"관( 별관)?$", name):
                buildings.append([f"{campus}-{code}", name, CAMPUSES[campus], lat, lng])

    buildings.sort(key=lambda r: r[0])
    write("buildings.csv", ["id", "name", "campus", "latitude", "longitude"], buildings)
    write("anchors.csv", ["campus", "code", "name", "latitude", "longitude"], anchors)
    for campus, label in CAMPUSES.items():
        n = sum(1 for r in buildings if r[2] == label)
        g = [r[2] for r in anchors if r[0] == campus]
        print(f"{label}: 건물 {n}곳, 기준 위치 {g}")


def write(name: str, header: list[str], rows: list[list]) -> None:
    with open(OUT / name, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
