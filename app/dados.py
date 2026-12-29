"""Acesso ao DynamoDB (tabela única), à fila SQS e ao bucket S3.

Desenho da tabela (chave PK + SK, e o índice GSI1 para os pedidos de um dia):

| Entidade        | PK               | SK             | GSI1PK        | GSI1SK    |
|-----------------|------------------|----------------|---------------|-----------|
| Item do cardápio| CARDAPIO         | ITEM#<item_id> |               |           |
| Estoque do dia  | ESTOQUE#<dia>    | ITEM#<item_id> |               |           |
| Cupom           | CUPOM#<codigo>   | CUPOM          |               |           |
| Pedido          | PEDIDO#<id>      | PEDIDO         | DIA#<dia>     | criado_em |

Item sem registro de estoque no dia = sem limite. O gerente marca esgotado gravando 0.
Como a chave do estoque leva o dia, o limite some sozinho na virada do dia.
"""

import hashlib
import json
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from decimal import Decimal
from functools import cache

import boto3
from boto3.dynamodb.conditions import Key
from boto3.dynamodb.types import TypeDeserializer
from botocore.config import Config
from botocore.exceptions import ClientError

from app import config, regras
from app.regras import CANCELADO, RECEBIDO

# Namespace fixo: o id do pedido sai de (cliente, Idempotency-Key), então a mesma chave
# sempre cai no mesmo item do DynamoDB e um único Put condicional garante a idempotência.
_NAMESPACE_PEDIDOS = uuid.UUID("6f1c2a52-6c3b-4f0e-9d7a-2b8e5c1d4a90")


# Mesmo esquema do Terraform (infra/dados.tf), para criar a tabela nos testes e no ambiente local.
ESQUEMA_TABELA = {
    "KeySchema": [
        {"AttributeName": "PK", "KeyType": "HASH"},
        {"AttributeName": "SK", "KeyType": "RANGE"},
    ],
    "AttributeDefinitions": [
        {"AttributeName": n, "AttributeType": "S"} for n in ("PK", "SK", "GSI1PK", "GSI1SK")
    ],
    "GlobalSecondaryIndexes": [
        {
            "IndexName": "GSI1",
            "KeySchema": [
                {"AttributeName": "GSI1PK", "KeyType": "HASH"},
                {"AttributeName": "GSI1SK", "KeyType": "RANGE"},
            ],
            "Projection": {"ProjectionType": "ALL"},
        }
    ],
    "BillingMode": "PAY_PER_REQUEST",
}


class Recusado(ValueError):
    """Regra de negócio recusou o pedido. A mensagem vai direto para o cliente."""


class ItemInexistente(Recusado):
    pass


class ChaveReutilizada(Recusado):
    """Mesma Idempotency-Key com um corpo diferente do pedido original."""


class LojaFechada(Recusado):
    pass


class Esgotado(Recusado):
    pass


class CupomInvalido(Recusado):
    pass


class AbaixoDoMinimo(Recusado):
    pass


class TrocoInsuficiente(Recusado):
    pass


class Conflito(Exception):
    """O pedido não estava no status esperado (outra pessoa ou entrega mudou antes)."""


# Clientes criados sob demanda: na Lambda são reaproveitados entre invocações e, nos testes,
# só nascem depois que o moto já está ativo. O endpoint pode ser trocado por AWS_ENDPOINT_URL.
@cache
def tabela():
    return boto3.resource("dynamodb").Table(config.TABELA)


@cache
def dynamo():
    # O cliente (ao contrário do resource) pode ser usado por várias threads ao mesmo tempo.
    return boto3.client("dynamodb")


@cache
def sqs():
    return boto3.client("sqs")


@cache
def s3():
    return boto3.client("s3", config=Config(signature_version="s3v4"))


