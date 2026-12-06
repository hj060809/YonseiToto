# /// script
# requires-python = ">=3.11"
# dependencies = ["pdfplumber"]
# ///
"""단과대, 학과, 졸업 학점, 마일리지 예산을 학교 공개 문서에서 모은다.

출처
- 홈페이지 '대학' 페이지 (DEPARTMENTS_PAGE): 단과대와 학과 이름
- 대학요람 '각 대학별 교과과정' PDF (https://www.yonsei.ac.kr/sc/274/subview.do 게시판의 가장 최근 연도)
  학과별 졸업요건 표의 졸업 학점 (목차는 단과대별 쪽 범위를 정하는 데만 쓴다)
- 수강편람 PDF (HANDBOOK_URL. 학기마다 학사공지에 올라오는 '학부과정 수강편람')
  '수강신청 제도 안내 - 마일리지선택제'의 마일리지 총량 표

    uv run crawl.py

결과 (CSV 는 crawl/ 바로 아래, 원본은 crawl/academic_system/raw/)
    raw/                      받은 PDF 와 뽑은 글자 (다시 돌리면 받은 파일을 그대로 쓴다)
    departments.csv           college, department. 사람이 관리한다 (아래 참고). 없을 때만 홈페이지 목록으로 만든다
    graduation_rules.csv      college, department, admission_year_from, credits
                              (admission_year_from 이 비면 모든 학번. 같은 학과에 여러 줄이면
                               입학 연도 이하인 것 중 가장 최근 것을 쓴다. credits 가 비면 요람에서 찾지 못한 곳)
    budget_rules.csv          college, department, admission_year_from, grade_from, budget
                              (department 가 비면 단과대 전체. 학과 줄이 단과대 줄보다 우선.
                               그 안에서 학번·학년이 '시작' 이하인 줄 중 (admission_year_from,
                               grade_from) 이 가장 큰 줄을 쓴다. 비어 있으면 처음부터)
    raw/budget_table.csv      편람의 마일리지 총량 표를 그대로 옮긴 것 (표가 바뀌었는지 비교용)

학과 목록 (departments.csv)
    홈페이지 목록에서 출발해 사람이 고친다. 대학원 과정 학과(디지털융합엔지니어링 등)와 학부대학은 뺐고,
    학과가 따로 없는 단과대는 학생 소속 이름으로 바꿨다 (의과대학 → 의예, 약학대학 → 약학 등).
    언더우드국제대학은 마일리지 예산(72/76)과 졸업 학점(126/135)이 학부마다 달라 학부 4개로 나눴다.
    글로벌인재대학은 전공 5개 모두 예산 72, 졸업 126 이라 학부 하나로 둔다 (요람 p260~266).
    파일이 있으면 덮어쓰지 않고, 홈페이지 목록과 다른 이름만 알려 준다.

졸업 학점 정하는 순서 (학과마다)
    1. MANUAL: 요람 표가 학번별로 나뉘거나 모양이 달라 사람이 읽고 적은 값 (쪽 번호를 주석으로 남긴다)
    2. 요람 졸업요건 표의 '단일전공' 행에서 총 이수학점 (120~230 사이의 수), 또는
       '졸업 총 이수 학점은 129학점 이상' 같은 문장
    3. 같은 단과대 공통 졸업요건 표의 값 (예: '이과대학 졸업요건')

마일리지 총량 표는 조건이 문장이라 규칙(BUDGET)은 사람이 표를 읽고 코드에 적는다.
이 스크립트는 표가 지난번과 달라지면 알려 준다. 그때 raw/budget_table.csv 를 보고 BUDGET 을 고친다.
"""

import csv
import io
import re
import sys
import urllib.request
from pathlib import Path

import pdfplumber

