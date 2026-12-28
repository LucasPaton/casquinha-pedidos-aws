"""Ambiente local sem conta na AWS, usando o servidor do moto como "AWS de mentira".

    moto_server -p 5000                      # terminal 1
    python scripts/local.py preparar         # cria tabela, filas e bucket; semeia o cardápio
    uvicorn app.api:app --reload             # terminal 2 (API em http://localhost:8000/docs)
    python scripts/local.py cozinha          # terminal 3 (consome a fila em laço)

As variáveis vêm de .env.example (copie para .env ou exporte no terminal).
"""

import json
import os
import sys
import time
from pathlib import Path
from types import SimpleNamespace

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

if not os.environ.get("AWS_ENDPOINT_URL"):
    sys.exit(
        "Defina AWS_ENDPOINT_URL (ex.: http://127.0.0.1:5000). Este script não fala com a AWS real."
    )

import boto3  # noqa: E402

from app import config, dados  # noqa: E402


def preparar():
    dynamodb = boto3.client("dynamodb")
    if config.TABELA not in dynamodb.list_tables()["TableNames"]:
        dynamodb.create_table(
            TableName=config.TABELA,
            KeySchema=[
                {"AttributeName": "PK", "KeyType": "HASH"},
                {"AttributeName": "SK", "KeyType": "RANGE"},
            ],
            AttributeDefinitions=[
                {"AttributeName": "PK", "AttributeType": "S"},
                {"AttributeName": "SK", "AttributeType": "S"},
            ],
            BillingMode="PAY_PER_REQUEST",
        )
    sqs = boto3.client("sqs")
    nome_fila = config.FILA_URL.rstrip("/").rsplit("/", 1)[-1]
    dlq = sqs.create_queue(QueueName=f"{nome_fila}-dlq")["QueueUrl"]
    dlq_arn = sqs.get_queue_attributes(QueueUrl=dlq, AttributeNames=["QueueArn"])["Attributes"][
        "QueueArn"
    ]
    redrive = json.dumps({"deadLetterTargetArn": dlq_arn, "maxReceiveCount": 3})
    sqs.create_queue(QueueName=nome_fila, Attributes={"RedrivePolicy": redrive})
    boto3.client("s3").create_bucket(Bucket=config.BUCKET)
    dados.semear_cardapio(json.loads((RAIZ / "app" / "cardapio.json").read_text("utf-8")))
    print("pronto: tabela, fila, DLQ e bucket criados; cardápio semeado")


def cozinha():
    from app.cozinha import handler

    contexto = SimpleNamespace(
        function_name="cozinha-local",
        memory_limit_in_mb=256,
        invoked_function_arn="arn:aws:lambda:local:000000000000:function:cozinha-local",
        aws_request_id="local",
    )
    sqs = dados.sqs()
    print("cozinha ouvindo a fila (Ctrl+C para sair)")
    while True:
        msgs = sqs.receive_message(QueueUrl=config.FILA_URL, MaxNumberOfMessages=10).get(
            "Messages", []
        )
        if not msgs:
            time.sleep(1)
            continue
        evento = {"Records": [{"messageId": m["MessageId"], "body": m["Body"]} for m in msgs]}
        falhas = {f["itemIdentifier"] for f in handler(evento, contexto)["batchItemFailures"]}
        for m in msgs:  # como o gatilho da Lambda: apaga só o que deu certo
            if m["MessageId"] not in falhas:
                sqs.delete_message(QueueUrl=config.FILA_URL, ReceiptHandle=m["ReceiptHandle"])


if __name__ == "__main__":
    comandos = {"preparar": preparar, "cozinha": cozinha}
    if len(sys.argv) != 2 or sys.argv[1] not in comandos:
        sys.exit(f"uso: python scripts/local.py [{'|'.join(comandos)}]")
    comandos[sys.argv[1]]()
