# 작업 계획

## 데이터 칼럼 중요도 측정

목표: Dataset 의 각 칼럼(`Course`, `Bid` 의 필드)이 곡선 모델 성능에 얼마나 기여하는지 재고, 빼도 되는 칼럼을 가린다.
곡선 모델은 과목에 몇 점을 걸면 붙을 확률을 내는 모델이다 (`bet/models/curves/`).

### 원본 칼럼 → 모델 특성

원본 칼럼 하나가 여러 특성으로 퍼져 있으므로 특성 하나씩이 아니라 원본 칼럼 단위로 묶어서 잰다.
특성 이름은 `bet/models/curves/_common.py` 의 `F_*` 상수다.

| Dataset 칼럼 | 쓰는 곳 |
| --- | --- |
| `Course.capacity` | 정원(`F_CAPACITY`), 학년 정원 비율(`F_GRADE_QUOTA_SHARE`), 과거 수요 비율(`F_LAST_DEMAND`, `F_MEAN_DEMAND`, `F_UNDERSUBSCRIBED`), Structural 의 자리 수 |
| `Course.maxMileage` | 상한(`F_MAX_MILEAGE`), 불가 비율(`F_NO_SEAT_RATE`), 탈락선 상한 처리 |
| `Course.gradeQuotas` | 학년별 정원(`F_GRADE_QUOTA`), 학년 정원 비율(`F_GRADE_QUOTA_SHARE`) |
| `Course.majorQuotaPercent` | 전공자 정원 비율(`F_MAJOR_QUOTA`) |
| `Course.credits` | 학점(`F_CREDITS`) |
| `Course.targetGrade` | 대상 학년(`F_TARGET_GRADE`) |
| `Course.classification`, `Course.college` | GBM 범주 열 |
| `Course.departure` | GBM 범주 열, 같은 학과 과거 탈락선(`F_DEPT_MEAN_CUT`, `F_DEPT_COMPETITIVE`), EmpBayes 사전분포 |
| `Course.title` | 어떤 모델도 쓰지 않는다 (표시용) |
| `Bid` 의 동점 항목 5개 (`requested`, `isGraduate`, `isFirst`, `creditCompletionRate`, `earnedBefPerAllowed`) | 탈락선 계산, 동점 승률 |

GBM 두 개(OrdinalGBM, QuantGBM)가 특성을 가장 많이 쓴다. EmpBayes 와 LastCut 은 과거 탈락선과 학과만 쓴다.

### 측정 방법

| 방법 | 원리 | 장점 | 단점 |
| --- | --- | --- | --- |
| 묶음 순열 중요도 | 시험 학기에서 한 원본 칼럼에서 나온 특성들을 함께 무작위로 섞고, 성능이 얼마나 떨어지는지 잰다 | 다시 학습하지 않아 몇 분이면 된다 | 서로 비슷한 칼럼끼리는 서로를 대신해서 중요도가 실제보다 낮게 나온다 |
| 칼럼 빼고 다시 학습 | 그 칼럼 없이 다시 학습해 `run_test` 지표를 비교한다 | "빼도 되는가"에 직접 답한다. 최종 지표(ECE, 효용)로 판단한다 | 칼럼마다 다시 학습하므로 느리다 |
| SHAP | GBM 예측을 특성별 기여로 나눈다 | 과목별로 "왜 이 확률인지" 설명할 수 있어 서비스 설명용으로도 쓸 수 있다 | `shap` 패키지가 추가로 필요하다. 중요도 판단에는 앞의 두 방법이면 충분하다 |

### 순서

1. 시험 학기 4051 에서 OrdinalGBM 의 묶음 순열 중요도로 원본 칼럼 순위를 매긴다.
   성능은 시험 학기 집단의 탈락선 로그 손실(`ensemble.cut_log_loss`)로 잰다.
2. 중요도가 낮게 나온 칼럼만 빼고 다시 학습해, `run_test` 지표(입찰자 ECE, LogLoss, 효용 ÷ 사후 최적)가 변하지 않는지 확인한다.
3. 1번 결과는 비슷한 칼럼끼리 서로를 대신해 낮게 나올 수 있으므로, 2번 확인 없이 칼럼을 지우지 않는다.

구현 위치 제안: `bet/feature_importance.py` (실행: `python -m bet.feature_importance`).
