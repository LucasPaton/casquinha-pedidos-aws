"""Lambda "cozinha": consome a fila de pedidos.

Para cada mensagem: RECEBIDO -> EM_PREPARO -> gera o comprovante HTML no S3 -> PRONTO.
Uma mensagem que falha volta para a fila sozinha (falha parcial em lote, `batchItemFailures`);
as outras do mesmo lote não são reprocessadas. Depois de 3 entregas o SQS manda para a DLQ.
"""

import json
from html import escape

from aws_lambda_powertools.metrics import MetricUnit

from app import dados
from app.config import logger, metrics, tracer


class PedidoNaoEncontrado(Exception):
    pass


def reais(centavos):
    return f"R$ {centavos // 100},{centavos % 100:02d}"


def gerar_comprovante(pedido):
    linhas = "".join(
        f"<tr><td>{i['quantidade']}x {escape(i['nome'])}</td>"
        f"<td>{reais(i['quantidade'] * i['preco_centavos'])}</td></tr>"
        for i in pedido["itens"]
    )
    return f"""<!doctype html>
<html lang="pt-BR"><head><meta charset="utf-8"><title>Comprovante {pedido["id"][:8]}</title>
<style>body{{font-family:system-ui,sans-serif;max-width:420px;margin:2rem auto;color:#0b2a3c}}
h1{{color:#f2711c}}td{{padding:4px 0}}td+td{{text-align:right}}table{{width:100%}}
tfoot td{{border-top:1px solid #ccc;font-weight:700}}</style></head>
<body><h1>Casquinha</h1><p>Pedido <b>{pedido["id"][:8]}</b> · {pedido["criado_em"]}</p>
<table><tbody>{linhas}</tbody>
<tfoot><tr><td>Total</td><td>{reais(pedido["total_centavos"])}</td></tr></tfoot></table>
<p>Pedido fictício de demonstração.</p></body></html>
"""


@tracer.capture_method
def preparar(pedido_id):
    """Leva o pedido até PRONTO. Devolve 'pronto' ou 'ignorado' (entrega repetida)."""
    pedido = dados.obter_pedido(pedido_id)
    if pedido is None:
        raise PedidoNaoEncontrado(pedido_id)

    if pedido["status"] == dados.RECEBIDO:
        try:
            dados.mudar_status(pedido_id, dados.EM_PREPARO, de=(dados.RECEBIDO,))
        except dados.Conflito:
            return "ignorado"  # outra entrega da mesma mensagem chegou primeiro
    elif pedido["status"] != dados.EM_PREPARO:
        return "ignorado"  # já PRONTO, ENTREGUE ou CANCELADO
    # EM_PREPARO aqui = tentativa anterior caiu no meio; retoma de onde parou.

    chave = dados.salvar_comprovante(pedido_id, gerar_comprovante(pedido))
    dados.mudar_status(pedido_id, dados.PRONTO, de=(dados.EM_PREPARO,), comprovante=chave)
    metrics.add_metric(name="PedidosProntos", unit=MetricUnit.Count, value=1)
    return "pronto"


@logger.inject_lambda_context
@tracer.capture_lambda_handler
@metrics.log_metrics
def handler(event, context):
    falhas = []
    for registro in event["Records"]:
        try:
            pedido_id = json.loads(registro["body"])["pedido_id"]
            resultado = preparar(pedido_id)
            logger.info("mensagem tratada", extra={"pedido_id": pedido_id, "resultado": resultado})
        except Exception:
            logger.exception("falha ao preparar", extra={"message_id": registro["messageId"]})
            metrics.add_metric(name="FalhasCozinha", unit=MetricUnit.Count, value=1)
            falhas.append({"itemIdentifier": registro["messageId"]})
    return {"batchItemFailures": falhas}
