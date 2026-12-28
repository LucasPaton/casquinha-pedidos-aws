"""Lambda "api": FastAPI atrás do API Gateway (HTTP API), adaptada pelo Mangum."""

from typing import Annotated, Literal

from aws_lambda_powertools.metrics import MetricUnit
from fastapi import Depends, FastAPI, Header, HTTPException
from mangum import Mangum
from pydantic import BaseModel, Field

from app import config, dados
from app.auth import Usuario, somente_cozinha, usuario_atual
from app.config import logger, metrics, tracer

app = FastAPI(
    title="Casquinha · pedidos",
    description="Pedidos de uma lanchonete de frutos do mar, serverless na AWS.",
    version="0.1.0",
)


class ItemPedido(BaseModel):
    item_id: str = Field(min_length=1, max_length=60, examples=["casquinha-siri"])
    quantidade: int = Field(ge=1, le=20)


class NovoPedido(BaseModel):
    itens: list[ItemPedido] = Field(min_length=1, max_length=20)


class NovoStatus(BaseModel):
    status: Literal["EM_PREPARO", "PRONTO", "ENTREGUE", "CANCELADO"]


def _pedido_visivel(pedido_id, usuario):
    """O dono ou a cozinha veem o pedido. Para os outros ele "não existe" (404, não 403)."""
    pedido = dados.obter_pedido(pedido_id)
    if pedido is None or (pedido["cliente"] != usuario.sub and not usuario.cozinha):
        raise HTTPException(404, "Pedido não encontrado.")
    return pedido


@app.get("/cardapio", summary="Cardápio (público)")
def cardapio():
    return dados.listar_cardapio()


@app.post("/pedidos", status_code=202, summary="Cria um pedido (cliente logado)")
def criar_pedido(
    corpo: NovoPedido,
    usuario: Annotated[Usuario, Depends(usuario_atual)],
    idempotency_key: Annotated[str, Header(min_length=8, max_length=100)],
):
    itens = [(i.item_id, i.quantidade) for i in corpo.itens]
    try:
        pedido, novo = dados.criar_pedido(usuario.sub, itens, idempotency_key)
    except dados.ItemInexistente as erro:
        raise HTTPException(422, f"Item fora do cardápio: {erro}") from erro
    except dados.ChaveReutilizada as erro:
        raise HTTPException(
            422, "Essa Idempotency-Key já foi usada com outro pedido. Gere uma chave nova."
        ) from erro

    # Pedido novo vai para a fila. Numa repetição ainda RECEBIDO, publica de novo: cobre o caso
    # de a primeira publicação ter falhado; a cozinha ignora entregas repetidas.
    if novo or pedido["status"] == dados.RECEBIDO:
        try:
            dados.publicar(pedido["id"])
        except Exception as erro:
            logger.exception("falha ao publicar na fila", extra={"pedido_id": pedido["id"]})
            raise HTTPException(
                503, "Pedido gravado, mas a fila não respondeu. Repita com a mesma Idempotency-Key."
            ) from erro
    if novo:
        metrics.add_metric(name="PedidosCriados", unit=MetricUnit.Count, value=1)
        logger.info("pedido criado", extra={"pedido_id": pedido["id"]})
    return pedido


@app.get("/pedidos/{pedido_id}", summary="Consulta um pedido (dono ou cozinha)")
def consultar_pedido(pedido_id: str, usuario: Annotated[Usuario, Depends(usuario_atual)]):
    return dados.publico(_pedido_visivel(pedido_id, usuario))


@app.get("/pedidos/{pedido_id}/comprovante", summary="Link temporário do comprovante")
def comprovante(pedido_id: str, usuario: Annotated[Usuario, Depends(usuario_atual)]):
    chave = _pedido_visivel(pedido_id, usuario).get("comprovante")
    if not chave:
        raise HTTPException(409, "O comprovante sai quando o pedido fica PRONTO.")
    return {"url": dados.url_comprovante(chave), "expira_em_segundos": config.URL_EXPIRA_SEGUNDOS}


@app.patch("/pedidos/{pedido_id}/status", summary="Muda o status (só a cozinha)")
def mudar_status(
    pedido_id: str, corpo: NovoStatus, _: Annotated[Usuario, Depends(somente_cozinha)]
):
    if dados.obter_pedido(pedido_id) is None:
        raise HTTPException(404, "Pedido não encontrado.")
    abertos = (dados.RECEBIDO, dados.EM_PREPARO, dados.PRONTO)
    try:
        return dados.mudar_status(pedido_id, corpo.status, de=abertos)
    except dados.Conflito as erro:
        raise HTTPException(409, "Pedido já encerrado (ENTREGUE ou CANCELADO).") from erro


_mangum = Mangum(app, lifespan="off")


@logger.inject_lambda_context
@tracer.capture_lambda_handler
@metrics.log_metrics
def handler(event, context):
    return _mangum(event, context)
