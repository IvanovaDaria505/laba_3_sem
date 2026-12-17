from asyncio import Lock
from pathlib import Path
import sys

from fastapi import FastAPI

PROJECT_ROOT = Path(__file__).resolve().parent.parent
for folder in ("laba_03", "laba_04"):
    path_str = str(PROJECT_ROOT / folder)
    if path_str not in sys.path:
        sys.path.insert(0, path_str)

from game_facade import GameFacade

from .api_service import GameApiService
from .controllers import catalog, gameplay, heroes
from .dto import ApiErrorResponse
from .errors import register_handlers


def create_app(save_file: Path | None = None, database_url: str | None = None) -> FastAPI:
    app = FastAPI(
        title="REST API — RPG Game",
        description="REST API для игровой системы из лабораторных работ",
        version="1.0.0",
        docs_url="/docs",
        openapi_url="/openapi",
        swagger_ui_parameters={"tryItOutEnabled": True},
        responses={
            "4XX": {"model": ApiErrorResponse, "description": "Ошибка запроса"},
            500: {"model": ApiErrorResponse, "description": "Внутренняя ошибка сервера"},
        },
    )

    if save_file is None:
        save_directory = Path(__file__).parent / "saves"
        save_directory.mkdir(parents=True, exist_ok=True)
        save_file = save_directory / "heroes.json"

    repository = None
    if database_url is not None:
        from laba_07.database import open_database
        from laba_07.repository import SqlAlchemyHeroRepository

        engine = open_database(database_url)
        app.state.database_engine = engine
        repository = SqlAlchemyHeroRepository(engine)

    game_facade = GameFacade(str(save_file), repository=repository)
    app.state.game = GameApiService(game_facade)
    app.state.game_lock = Lock()

    app.include_router(catalog.router)
    app.include_router(heroes.router)
    app.include_router(gameplay.router)

    register_handlers(app)

    return app


app = create_app()

