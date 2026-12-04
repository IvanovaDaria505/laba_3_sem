from urllib.parse import quote

from fastapi import APIRouter, Response

from ..dependencies import Game
from ..dto import ApiErrorResponse, CreateHeroRequest, HeroResponse

router = APIRouter(
    prefix="/api/v1/heroes",
    tags=["Герои"],
)


@router.get("", summary="Список героев")
def heroes(game: Game) -> list[HeroResponse]:
    return game.heroes()


@router.get(
    "/{heroName}",
    summary="Герой, инвентарь, экипировка и достижения",
    responses={404: {"model": ApiErrorResponse, "description": "Герой не найден"}},
)
def hero(heroName: str, game: Game) -> HeroResponse:
    return game.hero(heroName)


@router.post(
    "",
    status_code=201,
    summary="Создать героя",
    responses={
        201: {
            "description": "Герой создан",
            "headers": {
                "Location": {
                    "description": "Адрес созданного героя",
                    "schema": {"type": "string"},
                }
            },
        },
        409: {"model": ApiErrorResponse, "description": "HERO_NAME_TAKEN — имя уже занято"},
    },
)
def create_hero(
    request: CreateHeroRequest,
    response: Response,
    game: Game,
) -> HeroResponse:
    created = game.create_hero(request)
    response.headers["Location"] = "/api/v1/heroes/" + quote(created.name, safe="")
    return created
