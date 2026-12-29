"""Regras de negócio passando pela API e pelo DynamoDB simulado."""

from datetime import datetime

import boto3

from app import dados
from tests.conftest import FUSO, pedido, quem

ANA = quem("ana", "cliente")
BETO = quem("beto", "cliente")
COZINHA = quem("chef", "cozinha")
GERENTE = quem("gerente", "gerente")
MOQUECA = pedido(("moqueca-peixe", 1))  # R$ 139,90


def pedir(cliente, corpo=MOQUECA, chave="chave-0001", usuario=ANA):
    return cliente.post("/pedidos", json=corpo, headers={**usuario, "Idempotency-Key": chave})


def estoque(cliente, item_id, quantidade):
    url = f"/gerente/estoque/{item_id}"
    if quantidade is None:
        return cliente.delete(url, headers=GERENTE)
    return cliente.put(url, json={"quantidade": quantidade}, headers=GERENTE)


def restante(cliente, item_id):
    return next(i["restante"] for i in cliente.get("/cardapio").json() if i["id"] == item_id)


def status(cliente, pedido_id, novo, usuario=COZINHA):
    return cliente.patch(f"/pedidos/{pedido_id}/status", json={"status": novo}, headers=usuario)


# ---------- preço no servidor ----------


def test_preco_mandado_pelo_cliente_e_ignorado(cliente):
    corpo = pedido(("moqueca-peixe", 1))
    corpo["itens"][0]["preco_centavos"] = 1
    corpo["total_centavos"] = 1
    criado = pedir(cliente, corpo).json()
    assert criado["itens"][0]["preco_centavos"] == 13990
    assert criado["total_centavos"] == 13990


def test_itens_repetidos_sao_somados(cliente):
    corpo = pedido(("suco-caju", 2), ("moqueca-peixe", 1), ("suco-caju", 1))
    criado = pedir(cliente, corpo).json()
    assert {i["id"]: i["quantidade"] for i in criado["itens"]} == {
        "moqueca-peixe": 1,
        "suco-caju": 3,
    }
    assert criado["subtotal_centavos"] == 13990 + 3 * 990


# ---------- horário ----------


def test_fora_do_horario_o_pedido_e_recusado_com_mensagem(cliente, relogio):
    relogio.ajustar(datetime(2026, 12, 30, 23, 30, tzinfo=FUSO))
    resposta = pedir(cliente)
    assert resposta.status_code == 409
    assert resposta.json()["detail"] == (
        "Estamos fechados agora. Funcionamos das 11:00 às 23:00, exceto segunda."
    )
    assert cliente.get("/loja").json()["aberto"] is False


def test_na_segunda_nao_abre(cliente, relogio):
    relogio.ajustar(datetime(2026, 12, 28, 13, 0, tzinfo=FUSO))
    assert pedir(cliente).status_code == 409


def test_repetir_pedido_feito_antes_de_fechar_ainda_devolve_o_pedido(cliente, relogio):
    criado = pedir(cliente).json()
    relogio.ajustar(datetime(2026, 12, 30, 23, 30, tzinfo=FUSO))
    repetido = pedir(cliente)
    assert repetido.status_code == 202 and repetido.json()["id"] == criado["id"]


# ---------- pedido mínimo e entrega ----------


def test_pedido_minimo_so_na_entrega(cliente):
    endereco = "Rua da Lama, 100, Jardim da Penha"
    resposta = pedir(
        cliente, pedido(("suco-caju", 2), tipo="entrega", endereco=endereco)
    )  # R$ 19,80
    assert resposta.status_code == 422
    assert resposta.json()["detail"] == "O pedido mínimo para entrega é de R$ 20,00."
    corpo = pedido(("suco-caju", 3), tipo="entrega", endereco=endereco)  # R$ 29,70
    assert pedir(cliente, corpo, chave="chave-0002").status_code == 202
    # retirada não tem mínimo: um suco só passa
    assert pedir(cliente, pedido(("suco-caju", 1)), chave="chave-0003").status_code == 202


