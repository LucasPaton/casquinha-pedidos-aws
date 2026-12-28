"""Acesso ao DynamoDB (tabela única), à fila SQS e ao bucket S3.

Desenho da tabela (chave PK + SK):

| Entidade | PK               | SK               |
|----------|------------------|------------------|
| Cardápio | CARDAPIO         | ITEM#<item_id>   |
| Pedido   | PEDIDO#<id>      | PEDIDO           |
"""

import hashlib
import json
import uuid
from datetime import UTC, datetime
from decimal import Decimal
from functools import cache

import boto3
from boto3.dynamodb.conditions import Key
from botocore.config import Config
from botocore.exceptions import ClientError

from app import config

RECEBIDO, EM_PREPARO, PRONTO, ENTREGUE, CANCELADO = (
    "RECEBIDO",
    "EM_PREPARO",
    "PRONTO",
    "ENTREGUE",
    "CANCELADO",
)
FINAIS = (ENTREGUE, CANCELADO)

# Namespace fixo: o id do pedido sai de (cliente, Idempotency-Key), então a mesma chave
# sempre cai no mesmo item do DynamoDB e um único PutItem condicional garante a idempotência.
_NAMESPACE_PEDIDOS = uuid.UUID("6f1c2a52-6c3b-4f0e-9d7a-2b8e5c1d4a90")


class ItemInexistente(ValueError):
    pass


class ChaveReutilizada(ValueError):
    """Mesma Idempotency-Key com um corpo diferente do pedido original."""


class Conflito(Exception):
    """O pedido não estava no status esperado (outra entrega ou a cozinha mudou antes)."""


# Clientes criados sob demanda: na Lambda são reaproveitados entre invocações e, nos testes,
# só nascem depois que o moto já está ativo. O endpoint pode ser trocado por AWS_ENDPOINT_URL.
@cache
def tabela():
    return boto3.resource("dynamodb").Table(config.TABELA)


@cache
def sqs():
    return boto3.client("sqs")


@cache
def s3():
    return boto3.client("s3", config=Config(signature_version="s3v4"))


def _agora():
    return datetime.now(UTC).isoformat(timespec="seconds")


def _sem_decimal(valor):
    """O DynamoDB devolve números como Decimal; aqui todos são inteiros (centavos, quantidades)."""
    if isinstance(valor, Decimal):
        return int(valor)
    if isinstance(valor, list):
        return [_sem_decimal(v) for v in valor]
    if isinstance(valor, dict):
        return {k: _sem_decimal(v) for k, v in valor.items()}
    return valor


def publico(item):
    """Formato do pedido devolvido pela API (sem as chaves internas da tabela)."""
    p = _sem_decimal(item)
    return {
        "id": p["id"],
        "cliente": p["cliente"],
        "status": p["status"],
        "itens": p["itens"],
        "total_centavos": p["total_centavos"],
        "criado_em": p["criado_em"],
        "atualizado_em": p["atualizado_em"],
        "tem_comprovante": "comprovante" in p,
    }


# ---------- cardápio ----------


def listar_cardapio():
    resposta = tabela().query(KeyConditionExpression=Key("PK").eq("CARDAPIO"))
    itens = [_sem_decimal(i) for i in resposta["Items"]]
    return [
        {k: i[k] for k in ("id", "nome", "descricao", "preco_centavos")}
        for i in sorted(itens, key=lambda i: i["nome"])
    ]


def semear_cardapio(itens):
    """Grava os itens do cardápio (usado no ambiente local e nos testes; na AWS é o Terraform)."""
    with tabela().batch_writer() as lote:
        for item in itens:
            lote.put_item(Item={"PK": "CARDAPIO", "SK": f"ITEM#{item['id']}", **item})


# ---------- pedidos ----------


