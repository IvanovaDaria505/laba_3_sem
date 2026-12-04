from game_facade import GameFacade, InventoryIndexError, item_total_price

from .api_mapper import ApiMapper
from .dto import (
    CreateHeroRequest,
    EquipmentChangeResponse,
    ExpeditionRequest,
    ExpeditionResponse,
    ExpeditionResultResponse,
    HeroClassResponse,
    HeroResponse,
    InventoryRequest,
    ItemResponse,
    LocationResponse,
    PurchaseRequest,
    TacticResponse,
    TradeResponse,
)


class GameApiService:
    """
    Сервис между HTTP-контроллерами и игровым фасадом.
    Игровые действия выполняются через GameFacade.
    """

    def __init__(self, game: GameFacade):
        self.game = game
        self.mapper = ApiMapper(game)

    def heroes(self) -> list[HeroResponse]:
        return [
            self.mapper.to_hero_response(hero)
            for hero in self.game.heroes
        ]

    def hero(self, name: str) -> HeroResponse:
        return self.mapper.to_hero_response(self.game.get_hero(name))

    def create_hero(self, request: CreateHeroRequest) -> HeroResponse:
        hero = self.game.create_hero(request.name, request.hero_class_code)
        return self.mapper.to_hero_response(hero)

    def hero_classes(self) -> list[HeroClassResponse]:
        return [
            self.mapper.to_hero_class_response(c)
            for c in self.game.hero_classes
        ]

    def locations(self) -> list[LocationResponse]:
        return [
            self.mapper.to_location_response(loc)
            for loc in self.game.locations
        ]

    def tactics(self) -> list[TacticResponse]:
        return [
            self.mapper.to_tactic_response(tactic)
            for tactic in self.game.tactics
        ]

    def shop(self) -> list[ItemResponse]:
        return [
            self.mapper.to_item_response(item)
            for item in self.game.showcase
        ]

    def buy(self, name: str, request: PurchaseRequest) -> TradeResponse:
        item = self.game.buy(name, request.item_code)
        return self.mapper.to_trade_response(
            item,
            -item_total_price(item),
            self.hero(name),
        )

    def sell(self, name: str, request: InventoryRequest) -> TradeResponse:
        hero = self.game.get_hero(name)
        if not 0 <= request.inventory_index < len(hero.inventory):
            raise InventoryIndexError()
        item = hero.inventory[request.inventory_index]
        price = self.game.sell(name, request.inventory_index)
        return self.mapper.to_trade_response(item, price, self.hero(name))

    def equip(self, name: str, request: InventoryRequest) -> EquipmentChangeResponse:
        hero = self.game.get_hero(name)
        if not 0 <= request.inventory_index < len(hero.inventory):
            raise InventoryIndexError()
        item = self.game.equip(name, request.inventory_index)
        return self.mapper.to_equipment_response(item, self.hero(name))

    def explore(self, name: str, request: ExpeditionRequest) -> ExpeditionResultResponse:
        report = self.game.explore(name, request.location_code, request.tactic_code)
        return self.mapper.to_expedition_result_response(report, self.hero(name))

    def journal(self, name: str) -> list[ExpeditionResponse]:
        self.game.get_hero(name)
        return [
            self.mapper.to_expedition_response(report)
            for report in self.game.get_journal(name)
        ]

