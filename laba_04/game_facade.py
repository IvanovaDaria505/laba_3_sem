from __future__ import annotations

import sys
from dataclasses import dataclass, field
from pathlib import Path

LAB3_PATH = str(Path(__file__).resolve().parent.parent / "laba_03")
if LAB3_PATH not in sys.path:
    sys.path.insert(0, LAB3_PATH)

from abstract_factory import MageKitFactory, RangerKitFactory, WarriorKitFactory
from chain import ArmorHandler, BarrierHandler, EvasionHandler
from damage import Damage
from enemy import Dragon, Enemy, Goblin
from observer import AchievementTracker, ExpeditionJournal, GameEvent, GameEventPublisher, GameEventType
from prototype import FIERY, SHARP, STURDY, WARDING, Enchantment, Item, ItemCatalog
from repository import CachingHeroRepository, FileHeroRepository
from singleton import Dice
from strategy import AggressiveStrategy, BalancedStrategy, CautiousStrategy, CombatStrategy


class HeroNotFoundError(ValueError):
    def __init__(self, name: str):
        super().__init__(f"Герой с именем {name} не существует")


class HeroAlreadyExistsError(ValueError):
    def __init__(self, name: str):
        super().__init__(f"Герой с именем {name} уже существует")


class InsufficientGoldError(ValueError):
    def __init__(self, price: int, gold: int):
        super().__init__(f"Не хватает золота: нужно {price}, есть {gold}")


class UnknownCodeError(ValueError):
    def __init__(self, entity: str, code: str):
        super().__init__(f"{entity} с кодом '{code}' не существует")


class InventoryIndexError(ValueError):
    def __init__(self):
        super().__init__("Нет предмета с таким индексом")


MAX_NAME_LENGTH = 20
STARTING_GOLD = 50
HEALTH_PER_LEVEL = 15
DAMAGE_PER_LEVEL = 3
EXPERIENCE_PER_LEVEL = 100

ENCHANTMENTS_BY_NAME: dict[str, Enchantment] = {
    e.name: e for e in (SHARP, FIERY, STURDY, WARDING)
}

ARMOR_CODES = {"chainmail", "leather", "robe", "plate_armor"}
BASE_WEAPON_DAMAGE = {
    "sword": 12,
    "bow": 10,
    "staff": 14,
    "iron_sword": 17,
    "dragon_blade": 28,
}
BASE_ARMOR_DEFENSE = {
    "chainmail": 0.30,
    "leather": 0.20,
    "robe": 0.10,
    "plate_armor": 0.45,
}
BOW_CRIT_CHANCE = {"bow": 0.30}
STAFF_SCATTER = {"staff": 4}


def item_total_price(item: Item) -> int:
    return item.price + sum(e.bonus_price for e in item.enchantments)


def is_weapon(item: Item) -> bool:
    return item.code not in ARMOR_CODES


def item_damage(item: Item) -> int | None:
    if not is_weapon(item):
        return None
    return BASE_WEAPON_DAMAGE.get(item.code, 12) + item.damage_bonus


def item_min_damage(item: Item) -> int | None:
    dmg = item_damage(item)
    if dmg is None:
        return None
    if item.code in STAFF_SCATTER:
        return max(1, dmg - STAFF_SCATTER[item.code])
    return dmg


def item_max_damage(item: Item) -> int | None:
    dmg = item_damage(item)
    if dmg is None:
        return None
    if item.code in STAFF_SCATTER:
        return dmg + STAFF_SCATTER[item.code]
    return dmg


def item_critical_chance(item: Item) -> float | None:
    if not is_weapon(item):
        return None
    return BOW_CRIT_CHANCE.get(item.code)


def item_defense(item: Item) -> float | None:
    if is_weapon(item):
        return None
    base = BASE_ARMOR_DEFENSE.get(item.code, 0.10)
    return min(0.75, base + item.defense)


def item_description(item: Item) -> str:
    ench = f" [{', '.join(e.name for e in item.enchantments)}]" if item.enchantments else ""
    if is_weapon(item):
        if item.code in STAFF_SCATTER:
            return f"урон {item_min_damage(item)}-{item_max_damage(item)}{ench}"
        crit = item_critical_chance(item)
        if crit:
            return f"урон {item_damage(item)}, шанс крита {round(crit * 100)}%{ench}"
        return f"урон {item_damage(item)}{ench}"
    return f"защита {round((item_defense(item) or 0) * 100)}%{ench}"


