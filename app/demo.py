"""Movimento de demonstração: o dia do restaurante andando sozinho.

Uma regra do EventBridge chama `handler` a cada 10 minutos.
- Na primeira chamada com a loja aberta, cada item ganha o estoque padrão do dia.
- Com a loja aberta, os pedidos "demo-..." de hoje andam um passo e chegam pedidos novos, então
  quem entra com as contas de demonstração vê a fila em todos os status. Pedido de gente de
  verdade não é mexido durante o expediente.
- Com a loja fechada, o dia é fechado: o que estava pronto ou na rua é entregue, o que nem
  começou ou estava no fogo é cancelado (devolvendo estoque). Nenhum dia termina pela metade.
Usa as mesmas funções da API (preço no servidor, estoque e cupom atômicos).
"""

import random
import uuid
from datetime import date, timedelta

from app import config, dados, regras

NOMES = [
    "Marina",
    "Rafael",
    "Bia",
    "João Pedro",
    "Léo",
    "Carla",
    "Tonho",
    "Juliana",
    "Diego",
    "Fernanda",
    "Seu Zé",
    "Patrícia",
    "Gabriel",
    "Larissa",
    "Thiago",
    "Aline",
    "Vitor",
    "Renata",
    "Bruno",
    "Camila",
    "Otávio",
    "Lívia",
    "Caio",
    "Helena",
]
RUAS = [
    "Rua Aleixo Netto",
    "Av. Saturnino de Brito",
    "Rua Joaquim Lírio",
    "Av. Rio Branco",
    "Rua Chapot Presvot",
    "Rua Moacir Avidos",
    "Av. Desembargador Santos Neves",
]
BAIRROS = [
    "Praia do Canto",
    "Praia do Suá",
    "Santa Lúcia",
    "Jardim da Penha",
    "Mata da Praia",
    "Bento Ferreira",
]
OBS = [
    "Pirão à parte",
    "Sem coentro",
    "Caprichar na farofa",
    "Sem cebola no vinagrete",
    "Talheres, por favor",
]

# Peso de cada item: moquecas e casquinha puxam a fila, como num restaurante de verdade.
PESOS = {
    "casquinha-siri": 9,
    "bolinho-bacalhau": 6,
    "moqueca-peixe": 8,
    "moqueca-camarao": 7,
    "moqueca-mista": 6,
    "moqueca-individual": 5,
    "torta-capixaba": 3,
    "isca-peixe": 5,
    "camarao-alho": 4,
    "suco-caju": 6,
    "agua-coco": 5,
    "refrigerante": 4,
}


def montar(sorteio, cardapio):
    ids = [i for i in cardapio if i in PESOS] + [i for i in cardapio if i not in PESOS]
    pesos = [PESOS.get(i, 1) for i in ids]
    while True:
        escolhidos = sorteio.choices(ids, weights=pesos, k=sorteio.randint(1, 4))
        itens = [(i, sorteio.choice([1, 1, 1, 2])) for i in dict.fromkeys(escolhidos)]
        if (
            sum(cardapio[i]["preco_centavos"] * q for i, q in itens)
            >= config.PEDIDO_MINIMO_CENTAVOS
        ):
            return itens


def pagamento(sorteio):
    forma = sorteio.choices(["cartao", "pix", "dinheiro"], weights=[6, 5, 2])[0]
    if forma == "cartao":
        return {
            "forma": "cartao",
            "bandeira": sorteio.choice(["visa", "mastercard", "elo"]),
            "final": "4242",
        }
    return {"forma": forma}


def novo_pedido(sorteio, cardapio):
    entrega = sorteio.random() < 0.55
    return {
        "itens": montar(sorteio, cardapio),
        "tipo": "entrega" if entrega else "retirada",
        "endereco": (
            f"{sorteio.choice(RUAS)}, {sorteio.randint(10, 1500)}, {sorteio.choice(BAIRROS)}"
            if entrega
            else None
        ),
        "nome": sorteio.choice(NOMES),
        "observacao": sorteio.choice(OBS) if sorteio.random() < 0.25 else None,
        "cupom": "BEMVINDO10" if sorteio.random() < 0.15 else None,
        "pagamento": pagamento(sorteio),
    }


# Estoque de um dia normal, por categoria. A gerente muda no painel quando quiser.
ESTOQUE_PADRAO = {
    "entradas": 40,
    "moquecas": 25,
    "pratos": 20,
    "porcoes": 30,
    "sobremesas": 20,
    "bebidas": 80,
}


def proximo(pedido):
    """O passo seguinte do pedido na cozinha (cancelar nunca é o passo "normal")."""
    destinos = regras.TRANSICOES[pedido["tipo"]][pedido["status"]] - {regras.CANCELADO}
    return next(iter(destinos), None)


def fechar_dia(dia):
    """Termina todos os pedidos do dia: pronto/na rua vira entregue, o resto é cancelado."""
    fechados = 0
    for pedido in dados.pedidos_do_dia(dia):
        if pedido["status"] in (regras.ENTREGUE, regras.CANCELADO):
            continue
        cancelar = pedido["status"] in (regras.RECEBIDO, regras.EM_PREPARO)
        try:
            if cancelar:
                dados.mudar_status(pedido["id"], regras.CANCELADO)
            else:
                while destino := proximo(pedido):
                    dados.mudar_status(pedido["id"], destino)
                    pedido = {**pedido, "status": destino}
            fechados += 1
        except dados.Conflito:
            pass  # mudou agora há pouco; a próxima rodada termina
    return fechados


def movimentar(sorteio=None):
    momento = regras.agora()
    hoje = regras.dia(momento)
    if not regras.aberto(momento):
        ontem = (date.fromisoformat(hoje) - timedelta(days=1)).isoformat()
        return {"aberto": False, "fechados": fechar_dia(ontem) + fechar_dia(hoje)}
    dados.abrir_estoque_do_dia(hoje, ESTOQUE_PADRAO)
    sorteio = sorteio or random.Random()
    andaram = novos = 0
    for pedido in dados.pedidos_do_dia(hoje):
        if not (pedido["cliente"] or "").startswith("demo-") or sorteio.random() < 0.45:
            continue
        destino = proximo(pedido)
        if pedido["status"] == regras.RECEBIDO and sorteio.random() < 0.04:
            destino = regras.CANCELADO
        if destino:
            try:
                dados.mudar_status(pedido["id"], destino)
                andaram += 1
            except dados.Conflito:
                pass  # alguém da cozinha mexeu no mesmo instante
    cardapio = {i["id"]: i for i in dados.listar_cardapio()}
    for _ in range(sorteio.choice([0, 1, 1, 2])):
        cliente = f"demo-{sorteio.randint(1, 60):02d}"
        try:
            dados.criar_pedido(cliente, novo_pedido(sorteio, cardapio), str(uuid.uuid4()))
            novos += 1
        except (dados.Recusado, dados.Conflito):
            pass  # esgotado ou cupom no limite: o restaurante segue
    return {"aberto": True, "andaram": andaram, "novos": novos}


def handler(evento, contexto):
    return movimentar()
