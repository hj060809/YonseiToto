"""client GraphQL 스키마: 도메인별 Query·Mutation 을 하나로 합친다.

도메인마다 types.py (GraphQL 타입) 와 schema.py (Query·Mutation) 를 둔다.
"""

import strawberry
from strawberry.extensions import MaskErrors
from strawberry.tools import merge_types

from apps.client.account.schema import AccountMutation, AccountQuery
from apps.client.catalog.schema import CatalogQuery
from apps.client.mileage.schema import MileageMutation, MileageQuery
from apps.client.planning.schema import PlanningMutation, PlanningQuery
from apps.client.semester.schema import SemesterMutation, SemesterQuery
from apps.client.timetable.schema import TimetableMutation, TimetableQuery
from libs.graphql import BusinessException


@strawberry.type
class HealthQuery:
    @strawberry.field
    def health(self) -> str:
        return "ok"


Query = merge_types(
    "Query",
    (
        HealthQuery,
        CatalogQuery,
        AccountQuery,
        SemesterQuery,
        PlanningQuery,
        TimetableQuery,
        MileageQuery,
    ),
)
Mutation = merge_types(
    "Mutation",
    (
        AccountMutation,
        SemesterMutation,
        PlanningMutation,
        TimetableMutation,
        MileageMutation,
    ),
)


def _should_mask(error) -> bool:
    # 학생에게 보여 줄 오류(BusinessException, code 가 있음)와 입력 형식 오류는 그대로,
    # 그 밖의 서버 오류는 내용을 숨긴다
    if error.original_error is None:
        return False
    return not (error.extensions and "code" in error.extensions)


class _Schema(strawberry.Schema):
    def process_errors(self, errors, execution_context=None) -> None:
        # 학생에게 보여 주려고 일부러 낸 오류 (BusinessException) 는
        # 서버 로그에 traceback 을 남기지 않는다
        unexpected = [e for e in errors if not isinstance(e.original_error, BusinessException)]
        if unexpected:
            super().process_errors(unexpected, execution_context)


schema = _Schema(
    query=Query,
    mutation=Mutation,
    extensions=[MaskErrors(should_mask_error=_should_mask, error_message="서버 오류가 났어요.")],
)
