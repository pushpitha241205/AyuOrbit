import asyncio
from contextlib import asynccontextmanager, suppress
from pathlib import Path

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from sqlalchemy.orm import Session

from backend.config import get_settings
from backend.database import Base, SessionLocal, engine, get_db, utcnow
from backend.iot.mqtt_bridge import mqtt_bridge
from backend.models.user import User
from backend.routers import auth as auth_router
from backend.routers import care_network as care_network_router
from backend.routers import clinical as clinical_router
from backend.routers import i18n as i18n_router
from backend.routers import iot_ai as iot_ai_router
from backend.routers import medications as medications_router
from backend.routers import monitoring as monitoring_router
from backend.routers import users as users_router
from backend.services.auth_service import ensure_default_roles
from backend.services.clinical_service import process_appointment_reminders
from backend.services.medication_service import evaluate_escalations

settings = get_settings()
BASE_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIR = BASE_DIR / "frontend"


async def _escalation_worker(stop_event: asyncio.Event) -> None:
    """Periodically evaluate due medicine reminders and guardian/caregiver escalations."""
    while not stop_event.is_set():
        try:
            db = SessionLocal()
            try:
                evaluate_escalations(db)
                process_appointment_reminders(db)
            finally:
                db.close()
        except Exception:
            pass
        with suppress(asyncio.TimeoutError):
            await asyncio.wait_for(stop_event.wait(), timeout=15.0)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Initialize upload folder, optionally create tables/seed demo data, and start workers."""
    upload_path = BASE_DIR / settings.UPLOAD_DIR
    upload_path.mkdir(parents=True, exist_ok=True)
    try:
        if settings.AUTO_INIT_DB and engine.dialect.name == "sqlite":
            Base.metadata.create_all(bind=engine)
        db = SessionLocal()
        try:
            ensure_default_roles(db)
            if settings.AUTO_SEED_DEMO and db.query(User).count() == 0:
                from backend.seed import seed_database
                db.close()
                seed_database()
                db = SessionLocal()
        finally:
            db.close()
    except Exception:
        pass

    if settings.MQTT_ENABLED:
        mqtt_bridge.start(
            broker_host=settings.MQTT_BROKER_HOST,
            broker_port=settings.MQTT_BROKER_PORT,
            topic_prefix=settings.MQTT_TOPIC_PREFIX,
            username=settings.MQTT_USERNAME,
            password=settings.MQTT_PASSWORD,
        )

    stop_event = asyncio.Event()
    worker_task = asyncio.create_task(_escalation_worker(stop_event))
    try:
        yield
    finally:
        stop_event.set()
        worker_task.cancel()
        with suppress(asyncio.CancelledError):
            await worker_task
        mqtt_bridge.stop()


app = FastAPI(
    title="AyuOrbit API",
    description="AI-Powered Elderly Care, Smart Health Monitoring and Global Family Connection Platform",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router.router, prefix="/api/v1")
app.include_router(i18n_router.router, prefix="/api/v1")
app.include_router(users_router.router, prefix="/api/v1")
app.include_router(care_network_router.router, prefix="/api/v1")
app.include_router(medications_router.router, prefix="/api/v1")
app.include_router(clinical_router.router, prefix="/api/v1")
app.include_router(monitoring_router.router, prefix="/api/v1")
app.include_router(iot_ai_router.router, prefix="/api/v1")


@app.get("/api/v1/health", tags=["System"])
def health_check(db: Session = Depends(get_db)):
    """Verify API availability and MySQL database connectivity."""
    db_status = "ok"
    try:
        db.execute(text("SELECT 1"))
    except Exception as exc:
        db_status = f"error: {type(exc).__name__}"

    return {
        "app": settings.APP_NAME,
        "status": "ok" if db_status == "ok" else "degraded",
        "database": db_status,
        "utc_time": utcnow().isoformat(),
    }


if FRONTEND_DIR.exists():
    app.mount("/", StaticFiles(directory=str(FRONTEND_DIR), html=True), name="frontend")
