# /// script
# requires-python = ">=3.11"
# dependencies = ["playwright"]
# ///
"""학기마다 공식 수강편람을 처음부터 끝까지 받는다. 명령어에 적은 학기를 큐로 차례로 받는다.

학기 하나에 두 단계:
    1. 분반 목록: 학부(신촌)의 모든 대학·개설학과 분반 목록을 raw/<학기>/<대학>_<개설학과>.json 에 받는다.
       받아 둔 개설학과는 다시 요청하지 않는다. 폐강 분반도 목록에 있는 그대로 받는다.
    2. 마일리지 결과: 목록에 있고, 원본(raw/<학기>/mileage/)이 없고,
       DB(crawl/data/yonpick.db)에 정원이 없는 (NULL 이거나 DB 에 없는) 분반의 결과를 받는다.
       폐강 분반도 받는다 (폐강 분반에도 마일리지 결과가 있는 경우가 있다).
       레포에서 정원이 온 분반은 받지 않는다.
요청 사이마다 crawl.DELAY (3~4초) 를 쉰다. 마일리지는 분반 하나에 요청 두 번이라 약 7~8초.

    uv run collect.py 2026-2                 # 2026-2 만 받는다
    uv run collect.py 2026-1 2026-2 2025-2   # 적은 순서대로 받는다
    uv run collect.py status                 # 큐와 학기별 남은 분반 수

돌고 있는 작업이 없으면 큐를 적은 학기로 새로 만들고 바로 받기 시작한다 (예전 큐에 남은 학기는 받지 않는다).
이미 돌고 있으면 적은 학기를 큐 뒤에 붙인다 (지금 학기가 끝나면 이어서 받는다).
큐는 collect_queue.txt (한 줄에 학기 하나). 학기를 다 받으면 그 줄을 지운다.

실패:
    3번 연달아 실패하면 브라우저를 다시 연다. 다시 열기를 5번 넘게 해도 계속 실패하면 큐를 그대로 두고 멈춘다.
    학기를 한 바퀴 돈 뒤 실패한 분반이 있으면 그 분반만 다시 돈다.
    한 바퀴 동안 하나도 못 받으면 큐를 그대로 두고 멈춘다.
    중간에 멈춰도 받은 것은 원본으로 남고, 다시 돌리면 남은 것만 받는다.

CSV (crawl/*.csv) 는 개설학과 목록을 다 받은 뒤, 마일리지 200 분반마다, 학기가 끝날 때 다시 만든다 (crawl.rebuild).
DB 에는 넣지 않는다. 다 받은 뒤 PC 에서 raw/<학기>/ 를 가져와 `uv run crawl.py --rebuild`,
apps/backend 에서 `python -m libs.catalog.classes` 로 넣는다.
리눅스 서버에서는 먼저 `uv run --with playwright playwright install --with-deps chromium` 을 한 번 돌린다.
"""

import json
import os
import re
import sqlite3
import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

import crawl

HERE = Path(__file__).resolve().parent
QUEUE = HERE / "collect_queue.txt"
LOCK = HERE / "collect.lock"
DB = HERE.parent / "data" / "yonpick.db"
SECONDS_PER_SECTION = 7.5  # 남은 시간 어림 (요청 두 번 + 쉬는 시간)
FAILS_BEFORE_RESTART = 3  # 연달아 이만큼 실패하면 브라우저를 다시 연다
RESTARTS = 5  # 다시 열기를 이만큼 넘게 해도 계속 실패하면 멈춘다


# 큐 ---------------------------------------------------------------------------------------


def read_queue() -> list[str]:
    if not QUEUE.exists():
        return []
    return [line.strip() for line in QUEUE.read_text("utf-8").splitlines() if line.strip()]


def write_queue(items: list[str]) -> None:
    QUEUE.write_text("".join(f"{s}\n" for s in items), "utf-8")


def drop(name: str) -> None:
    write_queue([s for s in read_queue() if s != name])


