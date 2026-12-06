import asyncio, dataclasses, collections
from libs.plan import request as r
from libs.plan.engine import timetable as tt, search as es
from libs.db.session import SessionLocal

async def main():
    async with SessionLocal() as db:
        L = await r.load_sections(db, 4051)
    S = L.sections
    print("sections", len(S), "prof", sum(s.professor!=0 for s in S), "times", sum(bool(s.times or s.overlap_times) for s in S),
          "building", sum(s.building is not None for s in S), collections.Counter(s.campus for s in S))
    by = {s.key: s for s in S}
    # professor exclude / like
    p = next(s for s in S if s.professor and s.times)
    base = dict(constraints=tt.Constraints(), preferences=tt.Preferences())
    req = tt.TimetableRequest(grade=2,budget=72,majorDepartments=[],retakeCourses=[],isGraduate=False,creditCompletionRate=0.5,earnedBefPerAllowed=1.0,
        constraints=tt.Constraints(required=[tt.CourseRef(p.course_code)], excluded=tt.Exclusions(professors=[p.professor])), preferences=tt.Preferences())
    try: tt.resolve(req, S, L.anchor_points); print("prof exclude: kept")
    except ValueError as e: print("prof exclude works:", str(e)[:60])
    # same-day cross campus
    a = next(s for s in S if s.campus==1 and s.times and s.credits)
    for b in S:
        if b.campus==2 and b.course_code!=a.course_code and b.times and {t.day for t in a.times}&{t.day for t in b.times} and not set(a.times)&set(b.times): break
    req = dataclasses.replace(req, constraints=tt.Constraints(required=[tt.CourseRef(a.course_code,a.division), tt.CourseRef(b.course_code,b.division)]))
    res = es.search(tt.resolve(req, S, L.anchor_points), S, building_points=L.building_points)
    print("cross-campus same day candidates:", len(res.timetables if hasattr(res,'timetables') else res.candidates))

asyncio.run(main())
