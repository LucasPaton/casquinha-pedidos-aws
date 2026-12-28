"""Lambda da cozinha: preparo, entregas repetidas, falha parcial em lote e DLQ."""

import json

import boto3

from app import cozinha, dados
from tests.conftest import contexto_lambda, evento_sqs, mensagens


def pedido_recebido(sub="ana", chave="chave-0001"):
    pedido, _ = dados.criar_pedido(sub, [("camarao-alho", 1), ("suco-caju", 2)], chave)
    return pedido["id"]


def test_prepara_ate_pronto_e_grava_comprovante(aws):
    pedido_id = pedido_recebido()
    assert cozinha.preparar(pedido_id) == "pronto"

    pedido = dados.obter_pedido(pedido_id)
    assert pedido["status"] == "PRONTO"
    html = boto3.client("s3").get_object(Bucket=dados.config.BUCKET, Key=pedido["comprovante"])
    texto = html["Body"].read().decode()
    assert "Camarão no alho e óleo" in texto
    assert "R$ 74,70" in texto  # 54,90 + 2 x 9,90


def test_entrega_repetida_e_ignorada(aws):
    pedido_id = pedido_recebido()
    cozinha.preparar(pedido_id)
    assert cozinha.preparar(pedido_id) == "ignorado"


def test_retoma_pedido_que_parou_em_preparo(aws):
    pedido_id = pedido_recebido()
    dados.mudar_status(pedido_id, dados.EM_PREPARO)
    assert cozinha.preparar(pedido_id) == "pronto"


def test_pedido_cancelado_nao_e_preparado(aws):
    pedido_id = pedido_recebido()
    dados.mudar_status(pedido_id, dados.CANCELADO)
    assert cozinha.preparar(pedido_id) == "ignorado"
    assert dados.obter_pedido(pedido_id)["status"] == "CANCELADO"


def test_falha_parcial_devolve_so_a_mensagem_ruim(aws):
    bom = pedido_recebido()
    evento = {
        "Records": [
            {"messageId": "m-bom", "body": json.dumps({"pedido_id": bom})},
            {"messageId": "m-sumiu", "body": json.dumps({"pedido_id": "nao-existe"})},
            {"messageId": "m-torto", "body": "isso não é json"},
        ]
    }
    resposta = cozinha.handler(evento, contexto_lambda())
    assert resposta == {
        "batchItemFailures": [{"itemIdentifier": "m-sumiu"}, {"itemIdentifier": "m-torto"}]
    }
    assert dados.obter_pedido(bom)["status"] == "PRONTO"


def test_mensagem_que_falha_3_vezes_vai_para_a_dlq(aws):
    """Imita o gatilho SQS da Lambda: o que volta em batchItemFailures não é apagado."""
    aws.sqs.send_message(QueueUrl=aws.fila, MessageBody=json.dumps({"pedido_id": "nao-existe"}))

    for _ in range(3):
        msgs = mensagens(aws)
        assert len(msgs) == 1
        falhas = cozinha.handler(evento_sqs(msgs), contexto_lambda())["batchItemFailures"]
        assert falhas == [{"itemIdentifier": msgs[0]["MessageId"]}]

    assert mensagens(aws) == []  # 4ª leitura: o SQS já moveu para a DLQ
    assert len(mensagens(aws, aws.dlq)) == 1


def test_comprovante_escapa_html():
    pedido = {
        "id": "abc12345",
        "criado_em": "2026-12-28T12:00:00+00:00",
        "total_centavos": 100,
        "itens": [{"nome": "<script>x</script>", "quantidade": 1, "preco_centavos": 100}],
    }
    html = cozinha.gerar_comprovante(pedido)
    assert "<script>" not in html and "&lt;script&gt;" in html
