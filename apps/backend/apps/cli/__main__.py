"""DB 를 다루는 명령. apps/backend 에서 `python -m apps.cli <명령>`.

load-catalog   crawl/csv/ 의 소속·규칙·건물 CSV → DB
load-classes   crawl/csv/ 의 수업시간표 CSV → DB (load-catalog 다음)
push           로컬 SQLite(data/yonpick.db) → DIRECT_URL 의 DB (Supabase).
               받는 쪽 표를 모두 지우고 다시 넣는다
bet-train      DB 의 모든 학기로 bet 모델을 학습해 libs/bet/src/bet/pretrained/ 에 저장한다
bet-test       저장한 bet 모델 하나를 한 학기로 평가한다
"""

import argparse
import sys

from bet.distributor import Distributor
from bet.evaluate import evaluate, find_model
from bet.models.curves import Calibrated, Ensemble
from bet.train import CURVES, train
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from libs import bet_data
from libs.config import get_settings, local_db
from libs.database import make_sync_engine
from libs.database.models.catalog import College, Department, OfferingUnit
from libs.database.push import push
from libs.loader.catalog import load_campus, load_catalog
from libs.loader.classes import load_classes

CLASS_COUNTS = {
    "filled": "교수·시간을 채운 분반",
    "new_classes": "새 분반",
    "new_without_mileage": "그중 정원·상한 없음",
    "mileage_filled": "정원을 새로 채운 분반",
    "mileage_filled_had_bids": "그중 신청 기록이 이미 있던 분반",
    "times": "수업 시간 칸",
    "classrooms": "강의실",
    "new_offerings": "새 개설 목록",
    "new_bids": "새 신청 기록",
    "renumbered": "실습 분반 번호를 바꾼 레포 분반",
    "fixed_classifications": "공식 값으로 바꾼 이수구분",
    "removed_offerings": "공식 목록에 없어 지운 개설 단위",
    "odd_times_deleted": "음수 교시라 지운 분반",
    "odd_times_skipped": "음수 교시라 넣지 않은 분반",
    "closed": "폐강 표시한 분반",
}


def load_catalog_command(_args) -> None:
    with Session(make_sync_engine()) as session, session.begin():
        budget, graduation = load_catalog(session)
        buildings, anchors = load_campus(session)
        colleges = session.scalar(select(func.count()).select_from(College))
        departments = session.scalar(select(func.count()).select_from(Department))
        linked = session.scalar(
            select(func.count())
            .select_from(OfferingUnit)
            .where(OfferingUnit.department_id.is_not(None))
        )
    print(
        f"단과대학 {colleges}, 학과 {departments}, 총량 규칙 {budget}, 졸업 학점 규칙 {graduation},"
        f" 건물 {buildings}, 기준 위치 {anchors}. 학과와 이어진 개설 단위 {linked}"
    )


def load_classes_command(_args) -> None:
    with Session(make_sync_engine()) as session, session.begin():
        counts = load_classes(session)
    print(", ".join(f"{label} {counts.get(key, 0)}" for key, label in CLASS_COUNTS.items()))


def push_command(_args) -> None:
    target = get_settings().direct_url
    if target.startswith("sqlite"):
        sys.exit("DIRECT_URL 이 로컬 SQLite 다. .env 에 Supabase 주소를 적은 뒤 다시 실행한다.")
    for name, n in push(f"sqlite:///{local_db().as_posix()}", target).items():
        print(f"{name}: {n}")


def bet_train_command(args) -> None:
    curve_model, paths = train(bet_data.load(), args.curve)
    if isinstance(curve_model, Calibrated) and curve_model.method == "logistic":
        print("로지스틱 보정 (a, b):", curve_model.calibrator)
    if isinstance(curve_model, Ensemble):
        weights = zip(curve_model.members, curve_model.weights, strict=True)
        print("비중:", ", ".join(f"{m.name} {w:.2f}" for m, w in weights))
    for path in paths:
        print(path)


def bet_test_command(args) -> None:
    path = find_model(args.model)
    print(f"모델: {path.name}")
    evaluate(
        Distributor.load(path),
        bet_data.load(),
        args.semester,
        args.refit,
        args.baskets,
        args.seed,
    )


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m apps.cli", description=__doc__.split("\n")[0])
    commands = parser.add_subparsers(required=True)
    commands.add_parser("load-catalog").set_defaults(run=load_catalog_command)
    commands.add_parser("load-classes").set_defaults(run=load_classes_command)
    commands.add_parser("push").set_defaults(run=push_command)

    bet_train = commands.add_parser("bet-train")
    bet_train.add_argument("--curve", choices=CURVES, default="ensemble")
    bet_train.set_defaults(run=bet_train_command)

    bet_test = commands.add_parser("bet-test")
    bet_test.add_argument("model", help="pretrained/ 의 .joblib 파일 이름 일부")
    bet_test.add_argument("--semester", type=int, help="시험 학기 번호 (기본: 마지막 학기)")
    bet_test.add_argument(
        "--refit", action="store_true", help="시험 학기보다 앞선 학기로만 다시 학습"
    )
    bet_test.add_argument("--baskets", type=int, default=500)
    bet_test.add_argument("--seed", type=int, default=0)
    bet_test.set_defaults(run=bet_test_command)

    args = parser.parse_args()
    args.run(args)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
