from laba_06.app import create_app

app = create_app(database_url="sqlite:///heroes.sqlite")
