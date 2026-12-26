from fastapi import FastAPI
from app.core.config import (
    APP_NAME,
    APP_VERSION,
    APP_ENV,
    AGENT_ROLES
)

app = FastAPI(
    title=APP_NAME,
    version=APP_VERSION,
    description="Autonomous Multi-Agent Software Engineering Platform"
)


@app.get("/")
def root():
    return {
        "project": APP_NAME,
        "version": APP_VERSION,
        "message": "CodeSentinel AI backend is running"
    }


@app.get("/health")
def health():
    return {
        "status": "healthy",
        "service": APP_NAME
    }


@app.get("/api/v1/system")
def system_info():
    return {
        "name": APP_NAME,
        "version": APP_VERSION,
        "environment": APP_ENV,
        "agent_roles": AGENT_ROLES,
        "implemented_agents": [],
        "architecture_status": "foundation_ready"
    }


from app.api.repository_routes import router as repository_router
app.include_router(repository_router)


from app.api.intelligence_routes import router as intelligence_router
app.include_router(intelligence_router)



from app.api.advanced_analysis_routes import router as advanced_analysis_router
app.include_router(advanced_analysis_router)



from app.api.coder_tester_routes import router as coder_tester_router
app.include_router(coder_tester_router)



from app.api.workflow_routes import router as workflow_router
app.include_router(workflow_router)


from app.api.governance_routes import router as governance_router
app.include_router(governance_router)



from app.core.security import PlatformSecurityMiddleware
app.add_middleware(PlatformSecurityMiddleware)

from app.api.platform_routes import router as platform_router
app.include_router(platform_router)

