from ninja import NinjaAPI

api = NinjaAPI(
    title="Gym API Rest",
    version="1.0.0",
    description="A REST API built for to managment Gym"
)

@api.get("/hello")
def hello(request):
    return {"message": "Hello, World!"}

@api.get("/hello/{name}")
def hello_name(request, name: str):
    return {"message": f"Hello, {name}!"}