def _transacao(itens):
    """TransactWriteItems: tudo ou nada. Devolve None ou os índices cujas condições falharam.

    O client do resource já converte tipos Python para o formato do DynamoDB.
    """
    for item in itens:
        next(iter(item.values()))["TableName"] = config.TABELA
    try:
        tabela().meta.client.transact_write_items(TransactItems=itens)
        return None
    except ClientError as erro:
        if erro.response["Error"]["Code"] != "TransactionCanceledException":
            raise
        motivos = erro.response.get("CancellationReasons", [])
        return {n for n, m in enumerate(motivos) if m.get("Code") == "ConditionalCheckFailed"}


def _agora_iso():
    return regras.agora().isoformat(timespec="seconds")


def _sem_decimal(valor):
    """O DynamoDB devolve números como Decimal; aqui todos são inteiros (centavos, quantidades)."""
    if isinstance(valor, Decimal):
        return int(valor)
    if isinstance(valor, list):
        return [_sem_decimal(v) for v in valor]
    if isinstance(valor, dict):
        return {k: _sem_decimal(v) for k, v in valor.items()}
    return valor


CAMPOS_PUBLICOS = (
    "id",
    "cliente",
    "nome",
    "tipo",
    "endereco",
    "observacao",
    "status",
    "itens",
    "cupom",
    "pagamento",
    "subtotal_centavos",
    "desconto_centavos",
    "taxa_entrega_centavos",
    "total_centavos",
    "criado_em",
    "atualizado_em",
)


def publico(item):
    """Formato do pedido devolvido pela API (sem as chaves internas da tabela)."""
    p = _sem_decimal(item)
    return {**{k: p.get(k) for k in CAMPOS_PUBLICOS}, "tem_comprovante": "comprovante" in p}


# ---------- cardápio, estoque e cupons ----------


def _itens_cardapio():
    resposta = tabela().query(KeyConditionExpression=Key("PK").eq("CARDAPIO"))
    return {i["id"]: _sem_decimal(i) for i in resposta["Items"]}


def estoque_do_dia(dia):
    """{item_id: unidades restantes} só dos itens com limite no dia."""
    resposta = tabela().query(KeyConditionExpression=Key("PK").eq(f"ESTOQUE#{dia}"))
    return {i["SK"].removeprefix("ITEM#"): int(i["restante"]) for i in resposta["Items"]}


def listar_cardapio():
    """Cardápio na ordem do arquivo, com `restante`: None = sem limite, 0 = esgotado."""
    estoque = estoque_do_dia(regras.dia(regras.agora()))
    itens = sorted(_itens_cardapio().values(), key=lambda i: i["ordem"])
    campos = ("id", "categoria", "nome", "descricao", "preco_centavos", "tags")
    return [{**{k: i.get(k) for k in campos}, "restante": estoque.get(i["id"])} for i in itens]


def item_existe(item_id):
    item = tabela().get_item(Key={"PK": "CARDAPIO", "SK": f"ITEM#{item_id}"}).get("Item")
    return item is not None


def definir_estoque(item_id, quantidade):
    """Limite do dia para o item. quantidade=None tira o limite; 0 marca esgotado."""
    chave = {"PK": f"ESTOQUE#{regras.dia(regras.agora())}", "SK": f"ITEM#{item_id}"}
    if quantidade is None:
        tabela().delete_item(Key=chave)
    else:
        tabela().put_item(Item={**chave, "restante": quantidade})


def abrir_estoque_do_dia(dia, padrao_por_categoria):
    """Uma vez por dia: põe o estoque padrão em cada item que ainda não tem limite no dia.

    O marcador ABERTURA impede repetir; o que a gerente já definiu no dia não é tocado.
    """
    try:
        tabela().put_item(
            Item={"PK": "ABERTURA", "SK": dia}, ConditionExpression="attribute_not_exists(PK)"
        )
    except ClientError as erro:
        if erro.response["Error"]["Code"] == "ConditionalCheckFailedException":
            return False
        raise
    for item in _itens_cardapio().values():
        quantidade = padrao_por_categoria.get(item["categoria"])
        if quantidade is None:
            continue
        try:
            tabela().put_item(
                Item={"PK": f"ESTOQUE#{dia}", "SK": f"ITEM#{item['id']}", "restante": quantidade},
                ConditionExpression="attribute_not_exists(PK)",
            )
        except ClientError as erro:
            if erro.response["Error"]["Code"] != "ConditionalCheckFailedException":
                raise
    return True


