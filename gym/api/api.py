"""Gym REST API base configurations."""

import os

from dotenv import load_dotenv
from ninja import NinjaAPI

from .auth import JWTAuth, router as auth_router

load_dotenv()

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


@api.get("/hello", tags=["Hello"])
def hello(request):
    return {"message": "Hello, World!"}


@api.get("/hello/{name}", tags=["Hello"])
def hello_name(request, name: str):
    return {"message": f"Hello, {name}!"}