def add(names: list[str], fresh: bool) -> None:
    """fresh 이면 큐를 names 로 새로 만들고, 아니면 큐 뒤에 붙인다."""
    for name in names:
        if not re.fullmatch(r"20\d\d-[12]", name):
            sys.exit(f"{name}: 학기는 2026-2 처럼 쓴다")
    items = [] if fresh else read_queue()
    items += [n for n in dict.fromkeys(names) if n not in items]
    write_queue(items)
    print("큐:", " ".join(items) or "(비어 있음)", flush=True)


def try_lock():
    """한 번에 하나만 돈다. 잠그면 파일 핸들, 이미 누가 돌고 있으면 None."""
    handle = open(LOCK, "a+")  # noqa: SIM115 (돌고 있는 동안 잠가 둔다)
    try:
        if os.name == "nt":
            import msvcrt

            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl

            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        handle.close()
        return None
    return handle


def running() -> bool:
    handle = try_lock()
    if handle is None:
        return True
    handle.close()
    return False


# 받을 것 -----------------------------------------------------------------------------------


def semester_number(name: str) -> int:
    year, term = map(int, name.split("-"))
    return year * 2 - (1 if term == 1 else 0)


def todo(name: str) -> list[dict]:
    """그 학기에 마일리지 결과를 받을 분반 (raw 목록 순서, 분반마다 한 줄)."""
    raw = HERE / "raw" / name
    has_capacity = set()
    if DB.exists():
        db = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
        has_capacity = {
            f"{code}-{d:02d}-{p:02d}"
            for code, d, p in db.execute(
                "SELECT cc.code, c.division, c.practice_division FROM courses c"
                " JOIN course_codes cc ON cc.id = c.course_code_id"
                " WHERE c.semester = ? AND c.capacity IS NOT NULL",
                (semester_number(name),),
            )
        }
        db.close()
    rows: dict[str, dict] = {}
    for listing in sorted(raw.glob("*.json")):
        for row in json.loads(listing.read_text("utf-8")):
            key = row.get("subjtnbCorsePrcts")
            if not key or key in has_capacity:
                continue
            if (raw / "mileage" / f"{key}.json").exists():
                continue
            rows.setdefault(key, row)
    return list(rows.values())


def status() -> None:
    items = read_queue()
    print("큐:", " ".join(items) or "(비어 있음)")
    total = 0
    for name in items:
        listings = len(list((HERE / "raw" / name).glob("*.json")))
        n = len(todo(name))
        total += n
        print(f"  {name}: 받아 둔 개설학과 목록 {listings}곳, 마일리지 남은 분반 {n}개 (지금 목록 기준)")
    hours = total * SECONDS_PER_SECTION / 3600
    print(f"마일리지 남은 분반 {total}개, 어림 {hours:.1f}시간 (목록을 더 받으면 늘어난다)")
    print("받는 중" if running() else "돌고 있지 않다")


# 받기 --------------------------------------------------------------------------------------


class Browser:
    """화면 하나를 연 브라우저. 닫히면 open 으로 다시 연다."""

    def __init__(self, p) -> None:
        self.p = p
        self.browser = None
        self.page = None

    def open(self) -> None:
        self.close()
        # Windows 는 깔린 Edge, 리눅스 (오라클 서버) 는 playwright install 로 받은 Chromium
        self.browser = self.p.chromium.launch(channel="msedge" if os.name == "nt" else None, headless=True)
        self.page = self.browser.new_page(viewport={"width": 1400, "height": 1000})  # crawl.main 과 같은 크기
        self.page.goto(crawl.URL, wait_until="networkidle", timeout=60000)
        self.page.wait_for_timeout(3000)

    def close(self) -> None:
        if self.browser is not None:
            try:
                self.browser.close()
            except Exception:  # noqa: BLE001 (이미 닫힌 브라우저)
                pass
        self.browser = self.page = None