HERE = Path(__file__).parent
RAW = HERE / "raw"
# 결과 CSV 는 crawl/ 바로 아래에 둔다 (다른 수집 결과와 한곳에)
OUT = HERE.parent
SITE = "https://www.yonsei.ac.kr"
YORAM_BOARD = f"{SITE}/sc/274/subview.do"
DEPARTMENTS_PAGE = f"{SITE}/sc/186/subview.do"
# 2026학년도 2학기 학부과정 수강편람 (신촌·국제캠퍼스). 새 학기 편람이 나오면 바꾼다
HANDBOOK_URL = f"{SITE}/bbs/sc/58/1013898/download.do"
HANDBOOK_NAME = "handbook_2026-2"
HEADERS = {"User-Agent": "Mozilla/5.0 (yonpick data collection)"}

# 목차에서 이 항목부터는 미래캠퍼스(원주)라 뺀다
WONJU_FROM = "미래캠퍼스"


def get(url: str) -> bytes:
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=120) as res:
        return res.read()


def download(url: str, name: str) -> Path:
    RAW.mkdir(exist_ok=True)
    path = RAW / f"{name}.pdf"
    if not path.exists():
        body = get(url)
        if not body.startswith(b"%PDF"):
            sys.exit(f"{url} 가 PDF 가 아니에요.")
        path.write_bytes(body)
    return path


def pages_text(pdf_path: Path) -> list[str]:
    """쪽마다 글자. 한 번 뽑으면 raw/<이름>.txt 에 두고 다시 쓴다."""
    cache = pdf_path.with_suffix(".txt")
    if cache.exists():
        return cache.read_text(encoding="utf-8").split("\f")
    with pdfplumber.open(pdf_path) as pdf:
        pages = [p.extract_text() or "" for p in pdf.pages]
    cache.write_text("\f".join(pages), encoding="utf-8")
    return pages


# ---------------------------------------------------------------- 홈페이지 '대학' 페이지


def departments() -> list[list[str]]:
    """단과대 제목(university-info-title 의 h3)과 그 아래 학과 상자(university-left 의 h3)를
    나오는 순서대로 읽는다. 학과 상자가 없는 단과대는 단과대 자체를 학과 하나로 본다."""
    html = get(DEPARTMENTS_PAGE).decode("utf-8")
    (RAW / "departments_page.html").write_text(html, encoding="utf-8")
    marks = sorted(
        [(m.start(), "college", m.group(1)) for m in re.finditer(
            r'class="university-info-title">\s*<h3>\s*([^<]+?)\s*<', html)]
        + [(m.start(), "department", m.group(1)) for m in re.finditer(
            r'class="university-left">\s*<h3>\s*(?:<!--.*?-->\s*)?([^<]+?)\s*</h3>', html, re.S)]
    )
    rows: list[list[str]] = []
    college, has_department = None, False
    for _, kind, name in marks:
        name = re.sub(r"\s+", " ", name).strip()
        if kind == "college":
            if college and not has_department:
                rows.append([college, college])
            college, has_department = name, False
        elif college:
            rows.append([college, name])
            has_department = True
    if college and not has_department:
        rows.append([college, college])
    return rows


# ---------------------------------------------------------------- 대학요람


def find_yoram() -> tuple[int, str]:
    """게시판에서 가장 최근 연도의 '국문요람 - 각 대학별 교과과정' 파일."""
    html = get(YORAM_BOARD).decode("utf-8")
    found = [
        (int(m["year"]), SITE + m["href"])
        for m in re.finditer(
            r'href="(?P<href>/bbs/sc/61/\d+/download\.do)"[^>]*>\s*<strong>\s*'
            r"(?P<year>\d{4})학?년도 국문요람\s*-\s*각 대학별 교과과정",
            html,
        )
    ]
    if not found:
        sys.exit("대학요람 게시판에서 '각 대학별 교과과정' 파일을 찾지 못했어요.")
    return max(found)


