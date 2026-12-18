# /// script
# requires-python = ">=3.11"
# dependencies = ["playwright"]
# ///
"""학기별 개설 분반과 마일리지 신청 결과를 학교 공식 수업시간표 화면에서 모은다.

출처: 연세포털 수업시간표 조회 (URL). 로그인 없이 누구나 여는 화면이다.
- 분반 목록: 화면에서 학기, 구분, 대학, 개설학과를 고르고 '조회'를 누른다.
  이 요청은 화면이 암호화해서 보내므로 직접 만들지 않고, 실제 화면을 조작해 돌아온 응답만 받는다.
  한 번에 200줄까지만 돌아오므로 개설학과 단위로 조회한다.
- 마일리지 결과: 분반마다 화면의 'M' 버튼이 여는 팝업이 보내는 요청 두 개를 같은 화면 안에서 보낸다.
    findMlgAppcsResltList.do   정원, 학년별 정원, 전공자 정원, 마일리지 상한
    findMlgRankResltList.do    신청자 한 명당 한 줄 (건 마일리지, 학년, 전공 여부 등)
  신청자 줄에 학번(stuno)이 오면 받자마자 버린다. 원본에도 남기지 않는다.

학교 서버에 부담을 주지 않도록 요청 사이마다 3~4초를 쉰다 (DELAY). 수강신청 기간에는 돌리지 않는다.
브라우저는 Windows 에 깔린 Edge 를 쓴다 (channel="msedge").
이미 받은 원본(raw/)이 있는 분반은 마일리지 결과를 다시 요청하지 않는다.

    uv run crawl.py                              # 기본 표본 (2026-2, TARGETS)
    uv run crawl.py 2026 2 "이과대학/수학전공"     # 학기와 개설학과를 직접 지정
    uv run crawl.py --list-only 2025 1           # 분반 목록만 (마일리지 결과 없이). 개설학과를 안 주면 전부
    uv run crawl.py --rebuild                    # 요청 없이 raw/ 로 CSV 만 다시 만든다
    uv run crawl.py --mileage-only 2025 1 [skip.txt]  # 받아 둔 목록의 분반에 마일리지 결과만 받는다
    uv run collect.py 2026-2 2026-1              # 학기마다 전체 분반 목록과 빠진 마일리지 결과를 큐로 받는다

--list-only 는 이미 마일리지 기록이 있는 지난 학기(DB 의 2024-1 ~ 2026-1)에서
교수, 수업 시간, 강의실처럼 빠진 값만 채우려고 쓴다. 이때 classes.csv 의 정원·상한 칸은 비어 있다.

결과 (CSV 는 crawl/csv/, 원본은 crawl/course/raw/<연도>-<학기>/)
    classes.csv        분반 한 줄. semester, code, division, practice_division, title, credits,
                       classification, area, offering_unit, offering_unit_code, professor,
                       target_grades, times, classrooms, capacity, max_mileage,
                       major_quota (전공자 정원 인원수),
                       second_major_as_major (전공자 정원에 제2전공자도 드는가. 화면의 '27(Y)' 괄호),
                       closed (폐강이면 1. 화면의 '폐강여부')
                       (times, classrooms 는 화면 표기 그대로. 예: '화6,7/목8', '과225/과232')
    class_times.csv    semester, code, division, practice_division, day, period, classroom
                       (day 0 = 월 ... 6 = 일. times 를 '/' 로 나눠 classrooms 와 짝짓는다)
    class_grade_quotas.csv  semester, code, division, practice_division, grade, quota (0 인 학년은 뺀다)
    class_offerings.csv  semester, code, division, practice_division, offering_unit, offering_unit_code,
                       classification, campus, listing
                       (교차 개설: 같은 분반이 여러 개설학과 목록에 나오면 목록마다 한 줄. classes.csv 는
                        그중 처음 나온 목록의 개설학과와 이수구분을 쓴다.
                        이수구분은 개설 전공·캠퍼스마다 다를 수 있다)
    bids.csv           semester, code, division, practice_division, grade, is_in_major,
                       counted_as_major (전공자 정원으로 인정되었는가. 화면의 'Y(Y)' 괄호), mileage,
                       requested, is_graduate, is_first, is_registered,
                       credit_completion_rate, earned_bef_per_allowed
    CSV 는 매번 raw/ 의 모든 학기 원본으로 다시 만든다 (같은 분반은 한 줄).

semester 는 DB 와 같은 학기 번호 (연도 × 2 − 1 은 1학기, 연도 × 2 는 2학기).
"""

