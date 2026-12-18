"""crawl/csv/ 의 CSV 를 DB 에 넣는다 (apps/cli 의 load-catalog, load-classes).

catalog   소속 정보, 마일리지·졸업 규칙, 건물, 기준 위치
classes   분반, 수업 시간, 강의실, 신청 기록 (catalog 다음. 건물이 있어야 강의실을 넣는다)
"""

from pathlib import Path

CSV_DIR = Path(__file__).resolve().parents[4] / "crawl" / "csv"