def book_pages(pages: list[str]) -> dict[int, int]:
    """PDF 쪽(1부터) → 요람에 인쇄된 쪽 번호. 쪽 아래 '84 ■ 2026 연세대학교 대학요람',
    '문과대학 ■ 85' 같은 줄에서 읽는다. 못 읽은 쪽은 앞뒤 쪽으로 메운다."""
    found = {}
    for i, t in enumerate(pages, start=1):
        m = re.search(r"^(\d{1,3}) ■ \d{4} 연세대학교 대학요람", t, re.M) or re.search(
            r"■ (\d{1,3})\s*$", t, re.M
        )
        if m:
            found[i] = int(m.group(1))
    offsets = sorted({p - b for p, b in found.items()}, key=lambda o: -list(
        p - b for p, b in found.items()).count(o))
    offset = offsets[0] if offsets else 0
    return {i: found.get(i, i - offset) for i in range(1, len(pages) + 1)}


def colleges(pages: list[str]) -> list[list]:
    """목차(첫 쪽): '문과대학····11'. 다음 항목의 시작 쪽 - 1 이 끝 쪽이다."""
    toc = [
        (re.sub(r"[·\s]+$", "", m.group(1)).strip(), int(m.group(2)))
        for m in re.finditer(r"^(.+?)[·\s]{3,}(\d+)\s*$", pages[0], re.M)
    ]
    rows = []
    for i, (name, start) in enumerate(toc):
        if name.startswith(WONJU_FROM):
            break
        if "일람표" in name:
            continue
        end = toc[i + 1][1] - 1 if i + 1 < len(toc) else 9999
        rows.append([name, start, end])
    return rows


HEADING = re.compile(r"￭\s*(?P<name>[^￭\n]+?)\s*졸업\s*(?:이수)?\s*요건\s*￭")
TABLE_ROW = re.compile(r"^단일\s*전공.*$", re.M)
SENTENCE = re.compile(r"졸업\s*(?:총\s*)?이수\s*학점은\s*(\d{3})\s*학점")


def graduation(pages: list[str], college_rows: list[list]) -> tuple[list[list], list[list]]:
    book = book_pages(pages)
    last_book = max(r[2] for r in college_rows)
    done, review = [], []
    for page_no, text in enumerate(pages, start=1):
        b = book[page_no]
        if b > last_book:
            break
        college = next((r[0] for r in college_rows if r[1] <= b <= r[2]), "")
        if not college:
            continue
        for m in HEADING.finditer(text):
            name = re.sub(r"^\d{4}학번\s*", "", m["name"]).strip()
            if not name:
                name = college
            # 표가 다음 쪽으로 넘어가는 경우가 있어 다음 쪽 앞부분까지 본다
            after = text[m.end():] + "\n" + (pages[page_no] if page_no < len(pages) else "")[:600]
            after = after[:1500]
            credits, method = None, ""
            row = TABLE_ROW.search(after)
            if row:
                nums = [int(x) for x in re.findall(r"(?<![\d~∼-])(\d{3})(?![\d~∼-])", row.group(0))]
                fit = [n for n in nums if 120 <= n <= 230]
                if fit:
                    credits, method = fit[0], "table"
            if credits is None and (s := SENTENCE.search(after)):
                credits, method = int(s.group(1)), "sentence"
            if credits is None:
                snippet = re.sub(r"\s+", " ", after[:300])
                review.append([college, name, page_no, b, snippet])
            else:
                done.append([college, name, credits, method, page_no])
    # 졸업요건 제목을 하나도 못 찾은 단과대 (요람의 표 모양이 다른 곳)
    seen = {r[0] for r in done} | {r[0] for r in review}
    for name, start, _end in college_rows:
        if name not in seen:
            review.append([name, "", "", start, "졸업요건 제목을 찾지 못했어요. 단과대 쪽을 직접 보세요."])
    return done, review


