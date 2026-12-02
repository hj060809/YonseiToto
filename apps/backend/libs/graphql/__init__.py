from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession
from strawberry.fastapi import BaseContext

from libs.db import get_session


class Context(BaseContext):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__()
        self.session = session


async def get_context(session: AsyncSession = Depends(get_session)) -> Context:
    return Context(session)
