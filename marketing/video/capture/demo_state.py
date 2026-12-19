"""장면 캡처 전 데모 계정 상태를 맞춘다. DB 복사본에만 쓴다.

python capture/demo_state.py <복사본.db> v1|v2|v2-after|v4
"""

import json
import sqlite3
import sys

USER = ("28d7b4e1-2813-46fd-a793-b8772858870e",)
ORDER = ["rating", "time", "admission", "location", "free_day"]
MINE = "where user_id = ?"

db, scene = sys.argv[1], sys.argv[2]
assert "Temp" in db, "복사본에만 쓴다"
saved = db + ".slots.json"  # 영상 2 에서 비운 시간 칸과 공강 요일
c = sqlite3.connect(db)
if scene == "v1":  # 1단계 정보와 2단계 과목을 비운다
    c.execute(f"delete from semester_statuses {MINE}", USER)
    c.execute(f"delete from semester_courses {MINE}", USER)
elif scene == "v2":  # 시간 칸·공강을 비우고, 우선순위 1·2위를 바꿔 둔다 (영상에서 되돌린다)
    row = c.execute(f"select time_slots, free_days from semester_preferences {MINE}", USER).fetchone()
    open(saved, "w").write(json.dumps(row))
    order = [ORDER[1], ORDER[0], *ORDER[2:]]
    c.execute(f"update semester_preferences set time_slots = '[]', free_days = '[]', priorities = ? {MINE}", (json.dumps(order), *USER))
elif scene == "v2-after":  # 영상 3 의 후보가 늘 같게, 시간 칸·공강과 순서를 원래대로
    slots, free = json.load(open(saved))
    c.execute(f"update semester_preferences set time_slots = ?, free_days = ?, priorities = ? {MINE}", (slots, free, json.dumps(ORDER), *USER))
elif scene == "v4":  # 저장한 시간표를 비운다
    c.execute(f"delete from semester_timetables {MINE}", USER)
c.commit()
print(scene, "ok")