import csv
import json
import random
import re
import sys
import time
from pathlib import Path

from playwright.sync_api import Page, sync_playwright

URL = "https://underwood1.yonsei.ac.kr/com/lgin/SsoCtr/initExtPageWork.do?link=handbList"
BASE = "https://underwood1.yonsei.ac.kr/sch/sles/SlessyCtr/"
# 화면이 모든 요청에 붙이는 메뉴 값 (수업시간표 화면 고유값)
MENU = "_menuId=MTA5MzM2MTI3MjkzMTI2NzYwMDA%3D&_menuNm=&_pgmId=NDE0MDA4NTU1NjY%3D"
DELAY = (3, 4)
CAMPUS = "학부(신촌)"
SYSINST = "H1"  # 학부(신촌)

# 서비스 테스트용 표본: 테스트 계정 학과 두 곳과 대학교양
TARGETS = ["이과대학/수학전공", "인공지능융합대학/첨단컴퓨팅학부", "대학교양(2019학번~)/전체"]

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "csv"
DAYS = "월화수목금토일"
# 강의실 칸의 온라인 표기 중 괄호가 들어간 것. 실습 시간 괄호와 헷갈리지 않게 따로 본다
ONLINE_PAREN = re.compile(r"동영상\(중복수강(?:불가|가능)\)")

KEY = ["semester", "code", "division", "practice_division"]
FILES = {
    "classes.csv": KEY
    + [
        "title",
        "credits",
        "classification",
        "area",
        "offering_unit",
        "offering_unit_code",
        "professor",
        "target_grades",
        "times",
        "classrooms",
        "capacity",
        "max_mileage",
        "major_quota",
        "second_major_as_major",
        "closed",
    ],
    "class_times.csv": KEY + ["day", "period", "classroom"],
    "class_offerings.csv": KEY
    + ["offering_unit", "offering_unit_code", "classification", "campus", "listing"],
    "class_grade_quotas.csv": KEY + ["grade", "quota"],
    "bids.csv": KEY
    + [
        "grade",
        "is_in_major",
        "counted_as_major",
        "mileage",
        "requested",
        "is_graduate",
        "is_first",
        "is_registered",
        "credit_completion_rate",
        "earned_bef_per_allowed",
    ],
}


def pause() -> None:
    time.sleep(random.uniform(*DELAY))


# 화면 조작 ---------------------------------------------------------------------------------


def combo_items(page: Page, index: int):
    """index 번째 콤보 상자를 열고 항목들을 돌려준다. 0 학기, 1 구분, 2 대학, 3 개설학과."""
    box = page.locator(".cl-combobox").nth(index).bounding_box()
    page.mouse.click(box["x"] + box["width"] - 10, box["y"] + box["height"] / 2)
    page.wait_for_timeout(1200)
    items = page.locator(".cl-combobox-list .cl-combobox-item")
    # 목록은 지난번에 내려 둔 자리에서 열린다. 휠 한 번에 조금씩만 움직이므로
    # 보이는 항목이 더 바뀌지 않을 때까지 올린다
    for _ in range(40):
        before = items.all_inner_texts()
        scroll(page, -600)
        if items.all_inner_texts() == before:
            break
    return items


def scroll(page: Page, dy: int) -> None:
    box = page.locator(".cl-combobox-list").bounding_box()
    page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
    page.mouse.wheel(0, dy)
    page.wait_for_timeout(300)


