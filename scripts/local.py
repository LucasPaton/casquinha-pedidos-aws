"""Ambiente local sem conta na AWS, usando o servidor do moto como "AWS de mentira".

    python scripts/local.py aws              # terminal 1: AWS simulada em :5000
    python scripts/local.py preparar         # cria tabela, filas e bucket; semeia cardápio e cupons
    uvicorn app.api:app --reload             # terminal 2 (API em http://localhost:8000/docs)
    python scripts/local.py cozinha          # terminal 3 (consome a fila em laço)

As variáveis vêm de .env.example (copie para .env ou exporte no terminal).

O comando `aws` sobe o servidor do moto atendendo uma requisição por vez. O `moto_server` padrão
atende em paralelo, mas o moto não aplica transações de forma atômica entre threads; o DynamoDB
de verdade aplica. Em série, o teste de carga (scripts/carga.py) mede a regra da aplicação.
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
        dynamodb.create_table(TableName=config.TABELA, **dados.ESQUEMA_TABELA)
    sqs = boto3.client("sqs")
    nome_fila = config.FILA_URL.rstrip("/").rsplit("/", 1)[-1]
    dlq = sqs.create_queue(QueueName=f"{nome_fila}-dlq")["QueueUrl"]
    dlq_arn = sqs.get_queue_attributes(QueueUrl=dlq, AttributeNames=["QueueArn"])["Attributes"][
        "QueueArn"
    ]
    redrive = json.dumps({"deadLetterTargetArn": dlq_arn, "maxReceiveCount": 3})
    sqs.create_queue(QueueName=nome_fila, Attributes={"RedrivePolicy": redrive})
    boto3.client("s3").create_bucket(Bucket=config.BUCKET)
    dados.semear(
        json.loads((RAIZ / "app" / "cardapio.json").read_text("utf-8")),
        json.loads((RAIZ / "app" / "cupons.json").read_text("utf-8")),
    )
    print("pronto: tabela, fila, DLQ e bucket criados; cardápio e cupons semeados")


def aws():
    from moto.server import DomainDispatcherApplication, create_backend_app
    from werkzeug.serving import run_simple

    porta = int(os.environ["AWS_ENDPOINT_URL"].rsplit(":", 1)[-1])
    run_simple("127.0.0.1", porta, DomainDispatcherApplication(create_backend_app), threaded=False)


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
    comandos = {"aws": aws, "preparar": preparar, "cozinha": cozinha}
    if len(sys.argv) != 2 or sys.argv[1] not in comandos:
        sys.exit(f"uso: python scripts/local.py [{'|'.join(comandos)}]")
    comandos[sys.argv[1]]()