def test_entrega_cobra_taxa_e_retirada_nao(cliente):
    retirada = pedir(cliente).json()
    assert retirada["taxa_entrega_centavos"] == 0 and retirada["endereco"] is None
    corpo = pedido(
        ("moqueca-peixe", 1), tipo="entrega", endereco="Rua da Lama, 100, Jardim da Penha"
    )
    entrega = pedir(cliente, corpo, chave="chave-0002").json()
    assert entrega["taxa_entrega_centavos"] == 800
    assert entrega["total_centavos"] == 13990 + 800


def test_entrega_exige_endereco(cliente):
    assert pedir(cliente, pedido(("moqueca-peixe", 1), tipo="entrega")).status_code == 422


# ---------- estoque do dia ----------


def test_estoque_baixa_e_aparece_no_cardapio(cliente):
    estoque(cliente, "moqueca-peixe", 3)
    pedir(cliente, pedido(("moqueca-peixe", 2)))
    assert restante(cliente, "moqueca-peixe") == 1


def test_item_esgotado_bloqueia_o_pedido(cliente):
    estoque(cliente, "moqueca-peixe", 0)
    resposta = pedir(cliente)
    assert resposta.status_code == 409
    assert resposta.json()["detail"] == "Moqueca capixaba de badejo esgotou."
    assert cliente.get("/gerente/relatorio", headers=GERENTE).json()["pedidos"] == 0


def test_pedir_mais_do_que_resta(cliente):
    estoque(cliente, "moqueca-peixe", 2)
    resposta = pedir(cliente, pedido(("moqueca-peixe", 3)))
    assert resposta.status_code == 409
    assert "Só restam 2" in resposta.json()["detail"]
    assert restante(cliente, "moqueca-peixe") == 2  # nada foi baixado


def test_falha_no_estoque_nao_baixa_os_outros_itens(cliente):
    estoque(cliente, "suco-caju", 10)
    estoque(cliente, "moqueca-peixe", 0)
    assert pedir(cliente, pedido(("suco-caju", 2), ("moqueca-peixe", 1))).status_code == 409
    assert restante(cliente, "suco-caju") == 10  # transação: tudo ou nada


def test_dois_pedidos_pela_ultima_unidade_so_um_leva(cliente, monkeypatch):
    """Corrida real: os dois leem "resta 1" antes de qualquer um gravar.

    O pedido da Ana lê o estoque e, antes da transação dela, o do Beto entra inteiro.
    A condição `restante >= :q` no DynamoDB barra a Ana, mesmo com a leitura velha.
    """
    estoque(cliente, "moqueca-peixe", 1)
    ler_estoque = dados.estoque_do_dia
    respostas = {}

    def leitura_com_corrida(dia):
        lido = ler_estoque(dia)
        if "beto" not in respostas:
            respostas["beto"] = None  # o pedido do Beto também lê o estoque; não repete
            respostas["beto"] = pedir(cliente, chave="chave-beto", usuario=BETO)
        return lido

    monkeypatch.setattr(dados, "estoque_do_dia", leitura_com_corrida)
    respostas["ana"] = pedir(cliente)
    monkeypatch.setattr(dados, "estoque_do_dia", ler_estoque)

    assert respostas["beto"].status_code == 202
    assert respostas["ana"].status_code == 409
    assert restante(cliente, "moqueca-peixe") == 0


def test_gerente_libera_o_item_e_o_limite_vale_so_no_dia(cliente, relogio):
    estoque(cliente, "moqueca-peixe", 0)
    assert estoque(cliente, "moqueca-peixe", None).status_code == 200
    assert restante(cliente, "moqueca-peixe") is None
    estoque(cliente, "moqueca-peixe", 0)
    relogio.ajustar(datetime(2026, 12, 31, 12, 0, tzinfo=FUSO))  # dia seguinte
    assert restante(cliente, "moqueca-peixe") is None
    assert pedir(cliente).status_code == 202


def test_so_o_gerente_mexe_no_estoque(cliente):
    url = "/gerente/estoque/moqueca-peixe"
    assert cliente.put(url, json={"quantidade": 0}, headers=COZINHA).status_code == 403
    assert cliente.put(url, json={"quantidade": -1}, headers=GERENTE).status_code == 422
    resposta = cliente.put("/gerente/estoque/nao-existe", json={"quantidade": 1}, headers=GERENTE)
    assert resposta.status_code == 404