# 요람을 사람이 읽고 적은 값. (단과대, 학과) → [(이 학번부터, 졸업 학점)]
# 학과명은 departments.csv 와 같게 쓴다. 쪽은 2026 요람 PDF 쪽 번호
_ENGINEERING_OLD = [(None, 140), (2022, 130)]  # 공과대학 학과 대부분 (p84, p103 표)
_COMPUTING = [(None, 140), (2020, 130)]  # 2026-1 수강편람 졸업요건 표
# 언더우드국제대학과 글로벌인재대학은 전공 단위로 둔다 (전공자 판정은 전공 단위가 필요하다).
# 예산과 졸업 학점은 학부 단위로 정해지므로 같은 학부의 전공에 같은 값을 넣는다
_UIC_UD = ("언더우드학부 비교문학과문화", "언더우드학부 경제학", "언더우드학부 국제학", "언더우드학부 정치외교학")
_UIC_HASS = tuple(f"융합인문사회과학부 {m}" for m in (
    "아시아학", "문화디자인경영", "정보인터랙션디자인", "창의기술경영", "정의법리더십", "계량위험관리",
    "과학기술정책", "지속개발협력"))
_UIC_ISED = ("융합과학공학부 나노과학공학", "융합과학공학부 에너지환경융합")
_GLC = ("국제통상전공", "한국언어문화교육전공", "문화미디어전공", "바이오생활공학전공", "응용정보공학전공")
MANUAL: dict[tuple[str, str], list[tuple[int | None, int]]] = {
    ("이과대학", "천문우주학"): [(None, 135)],  # p61 이과대학 공통 135학점
    ("공과대학", "화공생명공학과"): _ENGINEERING_OLD,  # p84
    ("공과대학", "전기전자공학과"): _ENGINEERING_OLD,  # p86
    ("공과대학", "건축공학과 건축공학전공"): _ENGINEERING_OLD,
    ("공과대학", "건축공학과 건축학전공(5년제)"): [(None, 160)],  # p81 총괄표
    ("공과대학", "도시공학과"): _ENGINEERING_OLD,  # p94 (2026학번 130)
    ("공과대학", "건설환경공학과"): _ENGINEERING_OLD,
    ("공과대학", "기계공학과"): _ENGINEERING_OLD,
    ("공과대학", "신소재공학과"): _ENGINEERING_OLD,  # p103
    ("공과대학", "산업공학과"): _ENGINEERING_OLD,
    ("공과대학", "시스템반도체공학과"): [(2021, 130)],  # p107 (21학번부터)
    ("공과대학", "디스플레이융합공학과"): [(None, 130)],  # p110
    ("인공지능융합대학", "첨단컴퓨팅학부"): _COMPUTING,
    ("인공지능융합대학", "컴퓨터과학과"): _COMPUTING,
    ("인공지능융합대학", "인공지능학과"): _COMPUTING,
    ("인공지능융합대학", "인공지능시스템학과"): _COMPUTING,
    ("인공지능융합대학", "첨단융합공학부"): [(None, 126)],  # p134
    ("인공지능융합대학", "IT융합공학전공"): [(None, 126)],  # p134
    ("인공지능융합대학", "지능형반도체전공"): [(None, 126)],
    ("인공지능융합대학", "모빌리티시스템전공"): [(None, 126)],
    ("음악대학", "교회음악과"): [(None, 140)],  # p157
    ("교육과학대학", "체육교육학"): [(None, 126)],  # p186
    **{("글로벌인재대학", d): [(None, 126)] for d in _GLC},  # p260~266 전공마다 126
    ("의과대학", "의예"): [(None, 160)],  # p274 의학과
    **{("언더우드국제대학", d): [(None, 126)] for d in _UIC_UD},  # p204
    ("언더우드국제대학", "언더우드학부 생명과학공학"): [(None, 135)],  # p204
    **{("언더우드국제대학", d): [(None, 126)] for d in _UIC_HASS},  # p207, p210~211
    **{("언더우드국제대학", d): [(None, 135)] for d in _UIC_ISED},  # p212~213
    # 요람에서 찾지 못해 사람이 채운 값
    ("신과대학", "신학"): [(None, 135)],
    ("치과대학", "치의예"): [(None, 156)],
    ("약학대학", "약학"): [(None, 225)],
}


def _key(name: str) -> str:
    """요람과 홈페이지의 학과 이름을 맞추려고 끝의 '학과·학부·과·전공·학'과 기호를 뗀다.
    예: 경제학부, 경제학 → 경제 / 아동ㆍ가족학, 아동.가족학 → 아동가족"""
    name = re.sub(r"[\sㆍ·.\-]", "", name)
    name = re.sub(r"(\(.*\))$", "", name)
    name = re.sub(r"(학과|학부|전공|과)$", "", name)
    return re.sub(r"학$", "", name)


