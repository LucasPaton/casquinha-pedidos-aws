"""O script de demonstração gera dias cheios usando as mesmas regras da API."""

from app import dados, regras
from scripts import demo


def test_demo_semeia_dias_fechados_e_respeita_o_minimo(aws, relogio, monkeypatch):
    monkeypatch.setattr("sys.argv", ["demo", "--dias", "2"])
    demo.main()
    # Relógio dos testes: quarta 30/12. Dois dias abertos para trás: 29 (ter) e 27 (dom); 28 é segunda.
    assert dados.pedidos_do_dia("2026-12-28") == []
    for dia in ("2026-12-29", "2026-12-27"):
        pedidos = dados.pedidos_do_dia(dia)
        assert len(pedidos) >= 14
        assert all(p["subtotal_centavos"] >= 2000 for p in pedidos)
        assert {p["status"] for p in pedidos} <= {"ENTREGUE", "CANCELADO"}
        assert regras.relatorio(pedidos)["mais_vendidos"]
    # Rodar de novo não duplica nada (chave de idempotência fixa por dia e posição).
    antes = len(dados.pedidos_do_dia("2026-12-27"))
    demo.main()
    assert len(dados.pedidos_do_dia("2026-12-27")) == antes


def test_movimento_anda_so_pedidos_demo_e_respeita_o_horario(aws, relogio):
    import random
    from datetime import datetime

    from app import demo
    from tests.conftest import FUSO, pedido

    corpo = {**pedido(), "itens": [("casquinha-siri", 3)]}
    real, _ = dados.criar_pedido("cliente-de-verdade", corpo, "k1")
    sorteio = random.Random(7)
    for _ in range(12):
        demo.movimentar(sorteio)
    hoje = dados.pedidos_do_dia("2026-12-30")
    demos = [p for p in hoje if p["cliente"].startswith("demo-")]
    assert len(demos) >= 5
    assert len({p["status"] for p in demos}) >= 3  # a fila fica variada, não só "entregue"
    assert dados.obter_pedido(real["id"])["status"] == "RECEBIDO"

    # Estoque padrão do dia aplicado uma vez, e baixado pelos pedidos.
    estoque = dados.estoque_do_dia("2026-12-30")
    assert estoque["casquinha-siri"] < demo.ESTOQUE_PADRAO["entradas"]

    relogio.ajustar(datetime(2026, 12, 30, 23, 30, tzinfo=FUSO))  # depois de fechar
    demo.movimentar(sorteio)
    fechado = dados.pedidos_do_dia("2026-12-30")
    assert len(fechado) == len(hoje)  # fechada, não chega pedido novo
    assert {p["status"] for p in fechado} <= {"ENTREGUE", "CANCELADO"}
    assert dados.obter_pedido(real["id"])["status"] == "CANCELADO"  # nem começou: cancelado
