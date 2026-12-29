"""Lambda "api": FastAPI atrás do API Gateway (HTTP API), adaptada pelo Mangum."""

from datetime import date
from typing import Annotated, Literal

from aws_lambda_powertools.metrics import MetricUnit
from fastapi import Depends, FastAPI, Header, HTTPException
from mangum import Mangum
from pydantic import BaseModel, ConfigDict, Field, model_validator

from app import config, dados, regras
from app.auth import Usuario, somente_cozinha, somente_gerente, usuario_atual
from app.config import logger, metrics, tracer

app = FastAPI(
    title="Casquinha · pedidos",
    description="Restaurante de frutos do mar em Vitória (ES), serverless na AWS.",
    version="0.2.0",
)


class ItemPedido(BaseModel):
    item_id: str = Field(min_length=1, max_length=60, examples=["casquinha-siri"])
    quantidade: int = Field(ge=1, le=20)


class Pagamento(BaseModel):
    """Só a forma de pagamento. Número, validade e CVV do cartão nunca chegam aqui.

    O pagamento é de demonstração: o site valida o cartão de teste no navegador e manda apenas a
    bandeira e os 4 últimos dígitos. Campo extra (como "numero" ou "cvv") é recusado com 422.
    """

    model_config = ConfigDict(extra="forbid")

    forma: Literal["cartao", "pix", "dinheiro"]
    bandeira: Literal["visa", "mastercard", "elo", "amex", "outra"] | None = None
    final: str | None = Field(default=None, pattern=r"^\d{4}$", examples=["4242"])
    troco_para_centavos: int | None = Field(default=None, ge=0, le=100_000)

    @model_validator(mode="after")
    def campos_da_forma(self):
        if self.forma == "cartao" and not (self.bandeira and self.final):
            raise ValueError("No cartão, informe a bandeira e os 4 últimos dígitos.")
        if self.forma != "cartao" and (self.bandeira or self.final):
            raise ValueError("Bandeira e final só valem para cartão.")
        if self.forma != "dinheiro" and self.troco_para_centavos is not None:
            raise ValueError("Troco só vale para pagamento em dinheiro.")
        return self


class NovoPedido(BaseModel):
    """Repare: não há preço aqui. Valores saem do cardápio, no servidor."""

    itens: list[ItemPedido] = Field(min_length=1, max_length=20)
    tipo: Literal["retirada", "entrega"] = "retirada"
    nome: str = Field(min_length=2, max_length=60, examples=["Marina"])
    endereco: str | None = Field(default=None, max_length=200)
    observacao: str | None = Field(default=None, max_length=200)
    cupom: str | None = Field(default=None, max_length=30)
    pagamento: Pagamento

    @model_validator(mode="after")
    def endereco_na_entrega(self):
        if self.tipo == "entrega" and len((self.endereco or "").strip()) < 10:
            raise ValueError("Para entrega, informe o endereço completo.")
        if self.tipo == "retirada":
            self.endereco = None
        return self


class NovoStatus(BaseModel):
    status: Literal["EM_PREPARO", "PRONTO", "SAIU_PARA_ENTREGA", "ENTREGUE", "CANCELADO"]


class Estoque(BaseModel):
    quantidade: int = Field(ge=0, le=999)


def _pedido_visivel(pedido_id, usuario):
    """O dono ou a cozinha veem o pedido. Para os outros ele "não existe" (404, não 403)."""
    pedido = dados.obter_pedido(pedido_id)
    if pedido is None or (pedido["cliente"] != usuario.sub and not usuario.cozinha):
        raise HTTPException(404, "Pedido não encontrado.")
    return pedido


def _mudar_status(pedido_id, novo, permitidos=None, mensagem_conflito=None):
    try:
        pedido = dados.mudar_status(pedido_id, novo, permitidos)
    except KeyError as erro:
        raise HTTPException(404, "Pedido não encontrado.") from erro
    except dados.Conflito as erro:
        raise HTTPException(409, mensagem_conflito or str(erro)) from erro
    if novo == regras.CANCELADO:
        metrics.add_metric(name="PedidosCancelados", unit=MetricUnit.Count, value=1)
    return pedido


@app.get("/loja", summary="Horário, pedido mínimo da entrega e taxa de entrega (público)")
def loja():
    return {
        "aberto": regras.aberto(regras.agora()),
        "horario": regras.descricao_horario(),
        "pedido_minimo_centavos": config.PEDIDO_MINIMO_CENTAVOS,
        "taxa_entrega_centavos": config.TAXA_ENTREGA_CENTAVOS,
        "previsao_minutos": regras.previsao_minutos(),
    }


@app.get("/cardapio", summary="Cardápio com o estoque do dia (público)")
def cardapio():
    return dados.listar_cardapio()


