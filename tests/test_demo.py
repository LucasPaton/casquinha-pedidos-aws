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
        assert all(p["subtotal_centavos"] >= 3000 for p in pedidos)
        assert {p["status"] for p in pedidos} <= {"ENTREGUE", "CANCELADO"}
        assert regras.relatorio(pedidos)["mais_vendidos"]
    # Rodar de novo não duplica nada (chave de idempotência fixa por dia e posição).
    antes = len(dados.pedidos_do_dia("2026-12-27"))
    demo.main()
    assert len(dados.pedidos_do_dia("2026-12-27")) == antes
