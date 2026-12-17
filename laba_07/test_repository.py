from laba_07.database import open_database
from laba_07.repository import SqlAlchemyHeroRepository


def test_saves_and_reloads_hero_with_equipment_and_inventory():
    engine = open_database("sqlite://")
    try:
        repository = SqlAlchemyHeroRepository(engine)
        hero = {
            "name": "Лина",
            "heroClass": "mage",
            "level": 3,
            "experience": 12,
            "gold": 17,
            "health": 99,
            "weapon": {"code": "staff", "enchantments": ["Огненное"]},
            "armor": {"code": "robe", "enchantments": []},
            "inventory": [{"code": "chainmail", "enchantments": ["Охранное"]}],
            "achievements": ["first-blood", "veteran"],
        }

        repository.save(hero)
        loaded = repository.find_by_name("Лина")

        assert loaded == hero
        assert repository.find_all() == [hero]
    finally:
        engine.dispose()
