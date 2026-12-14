"""
Web API for the two-agent conversation.

Run from the backend folder:
    pip install -r requirements.txt fastapi uvicorn
    uvicorn server:app --reload --port 8000

Routes are defined in views.py. This file only assembles the app.
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from constants.constants import APP_TITLE, CONFIG_PATH, CORS_ALLOWED_ORIGINS, UI_DIST_DIR
from services.agent_factory import AgentFactory
from services.conversation_service import ConversationService
from services.conversation_streamer import ConversationStreamer
from services.error_describer import ErrorDescriber
from services.settings import Settings
from utils.logging_setup import LoggingSetup
from views import ConfigView, ConversationView, HealthView


class AppFactory:
    def create(self) -> FastAPI:
        LoggingSetup().configure()
        settings = Settings(CONFIG_PATH)

        agent_factory = AgentFactory(settings)
        service = ConversationService(settings, agent_factory)
        streamer = ConversationStreamer(service, ErrorDescriber(settings))

        app = FastAPI(title=APP_TITLE)
        app.add_middleware(
            CORSMiddleware,
            allow_origins=CORS_ALLOWED_ORIGINS,
            allow_methods=["*"],
            allow_headers=["*"],
        )
        app.include_router(HealthView().router)
        app.include_router(ConfigView(settings).router)
        app.include_router(ConversationView(settings, streamer).router)

        # Serve the built UI from the same origin. Mounted last so /api routes take priority.
        if UI_DIST_DIR.is_dir():
            app.mount("/", StaticFiles(directory=UI_DIST_DIR, html=True), name="ui")
        return app


app = AppFactory().create()