@dataclass(frozen=True)
class AchievementInfo:
    code: str
    display_name: str
    description: str


ACHIEVEMENTS_CATALOG: dict[str, AchievementInfo] = {
    "first-blood": AchievementInfo("first-blood", "Первая кровь", "Одержать первую победу в экспедиции"),
    "veteran": AchievementInfo("veteran", "Ветеран", "Достичь 3-го уровня"),
    "dragon-slayer": AchievementInfo("dragon-slayer", "Убийца драконов", "Победить Древнего дракона"),
}


@dataclass(frozen=True)
class HeroClassInfo:
    code: str
    display_name: str
    base_health: int
    factory_cls: type

    def evasion(self, level: int = 1) -> float:
        if self.code == "ranger":
            return 0.15
        if self.code == "mage" and level >= 3:
            return 0.10
        return 0.0

    def barrier(self, level: int = 1) -> int:
        if self.code == "mage":
            return 30
        if self.code == "warrior" and level >= 3:
            return 20
        if self.code == "ranger" and level >= 5:
            return 15
        return 0


HERO_CLASSES: dict[str, HeroClassInfo] = {
    "warrior": HeroClassInfo("warrior", "Воин", 120, WarriorKitFactory),
    "ranger": HeroClassInfo("ranger", "Следопыт", 100, RangerKitFactory),
    "mage": HeroClassInfo("mage", "Маг", 85, MageKitFactory),
}


@dataclass(frozen=True)
class LocationInfo:
    code: str
    display_name: str
    recommended_level: int


LOCATIONS: dict[str, LocationInfo] = {
    "forest": LocationInfo("forest", "Мистический лес", 1),
    "haunted-manor": LocationInfo("haunted-manor", "Проклятый особняк", 2),
    "crypt": LocationInfo("crypt", "Заброшенный склеп", 3),
    "dragon-lair": LocationInfo("dragon-lair", "Логово дракона", 5),
}


@dataclass(frozen=True)
class TacticInfo:
    code: str
    display_name: str
    description: str
    strategy: CombatStrategy


TACTICS: dict[str, TacticInfo] = {
    "balanced": TacticInfo(
        "balanced", "Баланс", "Сбалансированный подход: стандартная атака и защита.", BalancedStrategy()
    ),
    "aggressive": TacticInfo(
        "aggressive", "Натиск", "Повышенный урон (+50%), но герой получает больше урона.", AggressiveStrategy()
    ),
    "cautious": TacticInfo(
        "cautious", "Осторожность", "Сниженный входящий урон (-35%), но слабее атаки.", CautiousStrategy()
    ),
}


@dataclass
class GameHero:
    name: str
    hero_class: HeroClassInfo
    weapon: Item
    armor: Item
    level: int = 1
    gold: int = STARTING_GOLD
    experience: int = 0
    health: int = 0
    inventory: list[Item] = field(default_factory=list)
    achievements: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        if self.health <= 0:
            self.health = self.max_health

    @property
    def max_health(self) -> int:
        return self.hero_class.base_health + (self.level - 1) * HEALTH_PER_LEVEL

    @property
    def level_damage_bonus(self) -> int:
        return (self.level - 1) * DAMAGE_PER_LEVEL

    @property
    def experience_to_next_level(self) -> int:
        return self.level * EXPERIENCE_PER_LEVEL

    def build_defense_chain(self):
        evasion = self.hero_class.evasion(self.level)
        barrier = self.hero_class.barrier(self.level)
        armor_handler = ArmorHandler(item_defense(self.armor) or 0.0)
        first = armor_handler
        if evasion > 0:
            first = EvasionHandler(evasion)
            first.set_next(armor_handler)
        if barrier > 0:
            armor_handler.set_next(BarrierHandler(barrier))
        return first

    def equip(self, index: int) -> Item:
        item = self.inventory[index]
        if is_weapon(item):
            self.inventory.pop(index)
            self.inventory.append(self.weapon)
            self.weapon = item
        else:
            self.inventory.pop(index)
            self.inventory.append(self.armor)
            self.armor = item
        return item

    def unlock(self, code: str) -> None:
        if code in ACHIEVEMENTS_CATALOG and code not in self.achievements:
            self.achievements.append(code)