# ---------- máquina de estados e cancelamento ----------


def test_fluxo_completo_de_status(cliente):
    pedido_id = pedir(cliente).json()["id"]
    for novo in ("EM_PREPARO", "PRONTO", "ENTREGUE"):
        assert status(cliente, pedido_id, novo).json()["status"] == novo
    assert cliente.get(f"/pedidos/{pedido_id}", headers=ANA).json()["status"] == "ENTREGUE"


def test_transicoes_invalidas_sao_recusadas(cliente):
    pedido_id = pedir(cliente).json()["id"]
    assert status(cliente, pedido_id, "PRONTO").status_code == 409  # pulou o preparo
    status(cliente, pedido_id, "EM_PREPARO")
    status(cliente, pedido_id, "PRONTO")
    resposta = status(cliente, pedido_id, "CANCELADO")
    assert resposta.status_code == 409
    assert resposta.json()["detail"] == "Não dá para ir de PRONTO para CANCELADO."
    status(cliente, pedido_id, "ENTREGUE")
    assert status(cliente, pedido_id, "EM_PREPARO").status_code == 409


def test_cliente_cancela_antes_do_preparo_e_o_estoque_volta(cliente):
    estoque(cliente, "moqueca-peixe", 1)
    pedido_id = pedir(cliente).json()["id"]
    assert restante(cliente, "moqueca-peixe") == 0
    resposta = cliente.post(f"/pedidos/{pedido_id}/cancelar", headers=ANA)
    assert resposta.status_code == 200 and resposta.json()["status"] == "CANCELADO"
    assert restante(cliente, "moqueca-peixe") == 1
    assert pedir(cliente, chave="chave-beto", usuario=BETO).status_code == 202


def test_cliente_nao_cancela_depois_que_a_cozinha_comecou(cliente):
    pedido_id = pedir(cliente).json()["id"]
    status(cliente, pedido_id, "EM_PREPARO")
    resposta = cliente.post(f"/pedidos/{pedido_id}/cancelar", headers=ANA)
    assert resposta.status_code == 409
    assert "já começou a preparar" in resposta.json()["detail"]


def test_outro_cliente_nao_cancela_pedido_alheio(cliente):
    pedido_id = pedir(cliente).json()["id"]
    assert cliente.post(f"/pedidos/{pedido_id}/cancelar", headers=BETO).status_code == 404


def test_cozinha_cancela_em_preparo_e_devolve_estoque(cliente):
    estoque(cliente, "moqueca-peixe", 5)
    pedido_id = pedir(cliente, pedido(("moqueca-peixe", 2))).json()["id"]
    status(cliente, pedido_id, "EM_PREPARO")
    assert status(cliente, pedido_id, "CANCELADO").status_code == 200
    assert restante(cliente, "moqueca-peixe") == 5
    assert status(cliente, pedido_id, "CANCELADO").status_code == 409  # não devolve duas vezes
    assert restante(cliente, "moqueca-peixe") == 5


def test_cancelar_sem_limite_de_estoque_nao_cria_limite(cliente):
    estoque(cliente, "moqueca-peixe", 5)
    pedido_id = pedir(cliente).json()["id"]
    estoque(cliente, "moqueca-peixe", None)  # gerente tirou o limite depois
    assert status(cliente, pedido_id, "CANCELADO").status_code == 200
    assert restante(cliente, "moqueca-peixe") is None


def test_entrega_passa_por_saiu_para_entrega(cliente):
    corpo = pedido(
        ("moqueca-peixe", 1), tipo="entrega", endereco="Rua da Lama, 100, Jardim da Penha"
    )
    pedido_id = pedir(cliente, corpo).json()["id"]
    status(cliente, pedido_id, "EM_PREPARO")
    status(cliente, pedido_id, "PRONTO")
    assert status(cliente, pedido_id, "ENTREGUE").status_code == 409  # não pula o motoboy
    assert status(cliente, pedido_id, "SAIU_PARA_ENTREGA").json()["status"] == "SAIU_PARA_ENTREGA"
    assert status(cliente, pedido_id, "CANCELADO").status_code == 409
    assert status(cliente, pedido_id, "ENTREGUE").json()["status"] == "ENTREGUE"