def listings(browser: Browser, name: str) -> bool:
    """1단계. 모든 개설학과 분반 목록. 실패하면 브라우저를 다시 열고 처음부터 (받아 둔 곳은 건너뛴다)."""
    year, term = map(int, name.split("-"))
    for attempt in range(RESTARTS + 1):
        try:
            crawl.list_all(browser.page, year, term)
            crawl.rebuild()
            return True
        except Exception as e:  # noqa: BLE001
            print(f"{name}: 분반 목록 실패 {e!r}"[:300], flush=True)
            if attempt == RESTARTS:
                break
            print(f"  브라우저를 다시 연다 ({attempt + 1}/{RESTARTS})", flush=True)
            try:
                browser.open()
            except Exception as e:  # noqa: BLE001
                print(f"  브라우저 열기 실패: {e!r}"[:300], flush=True)
    return False


def mileage_pass(browser: Browser, name: str) -> tuple[int, bool]:
    """2단계 한 바퀴. (받은 분반 수, 계속 실패해서 멈췄는가)."""
    rows = todo(name)
    print(f"{name}: 마일리지 받을 분반 {len(rows)}개", flush=True)
    started = time.time()
    done = fails = restarts = 0
    for i, row in enumerate(rows, 1):
        key = row["subjtnbCorsePrcts"]
        try:
            info, bids = crawl.mileage(browser.page, row, HERE / "raw" / name / "mileage" / f"{key}.json")
        except Exception as e:  # noqa: BLE001 (실패한 분반은 원본을 남기지 않으니 다음 바퀴에 다시 받는다)
            print(f"  {i}/{len(rows)} {key} 실패: {e!r}"[:300], flush=True)
            fails += 1
            crawl.pause()
            if fails >= FAILS_BEFORE_RESTART:
                restarts += 1
                if restarts > RESTARTS:
                    print(f"  브라우저를 {RESTARTS}번 다시 열어도 계속 실패해서 멈춘다", flush=True)
                    return done, True
                print(f"  {fails}번 연달아 실패해서 브라우저를 다시 연다 ({restarts}/{RESTARTS})", flush=True)
                try:
                    browser.open()
                    fails = 0
                except Exception as e:  # noqa: BLE001
                    print(f"  브라우저 열기 실패: {e!r}"[:300], flush=True)
            continue
        fails = restarts = 0
        done += 1
        left = (time.time() - started) / i * (len(rows) - i) / 60
        print(
            f"  {i}/{len(rows)} {key} 정원 {info.get('atnlcPercpCnt')} 신청 {len(bids)}건"
            f" (이 학기 남은 시간 약 {left:.0f}분)",
            flush=True,
        )
        if done % 200 == 0:
            crawl.rebuild()
    crawl.rebuild()
    return done, False


def semester(browser: Browser, name: str) -> bool:
    """학기 하나를 끝까지 받는다. 다 받았으면 True, 멈춰야 하면 False."""
    if not listings(browser, name):
        print(f"{name}: 분반 목록을 받지 못했다", flush=True)
        return False
    while True:
        done, stuck = mileage_pass(browser, name)
        left = len(todo(name))
        if not left:
            return True
        if stuck or not done:
            print(f"{name}: 마일리지 분반 {left}개를 받지 못했다", flush=True)
            return False
        print(f"{name}: 실패한 분반 {left}개를 다시 받는다", flush=True)


def run() -> None:
    lock = try_lock()
    if lock is None:
        print("이미 받는 중이다. 큐에만 넣었다.", flush=True)
        return
    try:
        with sync_playwright() as p:
            browser = Browser(p)
            browser.open()
            while items := read_queue():  # 받는 동안 큐에 넣은 학기도 이어서 받는다
                name = items[0]
                if not semester(browser, name):
                    print("큐를 그대로 두고 멈춘다. 원인을 확인한 뒤 같은 명령으로 다시 돌린다", flush=True)
                    return
                drop(name)
                print(f"{name}: 끝", flush=True)
            browser.close()
    finally:
        lock.close()
    print("큐를 다 받았다. PC 로 raw/ 를 가져와 DB 에 넣는다 (맨 위 설명)", flush=True)


def main() -> None:
    args = sys.argv[1:]
    if not args:
        sys.exit(__doc__)
    if args == ["status"]:
        status()
        return
    add(args, fresh=not running())
    run()


if __name__ == "__main__":
    main()
