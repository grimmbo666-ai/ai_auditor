from fastapi import FastAPI

from app.api.router import router
from app.core.logging import logger
from app.exceptions.handlers import register_exception_handlers

logger.info("Starting AI Auditor Backend")

app = FastAPI(title="AI Auditor")

register_exception_handlers(app)

app.include_router(router)

logger.info("Backend started successfully")