def test_retirada_nao_sai_para_entrega(cliente):
    pedido_id = pedir(cliente).json()["id"]
    status(cliente, pedido_id, "EM_PREPARO")
    status(cliente, pedido_id, "PRONTO")
    assert status(cliente, pedido_id, "SAIU_PARA_ENTREGA").status_code == 409


# ---------- pagamento de demonstração ----------


def test_cartao_guarda_so_bandeira_e_final(cliente):
    cartao = {"forma": "cartao", "bandeira": "visa", "final": "4242"}
    criado = pedir(cliente, pedido(("moqueca-peixe", 1), pagamento=cartao)).json()
    assert criado["pagamento"] == cartao


def test_numero_do_cartao_nunca_e_aceito(cliente):
    """Campo extra é recusado: número, validade e CVV não têm como chegar à API."""
    cartao = {"forma": "cartao", "bandeira": "visa", "final": "4242", "numero": "4242424242424242"}
    assert pedir(cliente, pedido(("moqueca-peixe", 1), pagamento=cartao)).status_code == 422
    cvv = {"forma": "cartao", "bandeira": "visa", "final": "4242", "cvv": "123"}
    assert (
        pedir(cliente, pedido(("moqueca-peixe", 1), pagamento=cvv), "chave-0002").status_code == 422
    )


def test_campos_de_pagamento_validados(cliente):
    invalidos = [
        {"forma": "cartao"},  # sem bandeira e final
        {"forma": "cartao", "bandeira": "visa", "final": "42"},
        {"forma": "boleto"},
        {"forma": "pix", "final": "4242"},
        {"forma": "pix", "troco_para_centavos": 20000},
    ]
    for n, pagamento in enumerate(invalidos):
        corpo = pedido(("moqueca-peixe", 1), pagamento=pagamento)
        assert pedir(cliente, corpo, f"chave-{n:04d}").status_code == 422, pagamento
    sem_pagamento = pedido(("moqueca-peixe", 1))
    del sem_pagamento["pagamento"]
    assert pedir(cliente, sem_pagamento, "chave-sem").status_code == 422


def test_troco_precisa_cobrir_o_total(cliente):
    pouco = {"forma": "dinheiro", "troco_para_centavos": 10000}  # total R$ 139,90
    resposta = pedir(cliente, pedido(("moqueca-peixe", 1), pagamento=pouco))
    assert resposta.status_code == 422
    assert resposta.json()["detail"] == "O troco precisa ser para um valor a partir de R$ 139,90."
    certo = {"forma": "dinheiro", "troco_para_centavos": 15000}
    criado = pedir(cliente, pedido(("moqueca-peixe", 1), pagamento=certo), "chave-0002").json()
    assert criado["pagamento"] == certo
    sem_troco = pedir(
        cliente, pedido(("moqueca-peixe", 1), pagamento={"forma": "dinheiro"}), "chave-0003"
    )
    assert sem_troco.status_code == 202


# ---------- cupom ----------


def usos(codigo):
    tabela = boto3.resource("dynamodb").Table(dados.config.TABELA)
    return int(tabela.get_item(Key={"PK": f"CUPOM#{codigo}", "SK": "CUPOM"})["Item"]["usados"])


def test_cupom_valido_da_desconto(cliente):
    criado = pedir(cliente, pedido(("moqueca-peixe", 1), cupom="bemvindo10")).json()
    assert criado["cupom"] == "BEMVINDO10"
    assert criado["desconto_centavos"] == 1399
    assert criado["total_centavos"] == 13990 - 1399
    assert usos("BEMVINDO10") == 1


