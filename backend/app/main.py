from contextlib import asynccontextmanager
from fastapi import FastAPI
from app.api.plans import router as plans_router
from app.database import connection, initialise

@asynccontextmanager
async def lifespan(app: FastAPI):
    initialise()
    yield

app = FastAPI(title="NetFlow", lifespan=lifespan)
app.include_router(plans_router)

@app.get("/health")
def health():
    with connection() as db:
        db.execute("SELECT 1").fetchone()
    return {"status": "ok"}