@dataclass
class BattleEventData:
    round: int
    type: str
    source: str
    target: str
    amount: int
    target_health_after: int


@dataclass
class ParticipantData:
    code: str
    name: str
    max_health: int


@dataclass
class BattleData:
    hero: ParticipantData
    enemy: ParticipantData
    outcome: str
    events: list[BattleEventData]


@dataclass
class RewardsData:
    experience: int
    gold: int
    loot: Item | None
    levels_gained: int


@dataclass
class ExpeditionReportData:
    seed: int
    location_code: str
    tactic_code: str
    battle: BattleData
    rewards: RewardsData


class ExtendedCatalog(ItemCatalog):
    def __init__(self) -> None:
        super().__init__()
        self._prototypes["plate_armor"] = Item("plate_armor", "Латный доспех", 140)


class GameFacade:
    def __init__(self, save_path: str | Path = "saves/heroes.json", repository=None):
        self._catalog = ExtendedCatalog()
        self.repository = repository or CachingHeroRepository(FileHeroRepository(Path(save_path)))
        self.events = GameEventPublisher()
        self.achievements = AchievementTracker()
        self.journal = ExpeditionJournal()
        for event_type in (GameEventType.VICTORY, GameEventType.DEFEAT):
            self.events.subscribe(event_type, self.journal)
        self.events.subscribe(GameEventType.VICTORY, self.achievements)
        self._showcase_codes = ["iron_sword", "bow", "staff", "chainmail", "plate_armor", "dragon_blade"]

    @property
    def hero_classes(self) -> list[HeroClassInfo]:
        return list(HERO_CLASSES.values())

    def get_starter_kit(self, code: str) -> tuple[Item, Item]:
        if code not in HERO_CLASSES:
            raise UnknownCodeError("Класс героя", code)
        factory = HERO_CLASSES[code].factory_cls(self._catalog)
        return factory.create_weapon(), factory.create_armor()

    @property
    def locations(self) -> list[LocationInfo]:
        return list(LOCATIONS.values())

    @property
    def tactics(self) -> list[TacticInfo]:
        return list(TACTICS.values())

    @property
    def showcase(self) -> list[Item]:
        return [self._catalog.create(code) for code in self._showcase_codes]

    def sell_price(self, item: Item) -> int:
        return max(1, item_total_price(item) // 2)

    def _serialize_item(self, item: Item) -> dict:
        return {
            "code": item.code,
            "enchantments": [e.name for e in item.enchantments],
        }

    def _deserialize_item(self, data: dict) -> Item:
        item = self._catalog.create(data["code"])
        for ench_name in data.get("enchantments", list()):
            if ench_name in ENCHANTMENTS_BY_NAME:
                item.enchant(ENCHANTMENTS_BY_NAME[ench_name])
        return item

    def _serialize_hero(self, hero: GameHero) -> dict:
        return {
            "name": hero.name,
            "heroClass": hero.hero_class.code,
            "level": hero.level,
            "experience": hero.experience,
            "gold": hero.gold,
            "health": hero.health,
            "weapon": self._serialize_item(hero.weapon),
            "armor": self._serialize_item(hero.armor),
            "inventory": [self._serialize_item(i) for i in hero.inventory],
            "achievements": list(hero.achievements),
        }

    def _deserialize_hero(self, data: dict) -> GameHero:
        hero_class = HERO_CLASSES.get(data.get("heroClass", "warrior"), HERO_CLASSES["warrior"])
        weapon_raw = data.get("weapon")
        armor_raw = data.get("armor")
        if weapon_raw and armor_raw:
            weapon = self._deserialize_item(weapon_raw)
            armor = self._deserialize_item(armor_raw)
        else:
            weapon, armor = self.get_starter_kit(hero_class.code)
        return GameHero(
            name=data["name"],
            hero_class=hero_class,
            weapon=weapon,
            armor=armor,
            level=data.get("level", 1),
            gold=data.get("gold", STARTING_GOLD),
            experience=data.get("experience", 0),
            health=data.get("health", 0),
            inventory=[self._deserialize_item(i) for i in data.get("inventory", list())],
            achievements=list(data.get("achievements", list())),
        )

    @property
    def heroes(self) -> list[GameHero]:
        return [self._deserialize_hero(raw) for raw in self.repository.find_all()]

    def get_hero(self, name: str) -> GameHero:
        raw = self.repository.find_by_name(name)
        if raw is None:
            raise HeroNotFoundError(name)
        return self._deserialize_hero(raw)

    def create_hero(self, name: str, hero_class: str = "warrior") -> GameHero:
        if self.repository.find_by_name(name) is not None:
            raise HeroAlreadyExistsError(name)
        if hero_class not in HERO_CLASSES:
            raise UnknownCodeError("Класс героя", hero_class)

        weapon, armor = self.get_starter_kit(hero_class)
        hero = GameHero(name=name, hero_class=HERO_CLASSES[hero_class], weapon=weapon, armor=armor)
        self.repository.save(self._serialize_hero(hero))
        return hero

    def buy(self, hero_name: str, item_code: str) -> Item:
        hero = self.get_hero(hero_name)
        if item_code not in self._showcase_codes:
            raise UnknownCodeError("Предмет", item_code)
        item = self._catalog.create(item_code)
        price = item_total_price(item)
        if hero.gold < price:
            raise InsufficientGoldError(price, hero.gold)
        hero.gold -= price
        hero.inventory.append(item)
        self.repository.save(self._serialize_hero(hero))
        return item

    def sell(self, hero_name: str, index: int) -> int:
        hero = self.get_hero(hero_name)
        if not 0 <= index < len(hero.inventory):
            raise InventoryIndexError()
        item = hero.inventory.pop(index)
        price = self.sell_price(item)
        hero.gold += price
        self.repository.save(self._serialize_hero(hero))
        return price

    def equip(self, hero_name: str, index: int) -> Item:
        hero = self.get_hero(hero_name)
        if not 0 <= index < len(hero.inventory):
            raise InventoryIndexError()
        item = hero.equip(index)
        self.repository.save(self._serialize_hero(hero))
        return item

    def _spawn_enemy(self, location_code: str) -> tuple[str, Enemy, int]:
        if location_code == "forest":
            return "goblin", Goblin(), 30
        if location_code == "haunted-manor":
            return "ghost", Enemy(name="Призрак особняка", health=80, damage=12, experience_reward=65), 50
        if location_code == "crypt":
            return "skeleton", Enemy(name="Скелет-страж", health=120, damage=16, experience_reward=100), 75
        if location_code == "dragon-lair":
            return "dragon", Dragon(), 400
        raise UnknownCodeError("Локация", location_code)

    def explore(self, hero_or_name, location_or_strategy=None, tactic_or_enemy=None):
        if isinstance(hero_or_name, dict):
            hero = hero_or_name
            strategy = location_or_strategy or BalancedStrategy()
            enemy = tactic_or_enemy or Goblin()
            hero_health = 100
            round_no = 0
            while hero_health > 0 and enemy.alive:
                round_no += 1
                action = strategy.choose_action(round_no)
                enemy.receive_hit(round(15 * action.attack_multiplier))
                if enemy.alive:
                    hero_health -= round(enemy.roll_damage().damage * action.incoming_multiplier)
            victory = hero_health > 0
            report = {"enemy": enemy.name, "victory": victory, "rounds": round_no}
            hero["health"] = max(0, hero_health)
            return report

        hero = self.get_hero(hero_or_name)
        location_code = location_or_strategy
        tactic_code = tactic_or_enemy
        if location_code not in LOCATIONS:
            raise UnknownCodeError("Локация", location_code)
        if tactic_code not in TACTICS:
            raise UnknownCodeError("Тактика", tactic_code)

        tactic = TACTICS[tactic_code].strategy
        enemy_code, enemy, max_gold_reward = self._spawn_enemy(location_code)

        dice = Dice.get_instance()
        seed = dice.roll(1, 1_000_000)
        dice.reseed(seed)

        hero.health = hero.max_health
        defense_chain = hero.build_defense_chain()
        events: list[BattleEventData] = list()
        round_no = 0

        while hero.health > 0 and enemy.alive:
            round_no += 1
            action = tactic.choose_action(round_no)

            if tactic_code == "aggressive":
                events.append(BattleEventData(round_no, "power_strike", "hero", "enemy", 0, enemy.health))
            elif tactic_code == "cautious":
                events.append(BattleEventData(round_no, "defend", "hero", "hero", 0, hero.health))

            min_d = item_min_damage(hero.weapon) or 10
            max_d = item_max_damage(hero.weapon) or 10
            raw_dmg = dice.roll(min_d, max_d) + hero.level_damage_bonus
            crit_chance = item_critical_chance(hero.weapon)
            is_crit = bool(crit_chance and dice.chance(crit_chance))
            if is_crit:
                raw_dmg *= 2

            dealt = max(1, round(raw_dmg * action.attack_multiplier))
            enemy.receive_hit(dealt)
            events.append(
                BattleEventData(
                    round=round_no,
                    type="critical_hit" if is_crit else "hit",
                    source="hero",
                    target="enemy",
                    amount=dealt,
                    target_health_after=enemy.health,
                )
            )

            if not enemy.alive:
                events.append(BattleEventData(round_no, "death", "hero", "enemy", 0, 0))
                break

            incoming = max(1, round(enemy.roll_damage().damage * action.incoming_multiplier))
            damage_obj = Damage(incoming)
            defense_chain.handle(damage_obj)

            if damage_obj.evaded:
                events.append(BattleEventData(round_no, "evade", "enemy", "hero", 0, hero.health))
            else:
                if damage_obj.absorbed > 0:
                    events.append(
                        BattleEventData(round_no, "absorb", "hero", "hero", damage_obj.absorbed, hero.health)
                    )
                hero.health = max(0, hero.health - damage_obj.amount)
                events.append(
                    BattleEventData(round_no, "hit", "enemy", "hero", damage_obj.amount, hero.health)
                )
                if hero.health == 0:
                    events.append(BattleEventData(round_no, "death", "enemy", "hero", 0, 0))
                    break

        victory = hero.health > 0
        levels_gained = 0
        loot: Item | None = None

        if victory:
            exp_gain = enemy.experience_reward
            gold_change = dice.roll(max_gold_reward // 2, max_gold_reward)
            hero.experience += exp_gain
            hero.gold += gold_change
            while hero.experience >= hero.experience_to_next_level:
                hero.experience -= hero.experience_to_next_level
                hero.level += 1
                levels_gained += 1
                hero.health = hero.max_health

            if dice.chance(0.50):
                loot = self._catalog.create(dice.pick(["iron_sword", "bow", "staff", "chainmail"]))
                if dice.chance(0.30):
                    loot.enchant(dice.pick([SHARP, FIERY, STURDY, WARDING]))
                hero.inventory.append(loot)

            hero.unlock("first-blood")
            if hero.level >= 3:
                hero.unlock("veteran")
            if location_code == "dragon-lair":
                hero.unlock("dragon-slayer")
        else:
            exp_gain = 0
            gold_change = -(hero.gold // 2)
            hero.gold += gold_change

        report = ExpeditionReportData(
            seed=seed,
            location_code=location_code,
            tactic_code=tactic_code,
            battle=BattleData(
                hero=ParticipantData(hero.hero_class.code, hero.name, hero.max_health),
                enemy=ParticipantData(enemy_code, enemy.name, enemy.max_health),
                outcome="victory" if victory else "defeat",
                events=events,
            ),
            rewards=RewardsData(
                experience=exp_gain,
                gold=gold_change,
                loot=loot,
                levels_gained=levels_gained,
            ),
        )

        self.journal.entries.setdefault(hero.name, list()).append(report)
        self.repository.save(self._serialize_hero(hero))
        return report

    def get_journal(self, name: str) -> list[ExpeditionReportData]:
        return self.journal.get_entries(name)

    def save(self, hero: dict) -> None:
        data = dict(hero)
        data["achievements"] = sorted(hero.get("achievements", list()))
        self.repository.save(data)

    def load(self, name: str) -> dict | None:
        return self.repository.find_by_name(name)
