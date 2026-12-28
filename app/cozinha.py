"""Lambda "cozinha": consome a fila de pedidos novos.

Para cada mensagem: gera o comprovante HTML no S3 e anexa ao pedido. O preparo em si é
conduzido pela equipe no painel da cozinha (RECEBIDO -> EM_PREPARO -> PRONTO -> ENTREGUE).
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
    extras = ""
    if pedido.get("desconto_centavos"):
        extras += (
            f"<tr><td>Cupom {escape(pedido['cupom'])}</td>"
            f"<td>- {reais(pedido['desconto_centavos'])}</td></tr>"
        )
    if pedido.get("taxa_entrega_centavos"):
        extras += (
            f"<tr><td>Taxa de entrega</td><td>{reais(pedido['taxa_entrega_centavos'])}</td></tr>"
        )
    entrega = (
        f"Entrega em {escape(pedido['endereco'])}"
        if pedido.get("tipo") == "entrega"
        else "Retirada no balcão"
    )
    pagamento = pedido.get("pagamento") or {}
    forma = {"cartao": "Cartão", "pix": "Pix", "dinheiro": "Dinheiro"}.get(
        pagamento.get("forma"), "—"
    )
    if pagamento.get("final"):
        forma += f" {escape(pagamento['bandeira'])} final {escape(pagamento['final'])}"
    if pagamento.get("troco_para_centavos"):
        forma += f" (troco para {reais(pagamento['troco_para_centavos'])})"
    return f"""<!doctype html>
<html lang="pt-BR"><head><meta charset="utf-8"><title>Comprovante {pedido["id"][:8]}</title>
<style>body{{font-family:system-ui,sans-serif;max-width:420px;margin:2rem auto;color:#0b2a3c}}
h1{{color:#f2711c}}td{{padding:4px 0}}td+td{{text-align:right}}table{{width:100%}}
tfoot td{{border-top:1px solid #ccc;font-weight:700}}</style></head>
<body><h1>Casquinha</h1><p>Pedido <b>{pedido["id"][:8]}</b> · {pedido["criado_em"]}</p>
<p>{escape(pedido.get("nome") or "")} · {entrega}</p>
<table><tbody>{linhas}{extras}</tbody>
<tfoot><tr><td>Total</td><td>{reais(pedido["total_centavos"])}</td></tr></tfoot></table>
<p>Pagamento: {forma} · demonstração, nada foi cobrado.</p>
<p>Pedido fictício de demonstração.</p></body></html>
"""


@tracer.capture_method
def processar(pedido_id):
    """Gera o comprovante. Devolve 'comprovante' ou 'ignorado' (entrega repetida/cancelado)."""
    pedido = dados.obter_pedido(pedido_id)
    if pedido is None:
        raise PedidoNaoEncontrado(pedido_id)
    if pedido.get("comprovante") or pedido["status"] == dados.CANCELADO:
        return "ignorado"

    chave = dados.salvar_comprovante(pedido_id, gerar_comprovante(pedido))
    if not dados.anexar_comprovante(pedido_id, chave):
        return "ignorado"  # outra entrega da mesma mensagem chegou primeiro (mesmo arquivo)
    metrics.add_metric(name="Comprovantes", unit=MetricUnit.Count, value=1)
    return "comprovante"


@logger.inject_lambda_context
@tracer.capture_lambda_handler
@metrics.log_metrics
def handler(event, context):
    falhas = []
    for registro in event["Records"]:
        try:
            pedido_id = json.loads(registro["body"])["pedido_id"]
            resultado = processar(pedido_id)
            logger.info("mensagem tratada", extra={"pedido_id": pedido_id, "resultado": resultado})
        except Exception:
            logger.exception("falha ao processar", extra={"message_id": registro["messageId"]})
            metrics.add_metric(name="FalhasCozinha", unit=MetricUnit.Count, value=1)
            falhas.append({"itemIdentifier": registro["messageId"]})
    return {"batchItemFailures": falhas}
