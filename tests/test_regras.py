"""Regras puras: horário de funcionamento, valores, máquina de estados e relatório."""

from datetime import datetime

import pytest

from app import regras
from tests.conftest import FUSO


def em(dia, hora, minuto=0):
    return datetime(2026, 12, dia, hora, minuto, tzinfo=FUSO)


@pytest.mark.parametrize(
    ("momento", "esperado"),
    [
        (em(30, 11, 0), True),  # quarta, abre às 11:00 em ponto
        (em(30, 22, 59), True),
        (em(30, 23, 0), False),  # fecha às 23:00
        (em(30, 10, 59), False),
        (em(28, 12, 0), False),  # segunda: fechado o dia todo
        (em(27, 12, 0), True),  # domingo
    ],
)
def test_horario_de_funcionamento(momento, esperado):
    assert regras.aberto(momento) is esperado


def test_horario_e_configuravel(monkeypatch):
    monkeypatch.setattr(regras.config, "HORARIO", "18:00-22:00")
    monkeypatch.setattr(regras.config, "DIAS_FECHADOS", set())
    assert not regras.aberto(em(30, 12, 0))
    assert regras.aberto(em(28, 19, 0))
    assert regras.descricao_horario() == "das 18:00 às 22:00, todos os dias"


def test_dia_usa_o_fuso_de_vitoria():
    utc_madrugada = datetime.fromisoformat("2026-12-31T02:30:00+00:00")  # 23:30 do dia 30 em SP
    assert regras.dia(utc_madrugada.astimezone(FUSO)) == "2026-12-30"


def test_valores_retirada_sem_taxa():
    assert regras.valores(5000, "retirada") == {
        "subtotal_centavos": 5000,
        "desconto_centavos": 0,
        "taxa_entrega_centavos": 0,
        "total_centavos": 5000,
    }


def test_desconto_nao_incide_na_taxa_de_entrega():
    v = regras.valores(5000, "entrega", percentual_cupom=10)
    assert v["desconto_centavos"] == 500
    assert v["taxa_entrega_centavos"] == 800
    assert v["total_centavos"] == 5000 - 500 + 800


def test_desconto_em_centavos_inteiros_arredonda_para_baixo():
    assert regras.valores(999, "retirada", 15)["desconto_centavos"] == 149


@pytest.mark.parametrize(
    ("atual", "novo", "pode"),
    [
        ("RECEBIDO", "EM_PREPARO", True),
        ("RECEBIDO", "CANCELADO", True),
        ("RECEBIDO", "PRONTO", False),  # não pula etapa
        ("EM_PREPARO", "PRONTO", True),
        ("EM_PREPARO", "RECEBIDO", False),  # não volta
        ("PRONTO", "ENTREGUE", True),
        ("PRONTO", "SAIU_PARA_ENTREGA", False),  # retirada não sai para entrega
        ("PRONTO", "CANCELADO", False),  # comida pronta não se cancela
        ("ENTREGUE", "CANCELADO", False),
        ("CANCELADO", "EM_PREPARO", False),
    ],
)
def test_maquina_de_estados_retirada(atual, novo, pode):
    assert regras.pode_mudar(atual, novo, "retirada") is pode


@pytest.mark.parametrize(
    ("atual", "novo", "pode"),
    [
        ("PRONTO", "SAIU_PARA_ENTREGA", True),
        ("PRONTO", "ENTREGUE", False),  # entrega passa obrigatoriamente pelo motoboy
        ("SAIU_PARA_ENTREGA", "ENTREGUE", True),
        ("SAIU_PARA_ENTREGA", "CANCELADO", False),
        ("SAIU_PARA_ENTREGA", "PRONTO", False),
        ("EM_PREPARO", "CANCELADO", True),
    ],
)
def test_maquina_de_estados_entrega(atual, novo, pode):
    assert regras.pode_mudar(atual, novo, "entrega") is pode


def test_previsao_configuravel(monkeypatch):
    assert regras.previsao_minutos() == {"retirada": [20, 30], "entrega": [40, 55]}
    monkeypatch.setattr(regras.config, "PREVISAO_ENTREGA", "30-45")
    assert regras.previsao_minutos()["entrega"] == [30, 45]


def test_relatorio_ignora_cancelados_no_faturamento():
    def p(status, total, *itens):
        return {
            "status": status,
            "total_centavos": total,
            "itens": [
                {"id": i, "nome": i.title(), "quantidade": q, "preco_centavos": 1000}
                for i, q in itens
            ],
        }

    pedidos = [
        p("ENTREGUE", 3000, ("moqueca", 2), ("suco", 1)),
        p("RECEBIDO", 1000, ("suco", 3)),
        p("CANCELADO", 9000, ("moqueca", 9)),
    ]
    r = regras.relatorio(pedidos)
    assert r["pedidos"] == 3
    assert r["faturamento_centavos"] == 4000
    assert r["ticket_medio_centavos"] == 2000
    assert r["por_status"]["CANCELADO"] == 1 and r["por_status"]["ENTREGUE"] == 1
    assert r["mais_vendidos"][0] == {
        "id": "suco",
        "nome": "Suco",
        "quantidade": 4,
        "receita_centavos": 4000,
    }


def test_relatorio_vazio():
    assert regras.relatorio([])["ticket_medio_centavos"] == 0