def choose(page: Page, index: int, text: str) -> None:
    """콤보 상자에서 text 와 똑같은 항목을 고른다. 목록이 길면 내려 가며 찾는다."""
    items = combo_items(page, index)
    for _ in range(40):
        hit = items.filter(has_text=re.compile(f"^{re.escape(text)}$"))
        if hit.count():
            hit.first.click()
            page.wait_for_timeout(2500)
            return
        before = items.all_inner_texts()
        scroll(page, 120)
        if items.all_inner_texts() == before:  # 맨 아래
            break
    seen = items.all_inner_texts()
    page.keyboard.press("Escape")
    raise SystemExit(f"'{text}' 항목이 없다. 보이는 항목: {seen}")


def all_items(page: Page, index: int) -> list[str]:
    """콤보 상자의 모든 항목 이름. 목록이 길면 내려 가며 모은다."""
    items = combo_items(page, index)
    seen: list[str] = []
    for _ in range(40):
        new = [t.strip() for t in items.all_inner_texts() if t.strip() not in seen]
        if not new and seen:
            break
        seen += new
        scroll(page, 120)
    page.keyboard.press("Escape")
    page.wait_for_timeout(500)
    return seen


def set_year(page: Page, year: int) -> None:
    editor = page.locator(".cl-numbereditor").first
    for _ in range(5):
        current = int(editor.locator("input").input_value())
        if current == year:
            return
        box = editor.bounding_box()
        y = box["y"] + (box["height"] - 7 if current > year else 7)
        page.mouse.click(box["x"] + box["width"] - 6, y)
        page.wait_for_timeout(2000)
    raise SystemExit(f"학년도를 {year} 로 바꾸지 못했다")


def search(page: Page, college: str, department: str) -> list[dict]:
    choose(page, 2, college)
    choose(page, 3, department)
    with page.expect_response(lambda r: "findAtnlcHandbList" in r.url, timeout=60000) as resp:
        page.locator(".cl-button", has_text="조회").first.click()
    rows = resp.value.json().get("dsSles251") or []
    if len(rows) >= 200:
        print(f"  주의: {college}/{department} 가 200줄이라 잘렸을 수 있다", file=sys.stderr)
    return rows


def post(page: Page, endpoint: str, cond: dict) -> dict:
    """팝업이 보내는 것과 같은 요청을 화면 안에서 보낸다 (쿠키와 출처가 화면과 같다)."""
    body = MENU + "&" + "&".join(f"%40d1%23{k}={v}" for k, v in cond.items())
    body += "&%40d%23=%40d1%23&%40d1%23=dmCond&%40d1%23tp=dm&"
    text = page.evaluate(
        """async ([url, body]) => {
            const r = await fetch(url, {method: 'POST', body,
                headers: {'Content-Type': 'application/x-www-form-urlencoded; charset=UTF-8'}});
            return await r.text();
        }""",
        [BASE + endpoint, body],
    )
    return json.loads(text)


def mileage(page: Page, row: dict, path: Path) -> tuple[dict, list[dict]]:
    """분반의 마일리지 결과. 받은 원본(path)이 있으면 다시 요청하지 않는다."""
    if path.exists():
        saved = json.loads(path.read_text("utf-8"))
        return saved["info"], saved["bids"]
    cond = {
        "sysinstDivCd": SYSINST,
        "syy": row["syy"],
        "smtDivCd": row["smtDivCd"],
        "subjtnb": row["subjtnb"],
        "corseDvclsNo": row["corseDvclsNo"],
        "prctsCorseDvclsNo": row["prctsCorseDvclsNo"],
    }
    info = post(page, "findMlgAppcsResltList.do", cond | {"syySmtDivCd": row["syy"] + row["smtDivCd"]})
    pause()
    rows = info.get("dsSles251") or []
    info = rows[0] if rows else {}
    bids = []
    # 빈 응답이면 마일리지 신청을 받지 않는 분반이라 신청 순위는 묻지 않는다
    if info:
        ranks = post(page, "findMlgRankResltList.do", cond | {"stuno": "", "appcsSchdlCd": ""})
        bids = [{k: v for k, v in b.items() if k != "stuno"} for b in ranks.get("dsSles440") or []]
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps({"info": info, "bids": bids}, ensure_ascii=False, indent=1), "utf-8")
    pause()
    return info, bids


# 정리 -------------------------------------------------------------------------------------


def yn(value) -> int:
    return 1 if str(value or "").startswith("Y") else 0