def semear(itens, cupons):
    """Grava cardápio e cupons (ambiente local e testes; na AWS quem faz é o Terraform)."""
    with tabela().batch_writer() as lote:
        for ordem, item in enumerate(itens):
            lote.put_item(
                Item={"PK": "CARDAPIO", "SK": f"ITEM#{item['id']}", "ordem": ordem, **item}
            )
        for cupom in cupons:
            lote.put_item(
                Item={"PK": f"CUPOM#{cupom['codigo']}", "SK": "CUPOM", "usados": 0, **cupom}
            )


def _cupom_valido(codigo, dia):
    item = tabela().get_item(Key={"PK": f"CUPOM#{codigo}", "SK": "CUPOM"}).get("Item")
    if item is None:
        raise CupomInvalido(f"Cupom {codigo} não existe.")
    if item["valido_ate"] < dia:
        raise CupomInvalido(f"O cupom {codigo} venceu em {item['valido_ate']}.")
    if item["usados"] >= item["limite"]:
        raise CupomInvalido(f"O cupom {codigo} já atingiu o limite de usos.")
    return _sem_decimal(item)


# ---------- pedidos ----------


def criar_pedido(cliente, pedido, chave_idempotencia):
    """Grava o pedido como RECEBIDO. Devolve (pedido, novo).

    `pedido` traz itens [(item_id, quantidade)], tipo, endereco, nome, observacao e cupom.
    Preço, desconto e taxa saem sempre do servidor. Estoque e cupom baixam na mesma transação
    que grava o pedido: ou tudo acontece, ou nada.
    Repetir a mesma chave com o mesmo corpo devolve o pedido original (novo=False).
    """
    quantidades = {}
    for item_id, quantidade in pedido["itens"]:
        quantidades[item_id] = quantidades.get(item_id, 0) + quantidade
    cupom_codigo = (pedido.get("cupom") or "").strip().upper() or None
    corpo = {**pedido, "itens": sorted(quantidades.items()), "cupom": cupom_codigo}
    assinatura = hashlib.sha256(json.dumps(corpo, sort_keys=True).encode()).hexdigest()
    pedido_id = str(uuid.uuid5(_NAMESPACE_PEDIDOS, f"{cliente}#{chave_idempotencia}"))

    existente = obter_pedido(pedido_id)
    if existente:
        if existente["assinatura"] != assinatura:
            raise ChaveReutilizada(
                "Essa Idempotency-Key já foi usada com outro pedido. Gere uma chave nova."
            )
        return publico(existente), False

    momento = regras.agora()
    if not regras.aberto(momento):
        raise LojaFechada(f"Estamos fechados agora. Funcionamos {regras.descricao_horario()}.")
    hoje = regras.dia(momento)

    cardapio = _itens_cardapio()
    linhas = []
    for item_id, quantidade in sorted(quantidades.items()):
        if item_id not in cardapio:
            raise ItemInexistente(f"Item fora do cardápio: {item_id}")
        item = cardapio[item_id]
        linhas.append(
            {
                "id": item_id,
                "nome": item["nome"],
                "quantidade": quantidade,
                "preco_centavos": item["preco_centavos"],
            }
        )
    subtotal = sum(i["quantidade"] * i["preco_centavos"] for i in linhas)
    if pedido["tipo"] == "entrega" and subtotal < config.PEDIDO_MINIMO_CENTAVOS:
        minimo = config.PEDIDO_MINIMO_CENTAVOS
        raise AbaixoDoMinimo(
            f"O pedido mínimo para entrega é de R$ {minimo // 100},{minimo % 100:02d}."
        )
    cupom = _cupom_valido(cupom_codigo, hoje) if cupom_codigo else None
    valores = regras.valores(subtotal, pedido["tipo"], cupom["percentual"] if cupom else 0)
    troco = pedido["pagamento"].get("troco_para_centavos")
    if troco is not None and troco < valores["total_centavos"]:
        total = valores["total_centavos"]
        raise TrocoInsuficiente(
            f"O troco precisa ser para um valor a partir de R$ {total // 100},{total % 100:02d}."
        )

    agora = momento.isoformat(timespec="seconds")
    novo = {
        "PK": f"PEDIDO#{pedido_id}",
        "SK": "PEDIDO",
        "GSI1PK": f"DIA#{hoje}",
        "GSI1SK": agora,
        "id": pedido_id,
        "cliente": cliente,
        "nome": pedido["nome"],
        "tipo": pedido["tipo"],
        "endereco": pedido.get("endereco"),
        "observacao": pedido.get("observacao"),
        "status": RECEBIDO,
        "itens": linhas,
        "cupom": cupom_codigo,
        "pagamento": pedido["pagamento"],
        **valores,
        "assinatura": assinatura,
        "dia": hoje,
        "criado_em": agora,
        "atualizado_em": agora,
    }

    # 2 tentativas cobrem o gerente criar um limite entre a leitura e a transação.
    for _ in range(2):
        estoque = estoque_do_dia(hoje)
        novo["baixas"] = [i["id"] for i in linhas if i["id"] in estoque]
        operacoes = [{"Put": {"Item": novo, "ConditionExpression": "attribute_not_exists(PK)"}}]
        for linha in linhas:
            chave = {"PK": f"ESTOQUE#{hoje}", "SK": f"ITEM#{linha['id']}"}
            if linha["id"] in estoque:
                operacoes.append(
                    {
                        "Update": {
                            "Key": chave,
                            "UpdateExpression": "SET restante = restante - :q",
                            "ConditionExpression": "restante >= :q",
                            "ExpressionAttributeValues": {":q": linha["quantidade"]},
                        }
                    }
                )
            else:  # sem limite agora; garante que ninguém criou um limite no meio do caminho
                operacoes.append(
                    {
                        "ConditionCheck": {
                            "Key": chave,
                            "ConditionExpression": "attribute_not_exists(PK)",
                        }
                    }
                )
        if cupom:
            operacoes.append(
                {
                    "Update": {
                        "Key": {"PK": f"CUPOM#{cupom_codigo}", "SK": "CUPOM"},
                        "UpdateExpression": "SET usados = usados + :um",
                        "ConditionExpression": "usados < limite AND valido_ate >= :hoje",
                        "ExpressionAttributeValues": {":um": 1, ":hoje": hoje},
                    }
                }
            )

        falhas = _transacao(operacoes)
        if falhas is None:
            return publico(novo), True
        if 0 in falhas:  # o mesmo pedido entrou por outra requisição ao mesmo tempo
            return criar_pedido(cliente, pedido, chave_idempotencia)
        if cupom and len(operacoes) - 1 in falhas:
            raise CupomInvalido(f"O cupom {cupom_codigo} acabou de atingir o limite de usos.")
        for n in sorted(falhas):
            linha = linhas[n - 1]
            if linha["id"] in estoque:  # a baixa falhou: não há unidades suficientes
                restante = estoque_do_dia(hoje).get(linha["id"], 0)
                raise Esgotado(
                    f"{linha['nome']} esgotou."
                    if restante == 0
                    else f"Só restam {restante} unidade(s) de {linha['nome']}."
                )
    raise Conflito("O estoque mudou durante o pedido. Tente de novo.")


