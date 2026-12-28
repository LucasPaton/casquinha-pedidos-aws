"""Lambda da cozinha: comprovante, entregas repetidas, falha parcial em lote e DLQ."""

import json

import boto3

from app import cozinha, dados
from tests.conftest import contexto_lambda, evento_sqs, mensagens

PEDIDO = {
    "itens": [("camarao-alho", 1), ("suco-caju", 2)],
    "tipo": "entrega",
    "nome": "Marina",
    "endereco": "Av. Dante Michelini, 500, Jardim Camburi",
    "observacao": None,
    "cupom": "BEMVINDO10",
    "pagamento": {"forma": "cartao", "bandeira": "visa", "final": "4242"},
}


def pedido_recebido(sub="ana", chave="chave-0001"):
    pedido, _ = dados.criar_pedido(sub, PEDIDO, chave)
    return pedido["id"]


def test_gera_comprovante_com_desconto_e_taxa(aws):
    pedido_id = pedido_recebido()
    assert cozinha.processar(pedido_id) == "comprovante"

    pedido = dados.obter_pedido(pedido_id)
    assert pedido["status"] == "RECEBIDO"  # quem avança o status é a equipe, no painel
    html = boto3.client("s3").get_object(Bucket=dados.config.BUCKET, Key=pedido["comprovante"])
    texto = html["Body"].read().decode()
    assert "Camarão no alho e óleo" in texto
    assert "Cupom BEMVINDO10" in texto and "- R$ 7,47" in texto  # 10% de 74,70
    assert "Taxa de entrega" in texto
    assert "R$ 75,23" in texto  # 74,70 - 7,47 + 8,00
    assert "Cartão visa final 4242" in texto


def test_entrega_repetida_e_ignorada(aws):
    pedido_id = pedido_recebido()
    cozinha.processar(pedido_id)
    assert cozinha.processar(pedido_id) == "ignorado"


def test_pedido_cancelado_nao_gera_comprovante(aws):
    pedido_id = pedido_recebido()
    dados.mudar_status(pedido_id, dados.CANCELADO)
    assert cozinha.processar(pedido_id) == "ignorado"
    assert "comprovante" not in dados.obter_pedido(pedido_id)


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
    assert "comprovante" in dados.obter_pedido(bom)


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
        "criado_em": "2026-12-28T12:00:00-03:00",
        "total_centavos": 100,
        "nome": "<b>x</b>",
        "tipo": "entrega",
        "endereco": "<img src=x onerror=alert(1)>",
        "itens": [{"nome": "<script>x</script>", "quantidade": 1, "preco_centavos": 100}],
    }
    html = cozinha.gerar_comprovante(pedido)
    assert "<script>" not in html and "&lt;script&gt;" in html
    assert "<img" not in html and "<b>x" not in html
