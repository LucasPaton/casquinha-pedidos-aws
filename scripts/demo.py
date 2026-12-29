"""Enche a Casquinha com uma semana de pedidos fictícios, para a gerência ter o que mostrar.

Usa as mesmas funções da API (preço no servidor, cupom atômico, máquina de estados), só que
com o relógio voltado para os dias escolhidos. Clientes e endereços são inventados; os pedidos
levam cliente "demo-..." para dar para achar e apagar depois. Não passa pela fila: comprovante
só existe para pedido feito pelo site.

    PYTHONPATH=build/pacote:. TABELA=casquinha python scripts/demo.py --dias 6
"""

import argparse
import random
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from app import config, dados, regras
from app.demo import novo_pedido

FUSO = ZoneInfo(config.FUSO)


def pedidos_do_dia(sorteio, dia):
    """Quantos pedidos e em que horários: mais no almoço de fim de semana e no jantar."""
    fim_de_semana = dia.weekday() >= 5
    total = sorteio.randint(26, 38) if fim_de_semana else sorteio.randint(14, 24)
    horarios = []
    for _ in range(total):
        pico = sorteio.choice([12.5, 13.2, 19.8, 20.6])
        hora = min(22.6, max(11.1, sorteio.gauss(pico, 0.8)))
        horarios.append(datetime(dia.year, dia.month, dia.day, tzinfo=FUSO) + timedelta(hours=hora))
    return sorted(horarios)


def semear_dia(semente, dia, cardapio):
    sorteio = random.Random(f"{semente}-{dia}")
    criados = 0
    for n, momento in enumerate(pedidos_do_dia(sorteio, dia)):
        pedido = novo_pedido(sorteio, cardapio)
        entrega = pedido["tipo"] == "entrega"
        regras.agora = lambda m=momento: m  # o relógio da loja volta para esse horário
        cliente = f"demo-{sorteio.randint(1, 60):02d}"
        cancelar = sorteio.random() < 0.06  # sorteado antes de gravar: rodar de novo não desalinha
        try:
            criado, novo = dados.criar_pedido(cliente, pedido, f"demo-{dia}-{n}")
        except dados.Recusado as erro:
            print(f"  {momento:%H:%M} recusado: {erro}")
            continue
        if not novo:
            continue  # já semeado numa rodada anterior
        criados += 1
        if cancelar:
            dados.mudar_status(criado["id"], dados.CANCELADO)
            continue
        caminho = (
            ["EM_PREPARO", "PRONTO"] + (["SAIU_PARA_ENTREGA"] if entrega else []) + ["ENTREGUE"]
        )
        for status in caminho:
            dados.mudar_status(criado["id"], status)
    return criados


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--dias", type=int, default=6, help="quantos dias abertos para trás (ontem incluso)"
    )
    parser.add_argument("--semente", type=int, default=2026)
    args = parser.parse_args()

    real_agora = regras.agora
    hoje = regras.dia(real_agora())
    cardapio = {i["id"]: i for i in dados.listar_cardapio()}

    dia, feitos, total = date.fromisoformat(hoje), 0, 0
    while feitos < args.dias:
        dia -= timedelta(days=1)
        if dia.weekday() in config.DIAS_FECHADOS:
            continue
        criados = semear_dia(args.semente, dia, cardapio)
        print(f"{dia:%a %d/%m}: {criados} pedidos")
        feitos, total = feitos + 1, total + criados
    regras.agora = real_agora
    print(f"Pronto: {total} pedidos de demonstração.")


if __name__ == "__main__":
    main()
