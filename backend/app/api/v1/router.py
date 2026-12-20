from fastapi import APIRouter

from app.api.v1 import (
    ai,
    application_workflow,
    applications,
    copilot,
    facts,
    health,
    interviews,
    jobs,
    profile,
    student_data,
    studio,
)

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(health.router)
api_router.include_router(ai.router)
api_router.include_router(jobs.router)
api_router.include_router(studio.router)
api_router.include_router(profile.router)
api_router.include_router(student_data.router)
api_router.include_router(facts.router)
api_router.include_router(applications.router)

api_router.include_router(application_workflow.router)

api_router.include_router(interviews.router)

api_router.include_router(copilot.router)