def number(text) -> int:
    m = re.match(r"\d+", str(text or ""))
    return int(m.group()) if m else 0


def parse_times(times: str, rooms: str) -> list[tuple[int, int, str]]:
    """'화6,7/목8' + '과225/과232' → [(1, 6, 과225), (1, 7, 과225), (3, 8, 과232)].

    괄호는 실습 시간이다 ('수9(수10)' + '과227(과227)'). 괄호 안도 '/' 처럼 따로 짝짓는다.
    온라인 표기의 괄호 ('동영상(중복수강불가)') 는 실습 괄호가 아니므로 나누지 않는다.
    그래서 '화5,6/화15' + '경영104/동영상(중복수강불가)' 는 화5·6 이 경영104, 화15 가 동영상이 된다.
    """

    def split(text: str) -> list[str]:
        text = ONLINE_PAREN.sub(lambda m: m[0].replace("(", "{").replace(")", "}"), text or "")
        text = text.replace("(", "/").replace(")", "")
        return [g.replace("{", "(").replace("}", ")") for g in text.split("/") if g.strip()]

    groups = split(times)
    room_list = split(rooms)
    out = []
    for i, group in enumerate(groups):
        room = room_list[i] if len(room_list) == len(groups) else (rooms or "")
        day = None
        for token in re.findall(r"[월화수목금토일]|\d+", group):
            if token in DAYS:
                day = DAYS.index(token)
            elif day is not None:
                out.append((day, int(token), room.strip()))
    return out


def class_key(semester: int, row: dict) -> list:
    return [semester, row["subjtnb"], int(row["corseDvclsNo"]), int(row["prctsCorseDvclsNo"])]


def tidy(semester: int, row: dict, info: dict | None, bids: list[dict]) -> dict[str, list[list]]:
    """info 가 비면 (--list-only, 또는 마일리지 팝업이 빈 응답을 준 분반) 정원·상한 칸을 비운다.

    빈 응답은 현장실습, 실습 분반만 따로 연 줄처럼 마일리지 신청을 받지 않는 분반에서 온다.
    """
    key = class_key(semester, row)
    if not info:
        quota_cells = ["", "", "", ""]
        info = {}
    else:
        quota_cells = [
            info.get("atnlcPercpCnt") or 0,
            info.get("usePosblMaxMlgVal") or 0,
            number(info.get("mjrprPercpCnt")),
            # '27(Y)' 의 괄호: 그 전공을 제2전공으로 하는 학생도 전공자로 인정하는가
            1 if "(Y)" in str(info.get("mjrprPercpCnt") or "") else 0,
        ]
    grades = sorted({int(g) for g in re.findall(r"\d", row.get("hy") or "")})
    out = {name: [] for name in FILES}
    out["classes.csv"].append(
        key
        + [
            row["subjtNm"],
            row["cdt"],
            row.get("subsrtDivNm") or "",
            "",  # 대학교양 세부 영역: 수업시간표 응답에 없어 비워 둔다
            row.get("estblDeprtNm") or "",
            row.get("estblDeprtCd") or "",
            row.get("cgprfNm") or "",
            " ".join(map(str, grades)) or "0",
            row.get("lctreTimeNm") or "",
            row.get("lecrmNm") or "",
        ]
        + quota_cells
        + [1 if row.get("rmvlcYn") == "1" else 0]  # 폐강
    )
    for day, period, room in parse_times(row.get("lctreTimeNm"), row.get("lecrmNm")):
        out["class_times.csv"].append(key + [day, period, room])
    for grade in range(1, 7):
        quota = info.get(f"sy{grade}PercpCnt") or 0
        if quota:
            out["class_grade_quotas.csv"].append(key + [grade, quota])
    for b in bids:
        out["bids.csv"].append(
            key
            + [
                number(b.get("hy")),
                # 'Y(Y)': 앞은 전공자·복수전공자인가, 괄호는 전공자 정원으로 인정되었는가
                yn(b.get("mjsbjYn")),
                1 if "(Y)" in str(b.get("mjsbjYn") or "") else 0,
                b.get("mlgVal") or 0,
                b.get("aplySubjcCnt") or 0,
                yn(b.get("grdtnAplyYn")),
                yn(b.get("fratlcYn")),
                yn(b.get("mlgAppcsPrcesDivNm")),
                b.get("ttCmpsjCdtRto") or 0,
                b.get("jstbfSmtCmpsjCdtRto") or 0,
            ]
        )
    return out


