"""Run в PyCharm: FastAPI отдаёт React-интерфейс и API товаров."""
from pathlib import Path
from decimal import Decimal
import logging
import os

from fastapi import FastAPI, HTTPException, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator
from starlette.exceptions import HTTPException as StarletteHTTPException
import uvicorn

from storage import ProductNotFound, ProductRepository

ROOT = Path(__file__).resolve().parent


class ProductInput(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    quantity: int = Field(ge=0, le=1_000_000_000, strict=True)
    price: Decimal = Field(ge=0, le=Decimal("999999999.99"), decimal_places=2)

    @field_validator("name")
    @classmethod
    def clean_name(cls, value):
        value = value.strip()
        if not value:
            raise ValueError("Укажите название товара")
        return value


class ProductOutput(ProductInput):
    id: int
    updatedAt: str


def create_app(database=None):
    repository = ProductRepository(
        database or os.getenv("INVENTORY_DB", str(ROOT / "data" / "inventory.sqlite3"))
    )
    app = FastAPI(title="BLONDE CLUB — управление товарами", version="1.0.0")

    @app.exception_handler(StarletteHTTPException)
    async def http_error(_request, error):
        return JSONResponse(
            status_code=error.status_code,
            content={"message": error.detail},
            headers=error.headers,
        )

    @app.exception_handler(ProductNotFound)
    async def missing_product(_request, _error):
        return JSONResponse(status_code=404, content={"message": "Товар не найден"})

    @app.exception_handler(RequestValidationError)
    async def validation(_request, error):
        return JSONResponse(status_code=400, content={
            "message": "Проверьте поля товара",
            "fields": [{"field": str(p["loc"][-1]), "message": p["msg"]} for p in error.errors()],
        })

    @app.exception_handler(Exception)
    async def unexpected(_request, _error):
        logging.getLogger(__name__).exception("Ошибка запроса")
        return JSONResponse(status_code=500, content={"message": "Ошибка сервера. Повторите попытку."})

    @app.get("/api/products", response_model=list[ProductOutput])
    def products():
        return repository.list()

    @app.get("/api/products/{product_id}", response_model=ProductOutput)
    def product(product_id: int):
        return repository.get(product_id)

    @app.post("/api/products", status_code=201, response_model=ProductOutput)
    def create(body: ProductInput, response: Response):
        result = repository.create(body.name, body.quantity, int(body.price * 100))
        response.headers["Location"] = f"/api/products/{result['id']}"
        return result

    @app.put("/api/products/{product_id}", response_model=ProductOutput)
    def update(product_id: int, body: ProductInput):
        return repository.update(product_id, body.name, body.quantity, int(body.price * 100))

    @app.delete("/api/products/{product_id}", status_code=204)
    def delete(product_id: int):
        repository.delete(product_id)
        return Response(status_code=204)

    build = ROOT / "frontend" / "dist"
    if build.exists():
        app.mount("/assets", StaticFiles(directory=build / "assets"), name="assets")

        @app.get("/{path:path}", include_in_schema=False)
        def page(path: str):
            if path == "api" or path.startswith("api/"):
                raise HTTPException(404, "Адрес API не найден")
            return FileResponse(build / "index.html")

    return app


if __name__ == "__main__":
    print("Откройте http://127.0.0.1:8090 — BLONDE CLUB", flush=True)
    uvicorn.run(create_app(), host="127.0.0.1", port=8090)
