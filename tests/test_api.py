"""Rotas da API com o modo local de autenticação (cabeçalhos X-Usuario / X-Grupos)."""

import json

from tests.conftest import mensagens, quem

ANA = quem("ana", "cliente")
BETO = quem("beto", "cliente")
COZINHA = quem("chef", "cozinha")
PEDIDO = {"itens": [{"item_id": "casquinha-siri", "quantidade": 2}]}


def novo_pedido(cliente, chave="chave-0001", usuario=ANA, corpo=PEDIDO):
    return cliente.post("/pedidos", json=corpo, headers={**usuario, "Idempotency-Key": chave})


def test_cardapio_e_publico(cliente):
    resposta = cliente.get("/cardapio")
    assert resposta.status_code == 200
    assert {
        "id": "suco-caju",
        "nome": "Suco de caju",
        "descricao": "500 ml",
        "preco_centavos": 990,
    } in resposta.json()


def test_cria_pedido_responde_202_e_publica_na_fila(cliente, aws):
    resposta = novo_pedido(cliente)
    assert resposta.status_code == 202
    pedido = resposta.json()
    assert pedido["status"] == "RECEBIDO"
    assert pedido["total_centavos"] == 2 * 2490  # preço vem do cardápio, não do cliente
    assert [json.loads(m["Body"]) for m in mensagens(aws)] == [{"pedido_id": pedido["id"]}]


def test_pedido_exige_login(cliente):
    resposta = cliente.post("/pedidos", json=PEDIDO, headers={"Idempotency-Key": "chave-0001"})
    assert resposta.status_code == 401


def test_pedido_exige_idempotency_key(cliente):
    assert cliente.post("/pedidos", json=PEDIDO, headers=ANA).status_code == 422


def test_mesma_chave_devolve_o_mesmo_pedido(cliente):
    primeiro = novo_pedido(cliente).json()
    segundo = novo_pedido(cliente).json()
    assert primeiro["id"] == segundo["id"]


def test_mesma_chave_de_clientes_diferentes_sao_pedidos_diferentes(cliente):
    assert novo_pedido(cliente).json()["id"] != novo_pedido(cliente, usuario=BETO).json()["id"]


def test_mesma_chave_com_outro_corpo_e_recusada(cliente):
    novo_pedido(cliente)
    outro = {"itens": [{"item_id": "suco-caju", "quantidade": 1}]}
    assert novo_pedido(cliente, corpo=outro).status_code == 422


def test_item_fora_do_cardapio(cliente):
    corpo = {"itens": [{"item_id": "lagosta-de-ouro", "quantidade": 1}]}
    resposta = novo_pedido(cliente, corpo=corpo)
    assert resposta.status_code == 422
    assert "lagosta-de-ouro" in resposta.json()["detail"]


def test_quantidade_invalida(cliente):
    corpo = {"itens": [{"item_id": "suco-caju", "quantidade": 0}]}
    assert novo_pedido(cliente, corpo=corpo).status_code == 422


def test_dono_e_cozinha_veem_o_pedido_outros_nao(cliente):
    pedido_id = novo_pedido(cliente).json()["id"]
    assert cliente.get(f"/pedidos/{pedido_id}", headers=ANA).status_code == 200
    assert cliente.get(f"/pedidos/{pedido_id}", headers=COZINHA).status_code == 200
    assert cliente.get(f"/pedidos/{pedido_id}", headers=BETO).status_code == 404


def test_pedido_inexistente(cliente):
    assert cliente.get("/pedidos/nao-existe", headers=ANA).status_code == 404


def test_so_a_cozinha_muda_status(cliente):
    pedido_id = novo_pedido(cliente).json()["id"]
    url = f"/pedidos/{pedido_id}/status"
    assert cliente.patch(url, json={"status": "PRONTO"}, headers=ANA).status_code == 403
    resposta = cliente.patch(url, json={"status": "EM_PREPARO"}, headers=COZINHA)
    assert resposta.status_code == 200
    assert resposta.json()["status"] == "EM_PREPARO"


def test_status_invalido_e_pedido_encerrado(cliente):
    pedido_id = novo_pedido(cliente).json()["id"]
    url = f"/pedidos/{pedido_id}/status"
    assert cliente.patch(url, json={"status": "VOANDO"}, headers=COZINHA).status_code == 422
    assert cliente.patch(url, json={"status": "CANCELADO"}, headers=COZINHA).status_code == 200
    assert cliente.patch(url, json={"status": "PRONTO"}, headers=COZINHA).status_code == 409
    assert (
        cliente.patch("/pedidos/x/status", json={"status": "PRONTO"}, headers=COZINHA).status_code
        == 404
    )


def test_comprovante_so_depois_de_pronto(cliente):
    pedido_id = novo_pedido(cliente).json()["id"]
    assert cliente.get(f"/pedidos/{pedido_id}/comprovante", headers=ANA).status_code == 409


def test_docs_openapi(cliente):
    assert cliente.get("/docs").status_code == 200
    assert "/pedidos" in cliente.get("/openapi.json").json()["paths"]
