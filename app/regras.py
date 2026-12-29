"""Regras de negócio puras, sem AWS: horário, valores do pedido, status e relatório."""

from collections import Counter
from datetime import datetime, time
from zoneinfo import ZoneInfo

from app import config

RECEBIDO, EM_PREPARO, PRONTO, SAIU_PARA_ENTREGA, ENTREGUE, CANCELADO = (
    "RECEBIDO",
    "EM_PREPARO",
    "PRONTO",
    "SAIU_PARA_ENTREGA",
    "ENTREGUE",
    "CANCELADO",
)
STATUS = (RECEBIDO, EM_PREPARO, PRONTO, SAIU_PARA_ENTREGA, ENTREGUE, CANCELADO)

# Máquina de estados: de onde se pode ir para onde, por tipo de pedido. Tudo fora daqui é
# recusado. Na entrega, o pedido pronto passa por "saiu para entrega"; na retirada, não.
_COMUM = {
    RECEBIDO: {EM_PREPARO, CANCELADO},
    EM_PREPARO: {PRONTO, CANCELADO},
    ENTREGUE: set(),
    CANCELADO: set(),
}
TRANSICOES = {
    "retirada": {**_COMUM, PRONTO: {ENTREGUE}, SAIU_PARA_ENTREGA: set()},
    "entrega": {**_COMUM, PRONTO: {SAIU_PARA_ENTREGA}, SAIU_PARA_ENTREGA: {ENTREGUE}},
}
# O cliente só cancela enquanto a cozinha não começou.
CLIENTE_CANCELA_EM = {RECEBIDO}

DIAS = ("segunda", "terça", "quarta", "quinta", "sexta", "sábado", "domingo")


def agora():
    """Relógio da loja. Os testes trocam esta função para fixar o horário."""
    return datetime.now(ZoneInfo(config.FUSO))


def dia(momento):
    return momento.date().isoformat()


def _horario():
    abre, fecha = (time.fromisoformat(h) for h in config.HORARIO.split("-"))
    return abre, fecha


def aberto(momento):
    abre, fecha = _horario()
    return momento.weekday() not in config.DIAS_FECHADOS and abre <= momento.time() < fecha


def descricao_horario():
    abre, fecha = _horario()
    fechados = [DIAS[d] for d in sorted(config.DIAS_FECHADOS)]
    texto = f"das {abre:%H:%M} às {fecha:%H:%M}"
    return f"{texto}, exceto {', '.join(fechados)}" if fechados else f"{texto}, todos os dias"


def pode_mudar(atual, novo, tipo="retirada"):
    return novo in TRANSICOES[tipo][atual]


def _intervalo(texto):
    minimo, maximo = (int(m) for m in texto.split("-"))
    return [minimo, maximo]


def previsao_minutos():
    """Tempo estimado (mínimo e máximo, em minutos) por tipo de pedido. Vem da configuração."""
    return {
        "retirada": _intervalo(config.PREVISAO_RETIRADA),
        "entrega": _intervalo(config.PREVISAO_ENTREGA),
    }


def valores(subtotal, tipo, percentual_cupom=0):
    """Desconto do cupom vale só sobre os itens; a taxa de entrega não tem desconto."""
    desconto = subtotal * percentual_cupom // 100
    taxa = config.TAXA_ENTREGA_CENTAVOS if tipo == "entrega" else 0
    return {
        "subtotal_centavos": subtotal,
        "desconto_centavos": desconto,
        "taxa_entrega_centavos": taxa,
        "total_centavos": subtotal - desconto + taxa,
    }


def relatorio(pedidos):
    """Fechamento do dia. Pedido cancelado conta no status, mas não no faturamento.

    Mais vendidos: por quantidade; no empate, quem trouxe mais receita.
    """
    validos = [p for p in pedidos if p["status"] != CANCELADO]
    faturamento = sum(p["total_centavos"] for p in validos)
    vendidos = Counter()
    receita = Counter()
    nomes = {}
    for p in validos:
        for i in p["itens"]:
            vendidos[i["id"]] += i["quantidade"]
            receita[i["id"]] += i["quantidade"] * i["preco_centavos"]
            nomes[i["id"]] = i["nome"]
    return {
        "pedidos": len(pedidos),
        "faturamento_centavos": faturamento,
        "ticket_medio_centavos": faturamento // len(validos) if validos else 0,
        "por_status": {s: sum(p["status"] == s for p in pedidos) for s in STATUS},
        "mais_vendidos": [
            {"id": i, "nome": nomes[i], "quantidade": q, "receita_centavos": receita[i]}
            for i, q in sorted(vendidos.items(), key=lambda iq: (-iq[1], -receita[iq[0]]))[:5]
        ],
    }


def faturamento_por_dia(pedidos):
    """[{dia, pedidos, faturamento_centavos}] em ordem de data, só dos dias com pedido."""
    dias = {}
    for p in pedidos:
        d = dias.setdefault(p["criado_em"][:10], {"pedidos": 0, "faturamento_centavos": 0})
        d["pedidos"] += 1
        if p["status"] != CANCELADO:
            d["faturamento_centavos"] += p["total_centavos"]
    return [{"dia": d, **v} for d, v in sorted(dias.items())]
