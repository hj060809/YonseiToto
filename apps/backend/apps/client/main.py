from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from strawberry.fastapi import GraphQLRouter

from apps.client.schema import schema
from libs.config import get_settings
from libs.graphql import get_context

app = FastAPI(title="client")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[get_settings().frontend_url],
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(GraphQLRouter(schema, context_getter=get_context), prefix="/graphql")
