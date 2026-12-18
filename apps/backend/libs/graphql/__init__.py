"""client·admin GraphQL 이 같이 쓰는 것: 요청 context, 학생에게 보일 오류."""

from typing import cast

from fastapi import Depends
from graphql import GraphQLError
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.requests import Request
from starlette.responses import Response
from strawberry.fastapi import BaseContext
from strawberry.types import Info

from libs.database import get_session


class Context(BaseContext):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__()
        self.session = session


async def get_context(session: AsyncSession = Depends(get_session)) -> Context:
    return Context(session)


def http(info: Info[Context, None]) -> tuple[Request, Response]:
    return cast(Request, info.context.request), cast(Response, info.context.response)


class BusinessException(GraphQLError):
    """학생에게 그대로 보여 줄 오류. code 는 프론트가 경우를 가를 때 쓴다."""

    def __init__(self, message: str, code: str) -> None:
        super().__init__(message, extensions={"code": code})
