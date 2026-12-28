"""Integração de ponta a ponta com a AWS simulada, passando pelos handlers das duas Lambdas.

Aqui a API roda no modo "jwt", como na AWS: a identidade vem dos claims que o autorizador JWT
do API Gateway coloca no evento, e o cabeçalho X-Usuario é ignorado.
"""

import json
from urllib.parse import urlparse

import boto3
import pytest

from app import api, config, cozinha
from tests.conftest import CARDAPIO, contexto_lambda, evento_sqs, mensagens, pedido


@pytest.fixture(autouse=True)
def modo_jwt(monkeypatch):
    monkeypatch.setattr(config, "AUTH_MODO", "jwt")


def evento_http(metodo, caminho, claims=None, corpo=None, cabecalhos=None):
    """Evento do API Gateway HTTP API (payload 2.0), como a Lambda recebe."""
    contexto = {
        "http": {
            "method": metodo,
            "path": caminho,
            "sourceIp": "203.0.113.10",
            "protocol": "HTTP/1.1",
        },
        "requestId": "req-1",
        "stage": "$default",
    }
    if claims is not None:
        contexto["authorizer"] = {"jwt": {"claims": claims, "scopes": None}}
    return {
        "version": "2.0",
        "routeKey": f"{metodo} {caminho}",
        "rawPath": caminho,
        "rawQueryString": "",
        "headers": {"content-type": "application/json", **(cabecalhos or {})},
        "requestContext": contexto,
        "body": json.dumps(corpo) if corpo is not None else None,
        "isBase64Encoded": False,
    }


def chamar(*args, **kwargs):
    resposta = api.handler(evento_http(*args, **kwargs), contexto_lambda())
    return resposta["statusCode"], json.loads(resposta["body"])


ANA = {"sub": "ana-sub", "cognito:groups": "[cliente]"}
CHEF = {"sub": "chef-sub", "cognito:groups": "[cozinha]"}


def test_pedido_do_inicio_ao_comprovante(aws):
    status, cardapio = chamar("GET", "/cardapio")
    assert status == 200 and len(cardapio) == len(CARDAPIO)

    corpo = pedido(("isca-peixe", 1))
    status, criado = chamar("POST", "/pedidos", ANA, corpo, {"idempotency-key": "fluxo-0001"})
    assert status == 202 and criado["status"] == "RECEBIDO"

    resposta = cozinha.handler(evento_sqs(mensagens(aws)), contexto_lambda())
    assert resposta == {"batchItemFailures": []}

    for novo in ("EM_PREPARO", "PRONTO"):
        status, _ = chamar("PATCH", f"/pedidos/{criado['id']}/status", CHEF, {"status": novo})
        assert status == 200

    status, atual = chamar("GET", f"/pedidos/{criado['id']}", ANA)
    assert status == 200 and atual["status"] == "PRONTO" and atual["tem_comprovante"]

    status, link = chamar("GET", f"/pedidos/{criado['id']}/comprovante", ANA)
    assert status == 200
    url = urlparse(link["url"])
    assert "X-Amz-Signature" in url.query  # URL pré-assinada, temporária
    chave = f"comprovantes/{criado['id']}.html"
    assert url.path.endswith(chave)
    objeto = boto3.client("s3").get_object(Bucket=config.BUCKET, Key=chave)
    assert "Isca de peixe" in objeto["Body"].read().decode()

    status, _ = chamar("PATCH", f"/pedidos/{criado['id']}/status", ANA, {"status": "ENTREGUE"})
    assert status == 403
    status, entregue = chamar(
        "PATCH", f"/pedidos/{criado['id']}/status", CHEF, {"status": "ENTREGUE"}
    )
    assert status == 200 and entregue["status"] == "ENTREGUE"


def test_sem_claims_nao_entra_mesmo_com_cabecalho_local(aws):
    corpo = pedido(("moqueca-peixe", 1))
    cabecalhos = {"idempotency-key": "fluxo-0002", "x-usuario": "intruso", "x-grupos": "cozinha"}
    status, _ = chamar("POST", "/pedidos", None, corpo, cabecalhos)
    assert status == 401


def test_grupos_em_lista_tambem_funcionam(aws):
    corpo = pedido(("moqueca-peixe", 1))
    _, criado = chamar("POST", "/pedidos", ANA, corpo, {"idempotency-key": "fluxo-0003"})
    chef_lista = {"sub": "chef-sub", "cognito:groups": ["cozinha"]}
    status, _ = chamar("GET", f"/pedidos/{criado['id']}", chef_lista)
    assert status == 200


def test_rotas_do_gerente_exigem_o_grupo_no_token(aws):
    gerente = {"sub": "gerente-sub", "cognito:groups": "[gerente]"}
    status, _ = chamar("PUT", "/gerente/estoque/moqueca-peixe", CHEF, {"quantidade": 0})
    assert status == 403
    status, corpo = chamar("PUT", "/gerente/estoque/moqueca-peixe", gerente, {"quantidade": 0})
    assert status == 200 and corpo == {"id": "moqueca-peixe", "restante": 0}
