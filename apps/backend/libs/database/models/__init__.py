"""DB 표 정의. 도메인마다 파일 하나.

여기서 모두 불러와 Base.metadata 에 30개 표가 다 오르게 한다 (Alembic, push 가 표 전체를 본다).
"""

from libs.database.models import account, catalog, mileage, planning, semester, timetable  # noqa: F401
