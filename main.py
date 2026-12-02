from fastapi import FastAPI

app = FastAPI(title="Shop report API")


@app.get("/health")
def health():
    return {"status": "ok"}
