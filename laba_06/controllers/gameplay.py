from fastapi import APIRouter

from ..dependencies import Game
from ..dto import (
    ApiErrorResponse,
    EquipmentChangeResponse,
    ExpeditionRequest,
    ExpeditionResponse,
    ExpeditionResultResponse,
    InventoryRequest,
    PurchaseRequest,
    TradeResponse,
)

router = APIRouter(
    prefix="/api/v1/heroes/{heroName}",
    tags=["Игровые действия"],
    responses={404: {"model": ApiErrorResponse, "description": "Герой не найден"}},
)


@router.post(
    "/purchases",
    summary="Купить предмет",
    responses={409: {"model": ApiErrorResponse, "description": "INSUFFICIENT_GOLD — недостаточно золота"}},
)
def buy(
    heroName: str,
    request: PurchaseRequest,
    game: Game,
) -> TradeResponse:
    return game.buy(heroName, request)


@router.post("/sales", summary="Продать предмет из инвентаря")
def sell(
    heroName: str,
    request: InventoryRequest,
    game: Game,
) -> TradeResponse:
    return game.sell(heroName, request)


@router.post("/equipment-changes", summary="Экипировать предмет")
def equip(
    heroName: str,
    request: InventoryRequest,
    game: Game,
) -> EquipmentChangeResponse:
    return game.equip(heroName, request)


@router.post("/expeditions", summary="Отправиться в экспедицию")
def explore(
    heroName: str,
    request: ExpeditionRequest,
    game: Game,
) -> ExpeditionResultResponse:
    return game.explore(heroName, request)


@router.get("/expeditions", summary="Журнал экспедиций")
def journal(heroName: str, game: Game) -> list[ExpeditionResponse]:
    return game.journal(heroName)

