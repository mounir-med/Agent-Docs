from fastapi import FastAPI

app = FastAPI()

def greet(name: str) -> str:
    """Return a greeting for a visitor."""
    return f"Hello, {name}"

class Greeter:
    """Greeter service."""
    def __init__(self, prefix: str = "Hello"):
        self.prefix = prefix

    def say(self, name: str) -> str:
        return f"{self.prefix}, {name}"

@app.get("/hello/{name}")
def hello(name: str):
    return {"message": greet(name)}
