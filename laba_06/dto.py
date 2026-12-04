from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator
from pydantic.alias_generators import to_camel


class RequestDto(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel)


class ResponseDto(BaseModel):
    model_config = ConfigDict(
        alias_generator=to_camel,
        populate_by_name=True,
        from_attributes=True,
    )


Code = Annotated[str, Field(pattern=r"\S")]

# --- Запросы ---


class CreateHeroRequest(RequestDto):
    name: str = Field(
        min_length=1,
        max_length=20,
        pattern=r"^[\p{L}\p{N} _-]+$",
        examples=["Артур"],
    )
    hero_class_code: Code = Field(description="Код класса", examples=["warrior"])

    @field_validator("name")
    @classmethod
    def name_has_content(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Имя не может состоять из пробелов")
        return value


class PurchaseRequest(RequestDto):
    item_code: Code = Field(description="Код предмета", examples=["chainmail"])


class InventoryRequest(RequestDto):
    inventory_index: int = Field(
        ge=0,
        description="Позиция предмета в инвентаре, начиная с нуля",
    )


class ExpeditionRequest(RequestDto):
    location_code: Code = Field(description="Код локации", examples=["forest"])
    tactic_code: Code = Field(description="Код тактики", examples=["cautious"])


# --- Ответы ---


class EnchantmentResponse(ResponseDto):
    code: str
    name: str
    bonus_damage: int
    bonus_defense: float
    bonus_price: int


class ItemResponse(ResponseDto):
    code: str
    name: str
    type: Literal["weapon", "armor"]
    description: str
    price: int
    sell_price: int
    damage: int | None
    min_damage: int | None
    max_damage: int | None
    critical_chance: float | None
    defense: float | None
    enchantments: list[EnchantmentResponse]


class InventoryEntryResponse(ResponseDto):
    inventory_index: int
    item: ItemResponse


class AchievementResponse(ResponseDto):
    code: str
    name: str
    description: str


class HeroResponse(ResponseDto):
    name: str
    hero_class_code: str
    hero_class_name: str
    level: int
    level_damage_bonus: int
    evasion: float
    barrier: int
    health: int
    max_health: int
    experience: int
    experience_to_next_level: int
    gold: int
    weapon: ItemResponse
    armor: ItemResponse
    inventory: list[InventoryEntryResponse]
    achievements: list[AchievementResponse]


class HeroClassResponse(ResponseDto):
    code: str
    name: str
    base_health: int
    evasion: float
    barrier: int
    starter_kit: list[ItemResponse]


class LocationResponse(ResponseDto):
    code: str
    name: str
    recommended_level: int


class TacticResponse(ResponseDto):
    code: str
    name: str
    description: str


class TradeResponse(ResponseDto):
    item: ItemResponse
    gold_change: int
    hero: HeroResponse


class EquipmentChangeResponse(ResponseDto):
    item: ItemResponse
    hero: HeroResponse


class ParticipantResponse(ResponseDto):
    code: str
    name: str
    max_health: int


class BattleEventResponse(ResponseDto):
    round: int
    type: Literal[
        "hit",
        "critical_hit",
        "evade",
        "absorb",
        "power_strike",
        "defend",
        "death",
    ]
    source: Literal["hero", "enemy"]
    target: Literal["hero", "enemy"]
    amount: int
    target_health_after: int


class BattleResponse(ResponseDto):
    hero: ParticipantResponse
    enemy: ParticipantResponse
    outcome: Literal["victory", "defeat"]
    events: list[BattleEventResponse]


class RewardsResponse(ResponseDto):
    experience: int
    gold: int
    loot: list[ItemResponse]
    levels_gained: int


class ExpeditionResponse(ResponseDto):
    seed: str
    location_code: str
    tactic_code: str
    battle: BattleResponse
    rewards: RewardsResponse


class ExpeditionResultResponse(ResponseDto):
    expedition: ExpeditionResponse
    hero: HeroResponse


# --- Ошибки ---

ErrorCode = Literal[
    "VALIDATION_ERROR",
    "UNKNOWN_CODE",
    "INVALID_INVENTORY_INDEX",
    "HERO_NOT_FOUND",
    "HERO_NAME_TAKEN",
    "INSUFFICIENT_GOLD",
    "INTERNAL_ERROR",
]


class FieldError(BaseModel):
    field: str
    message: str


class ApiErrorResponse(BaseModel):
    code: ErrorCode
    message: str
    fields: list[FieldError]
