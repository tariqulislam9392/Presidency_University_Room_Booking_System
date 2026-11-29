
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.core.config import settings
from app.database import Base, engine

# Import models so SQLAlchemy can register their tables
from app.models import user, room, booking

# Import API routers
from app.routers import auth, rooms, bookings


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Create database tables
    Base.metadata.create_all(bind=engine)

    yield


app = FastAPI(
    title=settings.APP_NAME,
    description="University Room Booking System API",
    version="1.0.0",
    lifespan=lifespan,
)


# Register API routers
app.include_router(auth.router)
app.include_router(rooms.router)
app.include_router(bookings.router)


@app.get("/")
def home():
    return {
        "message": "University Room Booking System API is running",
        "status": "success",
    }


@app.get("/health")
def health_check():
    return {
        "status": "healthy",
    }
