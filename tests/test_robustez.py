from sqlalchemy.exc import OperationalError

import database
from database import get_db
from main import app
from tests.test_api import client  # noqa: F401 (client é fixture)


def test_site_sobe_com_o_banco_fora_do_ar(monkeypatch, caplog):
    def banco_fora(*args, **kwargs):
        raise OperationalError("SELECT 1", {}, Exception("conexão recusada"))

    monkeypatch.setattr(database, "_criar_tabelas", banco_fora)
    database.criar_tabelas()  # não pode derrubar o app na largada
    assert "Banco indisponível" in caplog.text


def test_saude_confere_o_banco(client):
    # O despertador visita /saude: precisa tocar no banco para o Supabase não pausar
    assert client.get("/saude").json() == {"status": "ok", "banco": "ok"}
    assert client.head("/saude").status_code == 200


def test_banco_fora_do_ar_responde_503_com_mensagem_clara(client):
    # Ex.: Supabase pausado. Antes virava um 500 em texto e a tela mostrava "Algo deu errado"
    def banco_fora():
        raise OperationalError("SELECT 1", {}, Exception("conexão recusada"))
        yield  # pragma: no cover

    app.dependency_overrides[get_db] = banco_fora
    for resposta in (
        client.get("/saude"),
        client.post("/usuarios/login", json={"email": "ana@email.com", "senha": "segredo123"}),
    ):
        assert resposta.status_code == 503
        assert "fora do ar" in resposta.json()["detail"]
    assert client.get("/").status_code == 200  # as páginas continuam abrindo
