"""로그인 확인: 리졸버가 로그인한 학생을 받는다."""

from strawberry.types import Info

from libs.auth.session import current_user
from libs.database.models.account import User
from libs.graphql import BusinessException, Context, http


async def require_user(info: Info[Context, None]) -> User:
    request, _ = http(info)
    user = await current_user(info.context.session, request)
    if user is None:
        raise BusinessException("로그인해 주세요.", "UNAUTHENTICATED")
    return user
