"""Hello Router for the gym API."""

from ninja import Router

from api.schemas import HelloResponse

router = Router(tags=["Hello"])


@router.get(
    "/",
    auth=None,
    response=HelloResponse,
    summary="I say Hello",
    description="Show a tradicional Hello World message.",
)
def hello(request):
    return {"message": "Hello, World!"}


@router.get(
    "/{name}",
    auth=None,
    summary="I say Hello with your name",
    description="Show a tradicional Hello World message with your name.",
)
def hello_name(request, name: str):
    return {"message": f"Hello, {name}!"}
