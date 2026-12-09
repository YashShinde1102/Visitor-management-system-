from contextlib import asynccontextmanager

from fastapi import FastAPI

from . import models
from .database import Base, engine
from .routers import alerts, auth_routes, badges, checkin, spot_requests, visitors
from .scheduler import start_scheduler, stop_scheduler


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    start_scheduler()
    yield
    stop_scheduler()


app = FastAPI(
    title="Visitor Management System",
    description="Visitor registration, approval, check-in and overstay monitoring.",
    version="1.0.0",
    lifespan=lifespan,
)

app.include_router(auth_routes.router)
app.include_router(visitors.router)
app.include_router(spot_requests.router)
app.include_router(checkin.router)
app.include_router(badges.router)
app.include_router(alerts.router)


@app.get("/", tags=["Health"])
def health():
    return {"status": "ok"}
