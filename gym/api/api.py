"""Gym REST API base configurations."""

import os

from ninja import NinjaAPI

from api.auth import JWTAuth
from api.routers.auth import router as auth_router
from api.routers.members import router as members_router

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
api.add_router("/company", "api.routers.company.router")
api.add_router("/venues", "api.routers.venue.router")
api.add_router("/instalment-plans", "api.routers.instalment_plan.router")
api.add_router("/members", members_router, tags=["Members"])
api.add_router("/entries", "api.routers.access_control.router")
api.add_router("/contracts", "api.routers.contracts.router")