def obter_pedido(pedido_id):
    """Item completo do pedido (com assinatura e chave do comprovante) ou None."""
    item = tabela().get_item(Key={"PK": f"PEDIDO#{pedido_id}", "SK": "PEDIDO"}).get("Item")
    return _sem_decimal(item) if item else None


def pedidos_do_dia(dia):
    resposta = tabela().query(
        IndexName="GSI1", KeyConditionExpression=Key("GSI1PK").eq(f"DIA#{dia}")
    )
    return [publico(i) for i in resposta["Items"]]


def pedidos_do_periodo(de, ate):
    """Pedidos de vários dias (até um ano): uma consulta ao índice por dia, em paralelo."""
    dias = [(de + timedelta(days=n)).isoformat() for n in range((ate - de).days + 1)]
    leitor = TypeDeserializer()

    def do_dia(dia):
        resposta = dynamo().query(
            TableName=config.TABELA,
            IndexName="GSI1",
            KeyConditionExpression="GSI1PK = :d",
            ExpressionAttributeValues={":d": {"S": f"DIA#{dia}"}},
        )
        return [
            publico({k: leitor.deserialize(v) for k, v in i.items()}) for i in resposta["Items"]
        ]

    with ThreadPoolExecutor(max_workers=16) as grupo:
        return [p for lista in grupo.map(do_dia, dias) for p in lista]


