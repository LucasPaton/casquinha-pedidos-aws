"""AWS simulada com o moto: tabela, fila com DLQ e bucket criados do zero a cada teste."""

import json
import os
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from zoneinfo import ZoneInfo

# Antes de importar o app: nada de credencial real, nada de X-Ray, região fixa.
os.environ.update(
    AWS_ACCESS_KEY_ID="teste",
    AWS_SECRET_ACCESS_KEY="teste",
    AWS_DEFAULT_REGION="us-east-1",
    TABELA="casquinha-teste",
    BUCKET="casquinha-comprovantes-teste",
    FILA_URL="https://sqs.us-east-1.amazonaws.com/123456789012/casquinha-pedidos",
    AUTH_MODO="local",
    POWERTOOLS_SERVICE_NAME="casquinha",
    POWERTOOLS_METRICS_NAMESPACE="Casquinha",
    POWERTOOLS_TRACE_DISABLED="true",
)
os.environ.pop("AWS_ENDPOINT_URL", None)
os.environ.pop("AWS_PROFILE", None)

import boto3  # noqa: E402
import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from moto import mock_aws  # noqa: E402

from app import dados, regras  # noqa: E402
from app.api import app  # noqa: E402

RAIZ = Path(__file__).parent.parent
CARDAPIO = json.loads((RAIZ / "app" / "cardapio.json").read_text("utf-8"))
CUPONS = json.loads((RAIZ / "app" / "cupons.json").read_text("utf-8"))
FUSO = ZoneInfo("America/Sao_Paulo")
# Quarta-feira, meio-dia em Vitória: loja aberta.
MEIO_DIA = datetime(2026, 12, 30, 12, 0, tzinfo=FUSO)


@pytest.fixture(autouse=True)
def relogio(monkeypatch):
    """Relógio fixo em todos os testes. Use relogio.ajustar(datetime) para mudar."""

    class Relogio:
        momento = MEIO_DIA

        def ajustar(self, momento):
            self.momento = momento

    r = Relogio()
    monkeypatch.setattr(regras, "agora", lambda: r.momento)
    return r


@pytest.fixture
def aws():
    with mock_aws():
        for funcao in (dados.tabela, dados.sqs, dados.s3):
            funcao.cache_clear()
        boto3.client("dynamodb").create_table(
            TableName=os.environ["TABELA"], **dados.ESQUEMA_TABELA
        )
        sqs = boto3.client("sqs")
        dlq = sqs.create_queue(QueueName="casquinha-pedidos-dlq")["QueueUrl"]
        dlq_arn = sqs.get_queue_attributes(QueueUrl=dlq, AttributeNames=["QueueArn"])["Attributes"][
            "QueueArn"
        ]
        sqs.create_queue(
            QueueName="casquinha-pedidos",
            Attributes={
                "VisibilityTimeout": "0",
                "RedrivePolicy": json.dumps({"deadLetterTargetArn": dlq_arn, "maxReceiveCount": 3}),
            },
        )
        boto3.client("s3").create_bucket(Bucket=os.environ["BUCKET"])
        dados.semear(CARDAPIO, CUPONS)
        yield SimpleNamespace(sqs=sqs, fila=os.environ["FILA_URL"], dlq=dlq)


@pytest.fixture
def cliente(aws):
    return TestClient(app)


def pedido(*itens, tipo="retirada", cupom=None, endereco=None, pagamento=None):
    """Corpo de POST /pedidos. itens = ("item_id", quantidade), ..."""
    corpo = {
        "itens": [{"item_id": i, "quantidade": q} for i, q in itens],
        "tipo": tipo,
        "nome": "Marina",
        "pagamento": pagamento or {"forma": "pix"},
    }
    if cupom:
        corpo["cupom"] = cupom
    if endereco:
        corpo["endereco"] = endereco
    return corpo


def quem(sub, *grupos):
    """Cabeçalhos do modo local de autenticação."""
    return {"X-Usuario": sub, "X-Grupos": ",".join(grupos)}


def contexto_lambda():
    return SimpleNamespace(
        function_name="casquinha-teste",
        memory_limit_in_mb=256,
        invoked_function_arn="arn:aws:lambda:us-east-1:123456789012:function:casquinha-teste",
        aws_request_id="req-teste",
    )


def mensagens(aws, fila=None):
    resposta = aws.sqs.receive_message(QueueUrl=fila or aws.fila, MaxNumberOfMessages=10)
    return resposta.get("Messages", [])


def evento_sqs(msgs):
    return {"Records": [{"messageId": m["MessageId"], "body": m["Body"]} for m in msgs]}