def rebuild() -> None:
    """raw/ 의 모든 학기 원본으로 CSV 를 다시 만든다. 같은 분반이 두 개설학과에 나오면 한 줄만 둔다."""
    tables = {n: [] for n in FILES}
    seen = set()
    offered: dict[tuple, set] = {}
    for folder in sorted(p for p in (HERE / "raw").iterdir() if p.is_dir()):
        year, term = map(int, folder.name.split("-"))
        semester = year * 2 - (1 if term == 1 else 0)
        for listing in sorted(folder.glob("*.json")):
            for row in json.loads(listing.read_text("utf-8")):
                key = tuple(class_key(semester, row))
                offering = list(key) + [
                    row.get("estblDeprtNm") or "",
                    row.get("estblDeprtCd") or "",
                    row.get("subsrtDivNm") or "",
                    row.get("campsDivNm") or "",
                    listing.stem,
                ]
                if tuple(offering[4:8]) not in offered.setdefault(key, set()):
                    offered[key].add(tuple(offering[4:8]))
                    tables["class_offerings.csv"].append(offering)
                if key in seen:
                    continue
                seen.add(key)
                saved = folder / "mileage" / f"{row['subjtnbCorsePrcts']}.json"
                info, bids = None, []
                if saved.exists():
                    data = json.loads(saved.read_text("utf-8"))
                    info, bids = data["info"], data["bids"]
                for n, rs in tidy(semester, row, info, bids).items():
                    tables[n] += rs
    for n, rs in tables.items():
        with (OUT / n).open("w", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f)
            w.writerow(FILES[n])
            w.writerows(rs)
    print("CSV: " + ", ".join(f"{n} {len(rs)}줄" for n, rs in tables.items()), flush=True)


# 실행 -------------------------------------------------------------------------------------


def every_target(page: Page) -> list[str]:
    """모든 대학의 모든 개설학과. 개설학과가 '전체'뿐인 대학은 '대학/전체'."""
    targets = []
    for college in all_items(page, 2):
        if college == "전체":
            continue
        choose(page, 2, college)
        departments = [d for d in all_items(page, 3) if d != "전체"]
        targets += [f"{college}/{d}" for d in departments] or [f"{college}/전체"]
    return targets


def list_all(page: Page, year: int, term: int) -> int:
    """그 학기 모든 개설학과의 분반 목록을 raw/<연도>-<학기>/ 에 받는다. 마일리지 결과는 받지 않는다.

    받아 둔 개설학과 목록은 다시 요청하지 않는다. 못 찾은 개설학과는 건너뛴다. 돌려주는 값은 개설학과 수.
    """
    raw = HERE / "raw" / f"{year}-{term}"
    raw.mkdir(parents=True, exist_ok=True)
    set_year(page, year)
    choose(page, 0, f"{term}학기")
    choose(page, 1, CAMPUS)
    targets = every_target(page)
    print(f"{year}-{term}: 개설학과 {len(targets)}곳", flush=True)
    for n, target in enumerate(targets, 1):
        college, department = target.split("/")
        listing = raw / f"{college}_{department}.json"
        if listing.exists():
            continue
        try:
            rows = search(page, college, department)
        except SystemExit as e:  # 항목을 못 찾으면 그 개설학과만 건너뛴다
            print(f"  [{n}/{len(targets)}] {target}: 건너뜀 ({e})", flush=True)
            continue
        listing.write_text(json.dumps(rows, ensure_ascii=False, indent=1), "utf-8")
        print(f"  [{n}/{len(targets)}] {target}: 분반 {len(rows)}개", flush=True)
        pause()
    return len(targets)