@app.post("/pedidos", status_code=202, summary="Cria um pedido (cliente logado)")
def criar_pedido(
    corpo: NovoPedido,
    usuario: Annotated[Usuario, Depends(usuario_atual)],
    idempotency_key: Annotated[str, Header(min_length=8, max_length=100)],
):
    pedido_in = corpo.model_dump(exclude={"itens"})
    pedido_in["pagamento"] = corpo.pagamento.model_dump(exclude_none=True)
    pedido_in["itens"] = [(i.item_id, i.quantidade) for i in corpo.itens]
    try:
        pedido, novo = dados.criar_pedido(usuario.sub, pedido_in, idempotency_key)
    except (dados.LojaFechada, dados.Esgotado, dados.Conflito) as erro:
        raise HTTPException(409, str(erro)) from erro
    except dados.Recusado as erro:
        raise HTTPException(422, str(erro)) from erro

    # Pedido novo vai para a fila. Numa repetição sem comprovante, publica de novo: cobre o caso
    # de a primeira publicação ter falhado; a Lambda da cozinha ignora entregas repetidas.
    if novo or not pedido["tem_comprovante"]:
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


@app.post("/pedidos/{pedido_id}/cancelar", summary="Cliente cancela antes do preparo")
def cancelar(pedido_id: str, usuario: Annotated[Usuario, Depends(usuario_atual)]):
    _pedido_visivel(pedido_id, usuario)
    return _mudar_status(
        pedido_id,
        regras.CANCELADO,
        regras.CLIENTE_CANCELA_EM,
        "A cozinha já começou a preparar, então não dá mais para cancelar pelo site.",
    )


@app.get("/pedidos/{pedido_id}/comprovante", summary="Link temporário do comprovante")
def comprovante(pedido_id: str, usuario: Annotated[Usuario, Depends(usuario_atual)]):
    chave = _pedido_visivel(pedido_id, usuario).get("comprovante")
    if not chave:
        raise HTTPException(409, "O comprovante ainda está sendo gerado. Tente em instantes.")
    return {"url": dados.url_comprovante(chave), "expira_em_segundos": config.URL_EXPIRA_SEGUNDOS}


@app.patch("/pedidos/{pedido_id}/status", summary="Avança o status (cozinha)")
def mudar_status(
    pedido_id: str, corpo: NovoStatus, _: Annotated[Usuario, Depends(somente_cozinha)]
):
    return _mudar_status(pedido_id, corpo.status)


@app.get("/cozinha/pedidos", summary="Pedidos do dia (cozinha)")
def fila_cozinha(_: Annotated[Usuario, Depends(somente_cozinha)]):
    return dados.pedidos_do_dia(regras.dia(regras.agora()))


@app.put("/gerente/estoque/{item_id}", summary="Define o estoque do dia; 0 = esgotado (gerente)")
def definir_estoque(item_id: str, corpo: Estoque, _: Annotated[Usuario, Depends(somente_gerente)]):
    if not dados.item_existe(item_id):
        raise HTTPException(404, "Item fora do cardápio.")
    dados.definir_estoque(item_id, corpo.quantidade)
    return {"id": item_id, "restante": corpo.quantidade}


@app.delete("/gerente/estoque/{item_id}", summary="Tira o limite do dia (gerente)")
def liberar_estoque(item_id: str, _: Annotated[Usuario, Depends(somente_gerente)]):
    if not dados.item_existe(item_id):
        raise HTTPException(404, "Item fora do cardápio.")
    dados.definir_estoque(item_id, None)
    return {"id": item_id, "restante": None}


@app.get("/gerente/relatorio", summary="Fechamento de um dia ou de um período (gerente)")
def relatorio(
    _: Annotated[Usuario, Depends(somente_gerente)],
    dia: date | None = None,
    ate: date | None = None,
):
    """Sem parâmetros: hoje. `dia`: um dia. `dia` + `ate`: o período inteiro (até 366 dias)."""
    de = dia or date.fromisoformat(regras.dia(regras.agora()))
    fim = ate or de
    if not 0 <= (fim - de).days <= 365:
        raise HTTPException(422, "Período inválido: até um ano, com o fim depois do início.")
    if fim == de:
        return {
            "dia": de.isoformat(),
            "ate": de.isoformat(),
            **regras.relatorio(dados.pedidos_do_dia(de.isoformat())),
        }
    pedidos = dados.pedidos_do_periodo(de, fim)
    return {
        "dia": de.isoformat(),
        "ate": fim.isoformat(),
        **regras.relatorio(pedidos),
        "por_dia": regras.faturamento_por_dia(pedidos),
    }


_mangum = Mangum(app, lifespan="off")


@logger.inject_lambda_context
@tracer.capture_lambda_handler
@metrics.log_metrics
def handler(event, context):
    return _mangum(event, context)
