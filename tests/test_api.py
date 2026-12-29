"""Rotas da API com o modo local de autenticação (cabeçalhos X-Usuario / X-Grupos)."""

import json

from tests.conftest import mensagens, pedido, quem

ANA = quem("ana", "cliente")
BETO = quem("beto", "cliente")
COZINHA = quem("chef", "cozinha")
GERENTE = quem("gerente", "gerente")
PEDIDO = pedido(("casquinha-siri", 2))


def novo_pedido(cliente, chave="chave-0001", usuario=ANA, corpo=PEDIDO):
    return cliente.post("/pedidos", json=corpo, headers={**usuario, "Idempotency-Key": chave})


def test_cardapio_e_publico_e_vem_na_ordem_do_arquivo(cliente):
    resposta = cliente.get("/cardapio")
    assert resposta.status_code == 200
    itens = resposta.json()
    assert itens[0]["id"] == "casquinha-siri"
    assert {
        "id": "suco-caju",
        "categoria": "bebidas",
        "nome": "Suco de caju",
        "descricao": "Da fruta, 500 ml.",
        "preco_centavos": 990,
        "tags": ["sem_gluten"],
        "restante": None,
    } in itens


def test_loja_informa_horario_minimo_e_taxa(cliente):
    loja = cliente.get("/loja").json()
    assert loja == {
        "aberto": True,
        "horario": "das 11:00 às 23:00, exceto segunda",
        "pedido_minimo_centavos": 2000,
        "taxa_entrega_centavos": 800,
        "previsao_minutos": {"retirada": [20, 30], "entrega": [40, 55]},
    }


def test_cria_pedido_responde_202_e_publica_na_fila(cliente, aws):
    resposta = novo_pedido(cliente)
    assert resposta.status_code == 202
    criado = resposta.json()
    assert criado["status"] == "RECEBIDO"
    assert criado["total_centavos"] == 2 * 2490
    assert [json.loads(m["Body"]) for m in mensagens(aws)] == [{"pedido_id": criado["id"]}]


def test_pedido_exige_login(cliente):
    resposta = cliente.post("/pedidos", json=PEDIDO, headers={"Idempotency-Key": "chave-0001"})
    assert resposta.status_code == 401


def test_pedido_exige_idempotency_key(cliente):
    assert cliente.post("/pedidos", json=PEDIDO, headers=ANA).status_code == 422


def test_mesma_chave_devolve_o_mesmo_pedido_e_nao_cobra_duas_vezes(cliente):
    primeiro = novo_pedido(cliente).json()
    segundo = novo_pedido(cliente).json()
    assert primeiro["id"] == segundo["id"]
    relatorio = cliente.get("/gerente/relatorio", headers=GERENTE).json()
    assert relatorio["pedidos"] == 1


def test_mesma_chave_de_clientes_diferentes_sao_pedidos_diferentes(cliente):
    assert novo_pedido(cliente).json()["id"] != novo_pedido(cliente, usuario=BETO).json()["id"]


def test_mesma_chave_com_outro_corpo_e_recusada(cliente):
    novo_pedido(cliente)
    outro = pedido(("moqueca-peixe", 1))
    assert novo_pedido(cliente, corpo=outro).status_code == 422


def test_item_fora_do_cardapio(cliente):
    resposta = novo_pedido(cliente, corpo=pedido(("lagosta-de-ouro", 1)))
    assert resposta.status_code == 422
    assert "lagosta-de-ouro" in resposta.json()["detail"]


def test_quantidade_invalida(cliente):
    assert novo_pedido(cliente, corpo=pedido(("suco-caju", 0))).status_code == 422


def test_dono_e_cozinha_veem_o_pedido_outros_nao(cliente):
    pedido_id = novo_pedido(cliente).json()["id"]
    assert cliente.get(f"/pedidos/{pedido_id}", headers=ANA).status_code == 200
    assert cliente.get(f"/pedidos/{pedido_id}", headers=COZINHA).status_code == 200
    assert cliente.get(f"/pedidos/{pedido_id}", headers=GERENTE).status_code == 200
    assert cliente.get(f"/pedidos/{pedido_id}", headers=BETO).status_code == 404


def test_pedido_inexistente(cliente):
    assert cliente.get("/pedidos/nao-existe", headers=ANA).status_code == 404


def test_so_a_cozinha_e_o_gerente_mudam_status(cliente):
    pedido_id = novo_pedido(cliente).json()["id"]
    url = f"/pedidos/{pedido_id}/status"
    assert cliente.patch(url, json={"status": "EM_PREPARO"}, headers=ANA).status_code == 403
    resposta = cliente.patch(url, json={"status": "EM_PREPARO"}, headers=COZINHA)
    assert resposta.status_code == 200
    assert resposta.json()["status"] == "EM_PREPARO"
    assert cliente.patch(url, json={"status": "PRONTO"}, headers=GERENTE).status_code == 200


def test_status_desconhecido_e_pedido_inexistente(cliente):
    pedido_id = novo_pedido(cliente).json()["id"]
    url = f"/pedidos/{pedido_id}/status"
    assert cliente.patch(url, json={"status": "VOANDO"}, headers=COZINHA).status_code == 422
    resposta = cliente.patch("/pedidos/x/status", json={"status": "PRONTO"}, headers=COZINHA)
    assert resposta.status_code == 404


def test_fila_da_cozinha_so_para_a_cozinha(cliente):
    novo_pedido(cliente)
    assert cliente.get("/cozinha/pedidos", headers=ANA).status_code == 403
    fila = cliente.get("/cozinha/pedidos", headers=COZINHA).json()
    assert [p["status"] for p in fila] == ["RECEBIDO"]


def test_comprovante_antes_de_gerado(cliente):
    pedido_id = novo_pedido(cliente).json()["id"]
    assert cliente.get(f"/pedidos/{pedido_id}/comprovante", headers=ANA).status_code == 409


def test_docs_openapi(cliente):
    assert cliente.get("/docs").status_code == 200
    assert "/pedidos" in cliente.get("/openapi.json").json()["paths"]


def test_relatorio_de_periodo_soma_os_dias_e_recusa_periodo_invalido(cliente):
    from app import dados, demo
    from tests.conftest import quem

    gerente = quem("g1", "gerente")
    cardapio = {i["id"]: i for i in dados.listar_cardapio()}
    import random

    sorteio = random.Random(3)
    for n in range(3):
        dados.criar_pedido("c", demo.novo_pedido(sorteio, cardapio), f"p{n}")
    dia = cliente.get("/gerente/relatorio", headers=gerente).json()
    semana = cliente.get("/gerente/relatorio?dia=2026-12-28&ate=2027-01-03", headers=gerente).json()
    assert semana["pedidos"] == dia["pedidos"] == 3
    assert semana["faturamento_centavos"] == dia["faturamento_centavos"]
    assert semana["por_dia"] == [
        {"dia": "2026-12-30", "pedidos": 3, "faturamento_centavos": dia["faturamento_centavos"]}
    ]
    ruim = cliente.get("/gerente/relatorio?dia=2026-12-30&ate=2026-12-01", headers=gerente)
    assert ruim.status_code == 422
