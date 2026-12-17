from sqlalchemy import ForeignKey, String, select, delete
from sqlalchemy.orm import Mapped, mapped_column, relationship, sessionmaker

from .database import Base


class HeroEntity(Base):
    __tablename__ = "heroes"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)
    hero_class: Mapped[str] = mapped_column(String(30), nullable=False)
    level: Mapped[int] = mapped_column(nullable=False)
    experience: Mapped[int] = mapped_column(nullable=False)
    gold: Mapped[int] = mapped_column(nullable=False)
    health: Mapped[int] = mapped_column(nullable=False)
    items: Mapped[list["HeroItemEntity"]] = relationship(
        back_populates="hero", cascade="all, delete-orphan", order_by="HeroItemEntity.position"
    )
    achievements: Mapped[list["HeroAchievementEntity"]] = relationship(
        back_populates="hero", cascade="all, delete-orphan", order_by="HeroAchievementEntity.position"
    )


class HeroItemEntity(Base):
    __tablename__ = "hero_items"

    id: Mapped[int] = mapped_column(primary_key=True)
    hero_id: Mapped[int] = mapped_column(ForeignKey("heroes.id", ondelete="CASCADE"), nullable=False)
    item_code: Mapped[str] = mapped_column(String(60), nullable=False)
    slot: Mapped[str] = mapped_column(String(12), nullable=False)
    position: Mapped[int] = mapped_column(nullable=False, default=0)
    hero: Mapped[HeroEntity] = relationship(back_populates="items")
    enchantments: Mapped[list["ItemEnchantmentEntity"]] = relationship(
        back_populates="item", cascade="all, delete-orphan", order_by="ItemEnchantmentEntity.position"
    )


class ItemEnchantmentEntity(Base):
    __tablename__ = "item_enchantments"

    id: Mapped[int] = mapped_column(primary_key=True)
    item_id: Mapped[int] = mapped_column(ForeignKey("hero_items.id", ondelete="CASCADE"), nullable=False)
    code: Mapped[str] = mapped_column(String(40), nullable=False)
    position: Mapped[int] = mapped_column(nullable=False, default=0)
    item: Mapped[HeroItemEntity] = relationship(back_populates="enchantments")


class HeroAchievementEntity(Base):
    __tablename__ = "hero_achievements"

    id: Mapped[int] = mapped_column(primary_key=True)
    hero_id: Mapped[int] = mapped_column(ForeignKey("heroes.id", ondelete="CASCADE"), nullable=False)
    code: Mapped[str] = mapped_column(String(60), nullable=False)
    position: Mapped[int] = mapped_column(nullable=False, default=0)
    hero: Mapped[HeroEntity] = relationship(back_populates="achievements")


class SqlAlchemyHeroRepository:
    """Stores the same plain dictionaries as FileHeroRepository."""

    def __init__(self, engine):
        self._sessions = sessionmaker(engine, expire_on_commit=False)

    @staticmethod
    def _item(row: HeroItemEntity) -> dict:
        return {
            "code": row.item_code,
            "enchantments": [e.code for e in row.enchantments],
        }

    @classmethod
    def _hero(cls, row: HeroEntity) -> dict:
        raw = {
            "name": row.name,
            "heroClass": row.hero_class,
            "level": row.level,
            "experience": row.experience,
            "gold": row.gold,
            "health": row.health,
            "weapon": None,
            "armor": None,
            "inventory": [],
            "achievements": [a.code for a in row.achievements],
        }
        for item in row.items:
            value = cls._item(item)
            if item.slot == "WEAPON":
                raw["weapon"] = value
            elif item.slot == "ARMOR":
                raw["armor"] = value
            else:
                raw["inventory"].append(value)
        return raw

    def find_all(self) -> list[dict]:
        with self._sessions() as session:
            rows = session.scalars(select(HeroEntity).order_by(HeroEntity.id)).all()
            return [self._hero(row) for row in rows]

    def find_by_name(self, name: str) -> dict | None:
        with self._sessions() as session:
            row = session.scalar(select(HeroEntity).where(HeroEntity.name == name))
            return self._hero(row) if row is not None else None

    def save(self, data: dict) -> None:
        with self._sessions.begin() as session:
            row = session.scalar(select(HeroEntity).where(HeroEntity.name == data["name"]))
            if row is None:
                row = HeroEntity(name=data["name"])
                session.add(row)
            row.hero_class = data["heroClass"]
            row.level = data["level"]
            row.experience = data["experience"]
            row.gold = data["gold"]
            row.health = data["health"]
            row.items.clear()
            for slot, item_data in (("WEAPON", data.get("weapon")), ("ARMOR", data.get("armor"))):
                if item_data:
                    row.items.append(self._new_item(item_data, slot, 0))
            for position, item_data in enumerate(data.get("inventory", [])):
                row.items.append(self._new_item(item_data, "BACKPACK", position))
            row.achievements.clear()
            row.achievements.extend(
                HeroAchievementEntity(code=code, position=position)
                for position, code in enumerate(data.get("achievements", []))
            )

    @staticmethod
    def _new_item(data: dict, slot: str, position: int) -> HeroItemEntity:
        item = HeroItemEntity(item_code=data["code"], slot=slot, position=position)
        item.enchantments.extend(
            ItemEnchantmentEntity(code=code, position=index)
            for index, code in enumerate(data.get("enchantments", []))
        )
        return item
