"""Gym REST API base configurations."""

import os

from ninja import NinjaAPI

from api.auth import JWTAuth, router as auth_router
from api.entries import router as entries_router
from api.members import router as members_router
from api.schemas import HelloResponse

api = NinjaAPI(
    auth=JWTAuth(),
    title=os.getenv("PROJECT_NAME", "Gym REST API"),
    version=os.getenv("PROJECT_VERSION", "0.0.1"),
    description=os.getenv(
        "PROJECT_SUMMARY",
        "An REST API for to managment Gym.",
    ),
)

api.add_router("/auth", auth_router, tags=["Authentication"])
api.add_router("/members", members_router, tags=["Members"])
api.add_router("/entries", entries_router, tags=["Entries"])


@api.get(
    "/hello",
    auth=None,
    response=HelloResponse,
    summary="I say Hello",
    description="Show a tradicional Hello World message.",
    tags=["Hello"],
)
def hello(request):
    return {"message": "Hello, World!"}


@api.get(
    "/hello/{name}",
    auth=None,
    summary="I say Hello with your name",
    description="Show a tradicional Hello World message with your name.",
    tags=["Hello"],
)
def hello_name(request, name: str):
    return {"message": f"Hello, {name}!"}
