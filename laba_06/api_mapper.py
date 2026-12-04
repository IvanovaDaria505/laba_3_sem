from game_facade import (
    ACHIEVEMENTS_CATALOG,
    ExpeditionReportData,
    GameFacade,
    GameHero,
    HeroClassInfo,
    LocationInfo,
    TacticInfo,
    is_weapon,
    item_critical_chance,
    item_damage,
    item_defense,
    item_description,
    item_max_damage,
    item_min_damage,
    item_total_price,
)
from prototype import Item

from . import dto

ENCH_CODES = {
    "Острое": "sharp",
    "Огненное": "fiery",
    "Прочное": "sturdy",
    "Охранное": "warding",
}


class ApiMapper:
    """Преобразует игровые объекты из GameFacade в DTO для API."""

    def __init__(self, game: GameFacade):
        self.game = game

    def to_item_response(self, item: Item) -> dto.ItemResponse:
        weapon = is_weapon(item)
        return dto.ItemResponse(
            code=item.code,
            name=item.name,
            type="weapon" if weapon else "armor",
            description=item_description(item),
            price=item_total_price(item),
            sell_price=self.game.sell_price(item),
            damage=item_damage(item),
            min_damage=item_min_damage(item),
            max_damage=item_max_damage(item),
            critical_chance=item_critical_chance(item),
            defense=item_defense(item),
            enchantments=[
                dto.EnchantmentResponse(
                    code=ENCH_CODES.get(e.name, e.name.lower()),
                    name=e.name,
                    bonus_damage=e.bonus_damage,
                    bonus_defense=e.bonus_defense,
                    bonus_price=e.bonus_price,
                )
                for e in item.enchantments
            ],
        )

    def to_hero_class_response(
        self, hero_class: HeroClassInfo
    ) -> dto.HeroClassResponse:
        kit = self.game.get_starter_kit(hero_class.code)
        return dto.HeroClassResponse(
            code=hero_class.code,
            name=hero_class.display_name,
            base_health=hero_class.base_health,
            evasion=hero_class.evasion(),
            barrier=hero_class.barrier(),
            starter_kit=[self.to_item_response(item) for item in kit],
        )

    def to_location_response(
        self, location: LocationInfo
    ) -> dto.LocationResponse:
        return dto.LocationResponse(
            code=location.code,
            name=location.display_name,
            recommended_level=location.recommended_level,
        )

    def to_tactic_response(self, tactic: TacticInfo) -> dto.TacticResponse:
        return dto.TacticResponse(
            code=tactic.code,
            name=tactic.display_name,
            description=tactic.description,
        )

    def to_hero_response(self, hero: GameHero) -> dto.HeroResponse:
        hc = hero.hero_class
        achievements = [
            dto.AchievementResponse(
                code=ACHIEVEMENTS_CATALOG[code].code,
                name=ACHIEVEMENTS_CATALOG[code].display_name,
                description=ACHIEVEMENTS_CATALOG[code].description,
            )
            for code in hero.achievements
            if code in ACHIEVEMENTS_CATALOG
        ]
        return dto.HeroResponse(
            name=hero.name,
            hero_class_code=hc.code,
            hero_class_name=hc.display_name,
            level=hero.level,
            level_damage_bonus=hero.level_damage_bonus,
            evasion=hc.evasion(hero.level),
            barrier=hc.barrier(hero.level),
            health=hero.health,
            max_health=hero.max_health,
            experience=hero.experience,
            experience_to_next_level=hero.experience_to_next_level,
            gold=hero.gold,
            weapon=self.to_item_response(hero.weapon),
            armor=self.to_item_response(hero.armor),
            inventory=[
                dto.InventoryEntryResponse(
                    inventory_index=idx,
                    item=self.to_item_response(item),
                )
                for idx, item in enumerate(hero.inventory)
            ],
            achievements=achievements,
        )

    def to_trade_response(
        self, item: Item, gold: int, hero: dto.HeroResponse
    ) -> dto.TradeResponse:
        return dto.TradeResponse(
            item=self.to_item_response(item),
            gold_change=gold,
            hero=hero,
        )

    def to_equipment_response(
        self, item: Item, hero: dto.HeroResponse
    ) -> dto.EquipmentChangeResponse:
        return dto.EquipmentChangeResponse(
            item=self.to_item_response(item),
            hero=hero,
        )

    def to_expedition_response(
        self, report: ExpeditionReportData
    ) -> dto.ExpeditionResponse:
        battle = report.battle
        rewards = report.rewards
        return dto.ExpeditionResponse(
            seed=str(report.seed),
            location_code=report.location_code,
            tactic_code=report.tactic_code,
            battle=dto.BattleResponse(
                hero=dto.ParticipantResponse(
                    code=battle.hero.code,
                    name=battle.hero.name,
                    max_health=battle.hero.max_health,
                ),
                enemy=dto.ParticipantResponse(
                    code=battle.enemy.code,
                    name=battle.enemy.name,
                    max_health=battle.enemy.max_health,
                ),
                outcome=battle.outcome,
                events=[
                    dto.BattleEventResponse(
                        round=e.round,
                        type=e.type,
                        source=e.source,
                        target=e.target,
                        amount=e.amount,
                        target_health_after=e.target_health_after,
                    )
                    for e in battle.events
                ],
            ),
            rewards=dto.RewardsResponse(
                experience=rewards.experience,
                gold=rewards.gold,
                loot=[self.to_item_response(rewards.loot)] if rewards.loot else list(),
                levels_gained=rewards.levels_gained,
            ),
        )

    def to_expedition_result_response(
        self, report: ExpeditionReportData, hero: dto.HeroResponse
    ) -> dto.ExpeditionResultResponse:
        return dto.ExpeditionResultResponse(
            expedition=self.to_expedition_response(report),
            hero=hero,
        )