def test_cupom_inexistente_ou_vencido(cliente, relogio):
    resposta = pedir(cliente, pedido(("moqueca-peixe", 1), cupom="LAGOSTA"))
    assert resposta.status_code == 422 and "não existe" in resposta.json()["detail"]
    relogio.ajustar(datetime(2027, 7, 1, 12, 0, tzinfo=FUSO))  # MOQUECA15 vale até 30/06/2027
    resposta = pedir(cliente, pedido(("moqueca-peixe", 1), cupom="MOQUECA15"), chave="chave-0002")
    assert resposta.status_code == 422 and "venceu" in resposta.json()["detail"]


def test_cupom_respeita_o_limite_de_usos(cliente):
    tabela = boto3.resource("dynamodb").Table(dados.config.TABELA)
    tabela.update_item(
        Key={"PK": "CUPOM#MOQUECA15", "SK": "CUPOM"},
        UpdateExpression="SET usados = :u",
        ExpressionAttributeValues={":u": 49},  # limite 50
    )
    corpo = pedido(("moqueca-peixe", 1), cupom="MOQUECA15")
    assert pedir(cliente, corpo).status_code == 202
    resposta = pedir(cliente, corpo, chave="chave-beto", usuario=BETO)
    assert resposta.status_code == 422 and "limite" in resposta.json()["detail"]
    assert usos("MOQUECA15") == 50


def test_ultimo_uso_do_cupom_disputado_so_um_leva(cliente, monkeypatch):
    tabela = boto3.resource("dynamodb").Table(dados.config.TABELA)
    tabela.update_item(
        Key={"PK": "CUPOM#MOQUECA15", "SK": "CUPOM"},
        UpdateExpression="SET usados = :u",
        ExpressionAttributeValues={":u": 49},
    )
    corpo = pedido(("moqueca-peixe", 1), cupom="MOQUECA15")
    validar = dados._cupom_valido
    respostas = {}

    def validacao_com_corrida(codigo, dia):
        lido = validar(codigo, dia)  # Ana vê 49 de 50: passa
        if "beto" not in respostas:
            respostas["beto"] = None
            respostas["beto"] = pedir(cliente, corpo, chave="chave-beto", usuario=BETO)
        return lido

    monkeypatch.setattr(dados, "_cupom_valido", validacao_com_corrida)
    respostas["ana"] = pedir(cliente, corpo)
    assert respostas["beto"].status_code == 202
    assert respostas["ana"].status_code == 422
    assert usos("MOQUECA15") == 50


def test_cancelar_devolve_o_uso_do_cupom(cliente):
    pedido_id = pedir(cliente, pedido(("moqueca-peixe", 1), cupom="BEMVINDO10")).json()["id"]
    cliente.post(f"/pedidos/{pedido_id}/cancelar", headers=ANA)
    assert usos("BEMVINDO10") == 0


# ---------- relatório do gerente ----------


def test_relatorio_do_dia(cliente):
    a = pedir(cliente, pedido(("moqueca-peixe", 1), ("suco-caju", 2))).json()
    pedir(cliente, pedido(("suco-caju", 4)), chave="chave-beto", usuario=BETO)
    cancelado = pedir(cliente, pedido(("moqueca-mista", 1)), chave="chave-0003").json()
    cliente.post(f"/pedidos/{cancelado['id']}/cancelar", headers=ANA)
    status(cliente, a["id"], "EM_PREPARO")

    assert cliente.get("/gerente/relatorio", headers=COZINHA).status_code == 403
    r = cliente.get("/gerente/relatorio", headers=GERENTE).json()
    assert r["dia"] == "2026-12-30"
    assert r["pedidos"] == 3
    assert r["faturamento_centavos"] == (13990 + 2 * 990) + 4 * 990
    assert r["ticket_medio_centavos"] == r["faturamento_centavos"] // 2
    assert r["por_status"] == {
        "RECEBIDO": 1,
        "EM_PREPARO": 1,
        "PRONTO": 0,
        "SAIU_PARA_ENTREGA": 0,
        "ENTREGUE": 0,
        "CANCELADO": 1,
    }
    assert r["mais_vendidos"][0]["id"] == "suco-caju"
    assert r["mais_vendidos"][0]["quantidade"] == 6
    assert cliente.get("/gerente/relatorio?dia=2026-12-29", headers=GERENTE).json()["pedidos"] == 0
