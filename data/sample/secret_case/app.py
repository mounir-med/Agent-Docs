from fastapi import FastAPI

app=FastAPI()
@app.get("/safe")
def safe(): return True