def graduation_rules(department_rows: list[list[str]], found: list[list]) -> list[list]:
    by_department = {(c, _key(d)): credits for c, d, credits, *_ in found}
    by_college = {c: credits for c, d, credits, *_ in found if d == c}
    # 학과가 따로 없는 단과대: 요람에 졸업 학점이 하나뿐이면 그 값 (예: 간호대학 = 간호학 126)
    single = {
        c: values.pop()
        for c in {r[0] for r in found}
        if len(values := {r[2] for r in found if r[0] == c}) == 1
    }
    rows = []
    for college, department in department_rows:
        rules = MANUAL.get((college, department))
        if rules is None:
            credits = by_department.get((college, _key(department)), by_college.get(college))
            if credits is None and department == college:
                credits = single.get(college)
            rules = [(None, credits)]
        rows += [[college, department, start, credits] for start, credits in rules]
    return rows


# ---------------------------------------------------------------- 수강편람

# 마일리지 총량 표(2026-2 수강편람 3쪽)를 사람이 읽고 적은 규칙.
# (단과대, 학과 또는 None=단과대 전체, 이 학번부터, 이 학년부터, 예산)
# 학과 줄이 단과대 줄보다 우선한다. 그 안에서 학번·학년이 시작 이하인 줄 중
# (학번 시작, 학년 시작) 이 가장 큰 줄을 쓴다. None 은 처음부터
BUDGET: list[tuple[str, str | None, int | None, int | None, int]] = [
    *[(c, None, None, None, 72) for c in (
        "상경대학", "경영대학", "사회과학대학", "생활과학대학", "교육과학대학", "글로벌인재대학", "간호대학")],
    *[(c, None, None, None, 76) for c in (
        "문과대학", "이과대학", "생명시스템대학", "신과대학", "음악대학")],
    # 공과대학: 2021 이전 학번 전학년 76, 2022 이후 학번 1~2학년 76, 3~4학년 72
    # 인공지능융합대학 첨단컴퓨팅계열도 같다
    *[row for c in ("공과대학", "인공지능융합대학") for row in (
        (c, None, None, None, 76),
        (c, None, 2022, None, 76),
        (c, None, 2022, 3, 72),
    )],
    # 건축학(5년제): 전학년 76
    ("공과대학", "건축공학과 건축학전공(5년제)", None, None, 76),
    # 첨단융합공학부(IT융합공학·지능형반도체·모빌리티시스템전공): 전학년 76
    *[("인공지능융합대학", d, None, None, 76) for d in (
        "첨단융합공학부", "IT융합공학전공", "지능형반도체전공", "모빌리티시스템전공")],
    # 언더우드국제대학: 1학년 전체 76. 2~4학년은 인문사회 계열 72, 과학공학 계열 76
    *[row for d in (*_UIC_UD, *_UIC_HASS) for row in (
        ("언더우드국제대학", d, None, None, 76),
        ("언더우드국제대학", d, None, 2, 72),
    )],
    *[("언더우드국제대학", d, None, None, 76) for d in ("언더우드학부 생명과학공학", *_UIC_ISED)],
    # 의예과, 치의예과, 약학대학
    ("의과대학", None, None, None, 76),
    ("치과대학", None, None, None, 76),
    ("약학대학", None, None, None, 76),
]