def mileage_only(year: int, term: int, skip_file: str | None) -> None:
    """받아 둔 분반 목록(raw)의 모든 분반에 마일리지 결과를 받는다. 화면 조작 없이 팝업 요청만 보낸다.

    skip_file: 건너뛸 '학정번호-분반' 한 줄씩 (예: MAT2103-01).
    레포 데이터에 이미 신청 기록이 있는 분반을 뺄 때 쓴다.
    """
    raw = HERE / "raw" / f"{year}-{term}"
    skip = set()
    if skip_file:
        skip = {line.strip() for line in open(skip_file, encoding="utf-8") if line.strip()}
    rows: dict[str, dict] = {}
    for listing in sorted(raw.glob("*.json")):
        for row in json.loads(listing.read_text("utf-8")):
            if f"{row['subjtnb']}-{row['corseDvclsNo']}" not in skip:
                rows.setdefault(row["subjtnbCorsePrcts"], row)
    todo = [r for code, r in rows.items() if not (raw / "mileage" / f"{code}.json").exists()]
    print(f"{year}-{term}: 대상 {len(rows)}개, 받을 것 {len(todo)}개", flush=True)
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="msedge", headless=True)
        page = browser.new_page()
        page.goto(URL, wait_until="networkidle", timeout=60000)
        page.wait_for_timeout(3000)
        for i, row in enumerate(todo, 1):
            code = row["subjtnbCorsePrcts"]
            try:
                info, bids = mileage(page, row, raw / "mileage" / f"{code}.json")
            except Exception as e:  # 한 분반이 실패해도 계속한다. 다시 돌리면 그 분반만 받는다
                print(f"  {i}/{len(todo)} {code} 실패: {e!r}"[:300], flush=True)
                pause()
                continue
            print(f"  {i}/{len(todo)} {code} 정원 {info.get('atnlcPercpCnt')} 신청 {len(bids)}건", flush=True)
            if i % 200 == 0:
                rebuild()
        browser.close()
    rebuild()


def main() -> None:
    args = sys.argv[1:]
    if args == ["--rebuild"]:
        rebuild()
        return
    if args and args[0] == "--mileage-only":
        mileage_only(int(args[1]), int(args[2]), args[3] if len(args) > 3 else None)
        return
    list_only = "--list-only" in args
    args = [a for a in args if a != "--list-only"]
    year, term = (int(args[0]), int(args[1])) if len(args) >= 2 else (2026, 2)
    targets = args[2:] or (None if list_only else TARGETS)
    raw = HERE / "raw" / f"{year}-{term}"
    raw.mkdir(parents=True, exist_ok=True)

    with sync_playwright() as p:
        browser = p.chromium.launch(channel="msedge", headless=True)
        page = browser.new_page(viewport={"width": 1400, "height": 1000})
        page.goto(URL, wait_until="networkidle", timeout=60000)
        page.wait_for_timeout(3000)
        set_year(page, year)
        choose(page, 0, f"{term}학기")
        choose(page, 1, CAMPUS)
        if targets is None:
            targets = every_target(page)
            print(f"개설학과 {len(targets)}곳", flush=True)

        for n, target in enumerate(targets, 1):
            college, department = target.split("/")
            listing = raw / f"{college}_{department}.json"
            if listing.exists():
                rows = json.loads(listing.read_text("utf-8"))
            else:
                try:
                    rows = search(page, college, department)
                except SystemExit as e:  # 항목을 못 찾으면 그 개설학과만 건너뛴다
                    print(f"[{n}/{len(targets)}] {target}: 건너뜀 ({e})", flush=True)
                    continue
                listing.write_text(json.dumps(rows, ensure_ascii=False, indent=1), "utf-8")
                pause()
            print(f"[{n}/{len(targets)}] {target}: 분반 {len(rows)}개", flush=True)
            if list_only:
                continue
            for i, row in enumerate(rows, 1):
                code = row["subjtnbCorsePrcts"]
                _, bids = mileage(page, row, raw / "mileage" / f"{code}.json")
                print(f"  {i}/{len(rows)} {code} {row['subjtNm']} 신청 {len(bids)}건", flush=True)
            # 개설학과 하나가 끝날 때마다 저장한다 (중간에 멈춰도 받은 것은 남는다)
            rebuild()
        browser.close()
    rebuild()


if __name__ == "__main__":
    main()
