from contextlib import asynccontextmanager
from pathlib import Path

import os
from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles

from api.dependencies import gateway
from api.schemas import ChatRequest, ChatResponseModel
from api.openai_routes import EventStream, authorize_completion, close_stream, open_stream, router as openai_router, run_completion
from api.admin_routes import router as admin_router
from api.invite_routes import router as invite_router
from api.dashboard_routes import router as dashboard_router
from api.playground_routes import router as playground_router
from api.auth_routes import router as auth_router
from api.errors import register_exception_handlers
from database import initialize_database


@asynccontextmanager
async def lifespan(application: FastAPI):
    """Initialize the application database before serving requests."""
    initialize_database()
    gateway.tracker.enable_database()
    yield

app = FastAPI(
    title="Rim",
    version="1.0.0",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin.strip() for origin in os.getenv("RIM_CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(",") if origin.strip()],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(openai_router)
app.include_router(admin_router)
app.include_router(invite_router)
app.include_router(dashboard_router)
app.include_router(playground_router)
app.include_router(auth_router)
register_exception_handlers(app)

FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend" / "dist"


class DashboardFiles(StaticFiles):
    """Serves the built frontend, or says how to build it if that is missing."""

    def __init__(self, directory: Path):
        # The build may be created after the server starts.
        super().__init__(directory=directory, html=True, check_dir=False)
        self.index = directory / "index.html"

    async def __call__(self, scope, receive, send) -> None:
        if self.index.is_file():
            await super().__call__(scope, receive, send)
            return
        response = HTMLResponse(
            "<h1>Dashboard not built</h1><p>Run <code>npm install</code> and <code>npm run build</code>"
            " in the <code>frontend</code> folder, then reload this page.</p>",
            status_code=503,
        )
        await response(scope, receive, send)


app.mount("/dashboard", DashboardFiles(FRONTEND_DIR), name="dashboard-ui")

@app.get("/")
def home():
    return {
        "message": "Rim API",
        "status": "running",
    }


@app.get("/health")
def health():
    return {
        "status": "ok",
    }


@app.get("/providers")
def providers():
    return gateway.registry.list()


@app.post("/chat", response_model=ChatResponseModel)
def chat(request: ChatRequest, api_key: dict = Depends(authorize_completion)):

    response = run_completion(request.prompt, api_key, system_prompt=request.system_prompt)

    return {
        "provider": response.provider,
        "model": response.model,
        "content": response.content,

        "input_tokens": response.usage.input_tokens,
        "output_tokens": response.usage.output_tokens,
        "total_tokens": response.usage.total_tokens,

        "latency_ms": response.latency_ms,
        "cost": response.cost,
        "cached": response.metadata.get("cached", False),
    }

@app.get('/models')
def models():
    result = {}

    for provider in gateway.registry.providers.values():
        result[provider.name] = provider.list_models()

    return result

@app.get("/metrics")
def metrics():
    return {
        "status": "coming soon"
    }


@app.post("/chat/stream")
def chat_stream(request: ChatRequest, api_key: dict = Depends(authorize_completion)):

    prepared = open_stream(request.prompt, api_key, system_prompt=request.system_prompt)

    def generate():
        success = None
        try:
            for chunk in prepared.deltas():
                yield f"data: {chunk}\n\n"
            success = True
        except Exception:
            success = False
            raise
        finally:
            close_stream(prepared, request.prompt, api_key, success)

        yield "event: done\ndata: [DONE]\n\n"

    return EventStream(generate())
    


