from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from strawberry.fastapi import GraphQLRouter

from apps.admin.schema import schema
from libs.config import get_settings
from libs.graphql import get_context

app = FastAPI(title="admin")
settings = get_settings()
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_url],
    # 로컬 개발에서만: 프론트가 3000 이 아닌 포트로 떠도 막지 않는다
    allow_origin_regex=r"http://(localhost|127\.0\.0\.1)(:\d+)?"
    if settings.is_development
    else None,
    # 로그인 세션 쿠키를 주고받는다
    allow_credentials=True,
    allow_methods=["POST", "GET", "OPTIONS"],
    allow_headers=["content-type"],
)
app.include_router(GraphQLRouter(schema, context_getter=get_context), prefix="/graphql")
