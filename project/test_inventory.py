# тесты 
import sqlite3 # подключ библиотеку для работы с SQLite.напрямую проверить содержимое базы и создать искусственную ошибку базы данных.
import pytest
from fastapi.testclient import TestClient
from main import create_app


@pytest.fixture
def client(tmp_path):
    with TestClient(create_app(tmp_path / 'test.sqlite3')) as client:
        yield client


def test_full_crud_and_sql_persistence(tmp_path):
    file = tmp_path / 'products.sqlite3'
    with TestClient(create_app(file)) as client:
        assert client.get('/api/products').json() == []
        created = client.post('/api/products', json={'name':'Тетрадь','quantity':3,'price':'19.90'})
        assert created.status_code == 201
        address = created.headers['Location']
        assert client.get(address).json() == created.json()
        updated = client.put(address, json={'name':'Блокнот','quantity':0,'price':'0.01'})
        assert updated.status_code == 200 and updated.json()['price'] == '0.01'
    with sqlite3.connect(file) as db:
        assert db.execute('SELECT name,quantity,price_kopecks FROM products').fetchone() == ('Блокнот',0,1)
    with TestClient(create_app(file)) as restarted:
        assert restarted.get(address).json()['name'] == 'Блокнот'
        assert restarted.delete(address).status_code == 204
        assert restarted.get(address).status_code == 404
        assert restarted.get('/api/products').json() == []


@pytest.mark.parametrize('field,value',[('name','  '),('name','x'*121),('quantity',-1),('quantity',True),('quantity',1.5),('price','-1'),('price','1.001'),('price','NaN')])
def test_validation_does_not_change_data(client,field,value):
    body = {'name':'Товар','quantity':2,'price':'10.00'}
    created = client.post('/api/products',json=body)
    address = created.headers['Location']
    body[field]=value
    assert client.put(address,json=body).status_code == 400
    assert client.get(address).json() == created.json()


def test_not_found_and_required_fields(client):
    assert client.get('/api/products/999').status_code == 404
    assert client.delete('/api/products/999').status_code == 404
    assert client.post('/api/products',json={}).status_code == 400


def test_sql_injection_is_stored_as_plain_text(client):
    name = "Товар'); DROP TABLE products; --"
    assert client.post('/api/products',json={'name':name,'quantity':1,'price':'1.00'}).status_code == 201
    assert client.get('/api/products').json()[0]['name']==name


def test_frontend_and_direct_edit_route(client):
    assert client.get('/').status_code == 200
    assert client.get('/products/new').status_code == 200
    assert client.get('/products/1/edit').status_code == 200
    assert client.get('/docs').status_code == 200
    assert client.get('/api/unknown').status_code == 404


def test_http_errors_are_json_and_keep_allow_header(client):
    response = client.patch('/api/products')
    assert response.status_code == 405
    assert response.json()['message']
    assert response.headers['Allow']
    assert client.get('/api').status_code == 404
    assert client.get('/api').json()['message']


def test_update_missing_product_does_not_insert(client):
    response = client.put('/api/products/999', json={'name':'Товар','quantity':1,'price':'2.00'})
    assert response.status_code == 404
    assert client.get('/api/products').json() == []


def test_malformed_json_does_not_write(client):
    response = client.post('/api/products', content='{', headers={'Content-Type':'application/json'})
    assert response.status_code == 400
    assert response.json()['fields']
    assert client.get('/api/products').json() == []


def test_demo_is_repeatable_and_keeps_existing_products(tmp_path):
    from demo import DEMO_PRODUCTS, load_demo
    from storage import ProductRepository
    repository = ProductRepository(tmp_path / 'demo.sqlite3')
    own_product = repository.create('My existing product', 99, 123)
    assert load_demo(repository) == len(DEMO_PRODUCTS)
    assert load_demo(repository) == 0
    assert repository.get(own_product['id']) == own_product
    assert len(repository.list()) == len(DEMO_PRODUCTS) + 1


def test_unexpected_error_does_not_expose_database_details(tmp_path, monkeypatch):
    from storage import ProductRepository
    def broken_list(_self):
        raise sqlite3.OperationalError('private-database-path')
    monkeypatch.setattr(ProductRepository, 'list', broken_list)
    with TestClient(create_app(tmp_path / 'test.sqlite3'), raise_server_exceptions=False) as client:
        response = client.get('/api/products')
        assert response.status_code == 500
        assert 'private-database-path' not in response.text
        assert response.json()['message']


def test_real_http_server_persists_after_process_restart(tmp_path):
    import os
    from pathlib import Path
    import socket
    import subprocess
    import sys
    import time
    import httpx

    with socket.socket() as listener:
        listener.bind(('127.0.0.1', 0))
        port = listener.getsockname()[1]
    environment = {**os.environ, 'INVENTORY_DB': str(tmp_path / 'network.sqlite3')}
    command = [sys.executable, '-m', 'uvicorn', 'main:create_app', '--factory',
               '--host', '127.0.0.1', '--port', str(port)]

    def start():
        process = subprocess.Popen(command, cwd=Path(__file__).parent, env=environment,
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                   creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline:
            if process.poll() is not None:
                raise AssertionError('Тестовый HTTP-сервер остановился при запуске')
            try:
                if network.get('/api/products').status_code == 200:
                    return process
            except httpx.TransportError:
                pass
            time.sleep(0.1)
        process.terminate()
        process.wait(timeout=10)
        raise AssertionError('Тестовый HTTP-сервер не запустился')

    def stop(process):
        process.terminate()
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=5)

    with httpx.Client(base_url=f'http://127.0.0.1:{port}', timeout=1, trust_env=False) as network:
        process = start()
        try:
            created = network.post('/api/products', json={'name':'HTTP test','quantity':3,'price':'19.90'})
            assert created.status_code == 201
            address = created.headers['Location']
            assert network.get('/').status_code == 200
        finally:
            stop(process)
        process = start()
        try:
            assert network.get(address).json()['quantity'] == 3
            assert network.put(address, json={'name':'Updated','quantity':0,'price':'0.01'}).status_code == 200
            assert network.delete(address).status_code == 204
            assert network.get(address).status_code == 404
            assert network.get('/api/products').json() == []
        finally:
            stop(process)
