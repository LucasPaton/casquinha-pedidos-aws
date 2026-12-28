import { useEffect, useState } from "react";
import type { Pedido, Status } from "./api";
import { reais, type Loja } from "./carrinho";
import { codigoPedido, descreverPagamento, hora, ROTULO_STATUS, useApp, useIntervalo } from "./comum";
import { Mascote } from "./Ilustracoes";

const ETAPAS: Record<"retirada" | "entrega", Status[]> = {
  retirada: ["RECEBIDO", "EM_PREPARO", "PRONTO", "ENTREGUE"],
  entrega: ["RECEBIDO", "EM_PREPARO", "PRONTO", "SAIU_PARA_ENTREGA", "ENTREGUE"],
};
const FRASES: Record<Status, string> = {
  RECEBIDO: "Recebemos seu pedido. A cozinha já foi avisada.",
  EM_PREPARO: "A panela de barro está no fogo.",
  PRONTO: "Pronto! Já pode retirar no balcão.",
  SAIU_PARA_ENTREGA: "Saiu para entrega. O motoboy já está a caminho.",
  ENTREGUE: "Pedido entregue. Bom apetite!",
  CANCELADO: "Este pedido foi cancelado.",
};

export function Acompanhar({ id }: { id: string }) {
  const { api, sessao, entrar } = useApp();
  const [pedido, setPedido] = useState<Pedido | null>(null);
  const [erro, setErro] = useState("");
  const [acao, setAcao] = useState("");
  const [loja, setLoja] = useState<Loja | null>(null);
  useEffect(() => { api.loja().then(setLoja, () => {}); }, [api]);
  const encerrado = pedido?.status === "ENTREGUE" || pedido?.status === "CANCELADO";

  // Polling a cada 4 s até o pedido terminar.
  useIntervalo(() => {
    if (sessao) api.pedido(id).then(setPedido, (e) => setErro(e.message));
  }, 4000, !!sessao && !encerrado);

  if (!sessao) {
    return (
      <section className="cartao vazio">
        <h1>Acompanhar pedido</h1>
        <p>Entre com a conta que fez o pedido para ver o andamento.</p>
        <button className="botao" onClick={() => entrar(`/pedido/${id}`)}>Entrar</button>
      </section>
    );
  }
  if (erro && !pedido) return <p className="aviso erro" role="alert">{erro}</p>;
  if (!pedido) return <p className="carregando" aria-live="polite">Buscando seu pedido…</p>;

  const etapas = ETAPAS[pedido.tipo];
  const atual = etapas.indexOf(pedido.status);
  const frase = pedido.status === "PRONTO" && pedido.tipo === "entrega" ? "Pronto! Separando para o motoboy." : FRASES[pedido.status];
  // Previsão simples: horário do pedido + o tempo médio configurado na loja.
  const previsao = loja?.previsao_minutos[pedido.tipo];
  const somar = (min: number) => hora(new Date(new Date(pedido.criado_em).getTime() + min * 60000).toISOString());

  async function cancelar() {
    if (!confirm("Cancelar este pedido?")) return;
    setAcao("");
    try { setPedido(await api.cancelar(id)); } catch (e) { setAcao((e as Error).message); }
  }

  async function abrirComprovante() {
    setAcao("");
    try { window.open((await api.comprovante(id)).url, "_blank", "noopener"); } catch (e) { setAcao((e as Error).message); }
  }

  return (
    <section className="acompanhar">
      <div className="cartao">
        <p className="sobretitulo">Pedido #{codigoPedido(pedido.id)} · feito às {hora(pedido.criado_em)}</p>
        <div className="acompanhar-topo">
          <Mascote tamanho={96} />
          <h1 aria-live="polite">{frase}</h1>
        </div>

        {pedido.status === "CANCELADO" ? (
          <p className="etiqueta cinza grande">Cancelado</p>
        ) : (
          <ol className="linha-do-tempo">
            {etapas.map((etapa, n) => (
              <li key={etapa} className={n < atual ? "feito" : n === atual ? "atual" : ""} aria-current={n === atual ? "step" : undefined}>
                <span className="bolinha" aria-hidden="true">{n < atual ? "✓" : n + 1}</span>
                {etapa === "ENTREGUE" && pedido.tipo === "retirada" ? "Retirado" : ROTULO_STATUS[etapa]}
              </li>
            ))}
          </ol>
        )}
        {!encerrado && previsao && (
          <p className="previsao">
            {pedido.tipo === "entrega" ? "Previsão de entrega" : "Previsão para retirar"}: entre <strong>{somar(previsao[0])}</strong> e{" "}
            <strong>{somar(previsao[1])}</strong> <span className="mudo">({previsao[0]} a {previsao[1]} min)</span>
          </p>
        )}
        {!encerrado && <p className="mudo pequeno">Esta página se atualiza sozinha.</p>}
      </div>

      <div className="cartao">
        <h2>Resumo</h2>
        <ul className="linhas">
          {pedido.itens.map((i) => (
            <li key={i.id}><span>{i.quantidade}×</span><span className="linha-nome">{i.nome}</span><span>{reais(i.quantidade * i.preco_centavos)}</span></li>
          ))}
        </ul>
        <dl className="totais">
          <div><dt>Subtotal</dt><dd>{reais(pedido.subtotal_centavos)}</dd></div>
          {pedido.desconto_centavos > 0 && <div><dt>Cupom {pedido.cupom}</dt><dd>− {reais(pedido.desconto_centavos)}</dd></div>}
          {pedido.taxa_entrega_centavos > 0 && <div><dt>Entrega</dt><dd>{reais(pedido.taxa_entrega_centavos)}</dd></div>}
          <div className="total"><dt>Total</dt><dd>{reais(pedido.total_centavos)}</dd></div>
        </dl>
        <p className="mudo">
          {pedido.tipo === "entrega" ? `Entrega em ${pedido.endereco}` : "Retirada no balcão"} · em nome de {pedido.nome}
          <br />Pagamento: {descreverPagamento(pedido)} <span className="etiqueta cinza">demonstração</span>
          {pedido.observacao && <><br />Obs.: {pedido.observacao}</>}
        </p>
        {acao && <p className="aviso erro" role="alert">{acao}</p>}
        <div className="acoes">
          {pedido.tem_comprovante && <button className="botao secundario" onClick={abrirComprovante}>Ver comprovante</button>}
          {pedido.status === "RECEBIDO" && <button className="botao perigo" onClick={cancelar}>Cancelar pedido</button>}
          <a className="botao secundario" href="#/">Voltar ao cardápio</a>
        </div>
      </div>
    </section>
  );
}