def budget_table(pdf_path: Path) -> list[list]:
    """마일리지 총량 표. 오른쪽 칸의 수(72, 76 등)는 여러 줄에 걸친 칸 하나에 들어 있으므로,
    오른쪽 칸까지 이어진 가로선으로 칸을 나눈 뒤 왼쪽 글자 줄을 그 칸의 수에 붙인다."""
    with pdfplumber.open(pdf_path) as pdf:
        for page in pdf.pages:
            head = page.search("마일리지 총량")
            if not head:
                continue
            top = head[0]["top"]
            num_x = head[0]["x0"]
            lines = sorted({
                round(e["top"], 1)
                for e in page.edges
                if e["orientation"] == "h" and e["top"] > top and e["x1"] > num_x
            })
            words = [w for w in page.extract_words() if w["top"] > top + 5]
            rows = []
            for upper, lower in zip(lines, lines[1:]):
                cell = [w for w in words if upper < w["top"] < lower]
                # 마일리지 총량은 두 자리 수다 (쪽 아래 '수강편람 3' 같은 쪽 번호는 뺀다)
                nums = [
                    w["text"]
                    for w in cell
                    if w["x0"] >= num_x - 10 and w["text"].isdigit() and len(w["text"]) == 2
                ]
                if not nums:
                    continue
                text_lines: dict[float, list] = {}
                for w in cell:
                    if w["x0"] < num_x - 10:
                        text_lines.setdefault(round(w["top"]), []).append(w)
                for y in sorted(text_lines):
                    ws = sorted(text_lines[y], key=lambda w: w["x0"])
                    rows.append([int(nums[0]), " ".join(w["text"] for w in ws)])
            if rows:
                return rows
    sys.exit("수강편람에서 마일리지 총량 표를 찾지 못했어요.")


# ----------------------------------------------------------------


def write(name: str, header: list[str], rows: list[list]) -> None:
    with open(OUT / name, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)


def read_rows(name: str) -> list[list[str]]:
    path = OUT / name
    if not path.exists():
        return []
    with open(path, encoding="utf-8-sig") as f:
        return list(csv.reader(f))[1:]


def main() -> None:
    RAW.mkdir(exist_ok=True)
    homepage = departments()
    department_rows = read_rows("departments.csv")
    if not department_rows:
        department_rows = homepage
        write("departments.csv", ["college", "department"], department_rows)
    mine = {tuple(r) for r in department_rows}
    only_homepage = [f"{c} {d}" for c, d in homepage if (c, d) not in mine]

    year, url = find_yoram()
    pages = pages_text(download(url, f"yoram_{year}"))
    college_rows = colleges(pages)

    done, _review = graduation(pages, college_rows)
    rules = graduation_rules(department_rows, done)
    write(
        "graduation_rules.csv",
        ["college", "department", "admission_year_from", "credits"],
        rules,
    )

    before = read_rows("academic_system/raw/budget_table.csv")
    budget = budget_table(download(HANDBOOK_URL, HANDBOOK_NAME))
    write("academic_system/raw/budget_table.csv", ["budget", "text"], budget)
    changed = before and [list(map(str, r)) for r in budget] != before
    colleges_known = {r[0] for r in department_rows}
    unknown = sorted({r[0] for r in BUDGET} - colleges_known)
    write(
        "budget_rules.csv",
        ["college", "department", "admission_year_from", "grade_from", "budget"],
        [list(r) for r in BUDGET],
    )

    print(f"단과대 {len({r[0] for r in department_rows})}곳, 학과 {len(department_rows)}곳")
    if only_homepage:
        print(f"  홈페이지에만 있는 이름 {len(only_homepage)}개 (새 학과인지 확인): {only_homepage}")
    print(f"대학요람 {year}학년도")
    missing = [f"{r[0]} {r[1]}" for r in rules if r[3] is None]
    print(f"졸업 학점: {len(rules)}줄, 못 찾은 곳 {len(missing)}곳 {missing}")
    print(f"마일리지 예산 규칙: {len(BUDGET)}줄")
    no_rule = sorted(colleges_known - {r[0] for r in BUDGET})
    if no_rule:
        print(f"  예산 규칙이 없는 단과대: {no_rule}")
    if unknown:
        print(f"  ※ 학과 목록에 없는 단과대 이름: {unknown}")
    if changed:
        print("※ 편람의 마일리지 총량 표가 지난번과 달라요. raw/budget_table.csv 를 보고 BUDGET 을 고치세요.")


if __name__ == "__main__":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
    main()