def criar_pedido(cliente, itens, chave_idempotencia):
    """Grava o pedido como RECEBIDO. Devolve (pedido, novo).

    `itens` é uma lista de (item_id, quantidade). O preço vem sempre do cardápio, nunca do cliente.
    Repetir a mesma chave com o mesmo corpo devolve o pedido original (novo=False).
    """
    assinatura = hashlib.sha256(json.dumps(sorted(itens)).encode()).hexdigest()
    pedido_id = str(uuid.uuid5(_NAMESPACE_PEDIDOS, f"{cliente}#{chave_idempotencia}"))

    precos = {i["id"]: i for i in listar_cardapio()}
    linhas = []
    for item_id, quantidade in itens:
        if item_id not in precos:
            raise ItemInexistente(item_id)
        item = precos[item_id]
        linhas.append(
            {
                "id": item_id,
                "nome": item["nome"],
                "quantidade": quantidade,
                "preco_centavos": item["preco_centavos"],
            }
        )

    agora = _agora()
    novo = {
        "PK": f"PEDIDO#{pedido_id}",
        "SK": "PEDIDO",
        "id": pedido_id,
        "cliente": cliente,
        "status": RECEBIDO,
        "itens": linhas,
        "total_centavos": sum(i["quantidade"] * i["preco_centavos"] for i in linhas),
        "assinatura": assinatura,
        "criado_em": agora,
        "atualizado_em": agora,
    }
    try:
        tabela().put_item(Item=novo, ConditionExpression="attribute_not_exists(PK)")
        return publico(novo), True
    except ClientError as erro:
        if erro.response["Error"]["Code"] != "ConditionalCheckFailedException":
            raise
    existente = tabela().get_item(Key={"PK": f"PEDIDO#{pedido_id}", "SK": "PEDIDO"})["Item"]
    if existente["assinatura"] != assinatura:
        raise ChaveReutilizada(chave_idempotencia)
    return publico(existente), False


def obter_pedido(pedido_id):
    """Item completo do pedido (com assinatura e chave do comprovante) ou None."""
    item = tabela().get_item(Key={"PK": f"PEDIDO#{pedido_id}", "SK": "PEDIDO"}).get("Item")
    return _sem_decimal(item) if item else None


def mudar_status(pedido_id, novo, de=None, comprovante=None):
    """Troca o status de forma condicional. `de` = status aceitos como ponto de partida."""
    sets = ["#s = :novo", "atualizado_em = :agora"]
    valores = {":novo": novo, ":agora": _agora()}
    condicao = "attribute_exists(PK)"
    if de:
        marcadores = []
        for n, status in enumerate(de):
            valores[f":de{n}"] = status
            marcadores.append(f":de{n}")
        condicao += f" AND #s IN ({', '.join(marcadores)})"
    if comprovante:
        sets.append("comprovante = :comp")
        valores[":comp"] = comprovante
    try:
        resposta = tabela().update_item(
            Key={"PK": f"PEDIDO#{pedido_id}", "SK": "PEDIDO"},
            UpdateExpression="SET " + ", ".join(sets),
            ConditionExpression=condicao,
            ExpressionAttributeNames={"#s": "status"},
            ExpressionAttributeValues=valores,
            ReturnValues="ALL_NEW",
        )
    except ClientError as erro:
        if erro.response["Error"]["Code"] == "ConditionalCheckFailedException":
            raise Conflito(pedido_id) from erro
        raise
    return publico(resposta["Attributes"])


# ---------- fila e comprovantes ----------


def publicar(pedido_id):
    sqs().send_message(QueueUrl=config.FILA_URL, MessageBody=json.dumps({"pedido_id": pedido_id}))


def salvar_comprovante(pedido_id, html):
    chave = f"comprovantes/{pedido_id}.html"
    s3().put_object(
        Bucket=config.BUCKET, Key=chave, Body=html.encode(), ContentType="text/html; charset=utf-8"
    )
    return chave


def url_comprovante(chave):
    return s3().generate_presigned_url(
        "get_object",
        Params={"Bucket": config.BUCKET, "Key": chave},
        ExpiresIn=config.URL_EXPIRA_SEGUNDOS,
    )