def mudar_status(pedido_id, novo, permitidos=None):
    """Aplica a máquina de estados. `permitidos` restringe de onde se parte (cliente cancelando).

    A troca é condicional ao status lido; cancelar devolve estoque e uso do cupom na mesma
    transação.
    """
    for _ in range(2):
        pedido = obter_pedido(pedido_id)
        if pedido is None:
            raise KeyError(pedido_id)
        atual = pedido["status"]
        if not regras.pode_mudar(atual, novo, pedido.get("tipo", "retirada")) or (
            permitidos and atual not in permitidos
        ):
            raise Conflito(f"Não dá para ir de {atual} para {novo}.")

        operacoes = [
            {
                "Update": {
                    "Key": {"PK": f"PEDIDO#{pedido_id}", "SK": "PEDIDO"},
                    "UpdateExpression": "SET #s = :novo, atualizado_em = :agora",
                    "ConditionExpression": "#s = :atual",
                    "ExpressionAttributeNames": {"#s": "status"},
                    "ExpressionAttributeValues": {
                        ":novo": novo,
                        ":atual": atual,
                        ":agora": _agora_iso(),
                    },
                }
            }
        ]
        if novo == CANCELADO:
            estoque = estoque_do_dia(pedido["dia"])
            quantidades = {i["id"]: i["quantidade"] for i in pedido["itens"]}
            for item_id in pedido.get("baixas", []):
                if item_id in estoque:  # se o gerente tirou o limite, não há o que devolver
                    operacoes.append(
                        {
                            "Update": {
                                "Key": {"PK": f"ESTOQUE#{pedido['dia']}", "SK": f"ITEM#{item_id}"},
                                "UpdateExpression": "SET restante = restante + :q",
                                "ConditionExpression": "attribute_exists(PK)",
                                "ExpressionAttributeValues": {":q": quantidades[item_id]},
                            }
                        }
                    )
            if pedido.get("cupom"):
                operacoes.append(
                    {
                        "Update": {
                            "Key": {"PK": f"CUPOM#{pedido['cupom']}", "SK": "CUPOM"},
                            "UpdateExpression": "SET usados = usados - :um",
                            "ExpressionAttributeValues": {":um": 1},
                        }
                    }
                )
        falhas = _transacao(operacoes)
        if falhas is None:
            return publico({**pedido, "status": novo})
        if 0 in falhas:
            raise Conflito("O pedido mudou de status agora há pouco. Atualize a tela.")
    raise Conflito("O estoque mudou durante o cancelamento. Tente de novo.")


def anexar_comprovante(pedido_id, chave):
    """Grava a chave do comprovante uma vez só. Devolve False se já havia comprovante."""
    try:
        tabela().update_item(
            Key={"PK": f"PEDIDO#{pedido_id}", "SK": "PEDIDO"},
            UpdateExpression="SET comprovante = :c",
            ConditionExpression="attribute_exists(PK) AND attribute_not_exists(comprovante)",
            ExpressionAttributeValues={":c": chave},
        )
        return True
    except ClientError as erro:
        if erro.response["Error"]["Code"] == "ConditionalCheckFailedException":
            return False
        raise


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
