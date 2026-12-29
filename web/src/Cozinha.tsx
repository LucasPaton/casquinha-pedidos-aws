import { useState } from "react";
import type { Pedido, Status } from "./api";
import { codigoPedido, descreverPagamento, hora, minutosDesde, ROTULO_STATUS, useApp, useIntervalo } from "./comum";

const COLUNAS: Status[] = ["RECEBIDO", "EM_PREPARO", "PRONTO", "SAIU_PARA_ENTREGA"];

// Próximo passo de cada pedido. Na entrega, o pronto sai com o motoboy antes de ser entregue.
function proximo(p: Pedido): [Status, string] {
  if (p.status === "RECEBIDO") return ["EM_PREPARO", "Começar preparo"];
  if (p.status === "EM_PREPARO") return ["PRONTO", "Marcar pronto"];
  if (p.status === "PRONTO" && p.tipo === "entrega") return ["SAIU_PARA_ENTREGA", "Saiu para entrega"];
  return ["ENTREGUE", p.tipo === "entrega" ? "Confirmar entrega" : "Retirado no balcão"];
}

export function Cozinha() {
  const { api } = useApp();
  const [pedidos, setPedidos] = useState<Pedido[] | null>(null);
  const [erro, setErro] = useState("");
  const [ocupado, setOcupado] = useState<string | null>(null);

  const atualizar = () => api.filaCozinha().then((p) => { setPedidos(p); setErro(""); }, (e) => setErro(e.message));
  useIntervalo(atualizar, 5000);

  async function mudar(pedido: Pedido, status: Status) {
    if (status === "CANCELADO" && !confirm(`Cancelar o pedido #${codigoPedido(pedido.id)}? O estoque volta.`)) return;
    setOcupado(pedido.id);
    try { await api.mudarStatus(pedido.id, status); await atualizar(); }
    catch (e) { setErro((e as Error).message); }
    finally { setOcupado(null); }
  }

  if (!pedidos) return <p className="carregando" aria-live="polite">Carregando a fila…</p>;
  const encerrados = pedidos.filter((p) => p.status === "ENTREGUE" || p.status === "CANCELADO").length;

  return (
    <section className="painel">
      <div className="painel-topo">
        <h1>Cozinha</h1>
        <p className="mudo">Atualiza a cada 5 segundos · {encerrados} encerrados hoje</p>
      </div>
      {erro && <p className="aviso erro" role="alert">{erro}</p>}
      <div className="colunas">
        {COLUNAS.map((coluna) => {
          const lista = pedidos.filter((p) => p.status === coluna);
          return (
            <section key={coluna} className={`coluna coluna-${coluna.toLowerCase()}`} aria-labelledby={`col-${coluna}`}>
              <h2 id={`col-${coluna}`}>{ROTULO_STATUS[coluna]} <span className="contagem">{lista.length}</span></h2>
              {lista.length === 0 && <p className="mudo">Nada por aqui.</p>}
              <ul>
                {lista.map((p) => {
                  const [seguinte, rotulo] = proximo(p);
                  const minutos = minutosDesde(p.criado_em);
                  return (
                    <li key={p.id} className="comanda">
                      <header>
                        <strong>#{codigoPedido(p.id)}</strong>
                        <span className={minutos >= 30 && (coluna === "RECEBIDO" || coluna === "EM_PREPARO") ? "atrasado" : "mudo"}>{hora(p.criado_em)} · há {minutos} min</span>
                      </header>
                      <ul className="comanda-itens">
                        {p.itens.map((i) => <li key={i.id}><span className="qtd">{i.quantidade}×</span> {i.nome}</li>)}
                      </ul>
                      <p className="comanda-cliente">{p.nome} · {p.tipo === "entrega" ? "Entrega" : "Retirada"}</p>
                      <p className="mudo pequeno comanda-pagamento">{descreverPagamento(p)}</p>
                      {p.tipo === "entrega" && coluna !== "RECEBIDO" && <p className="pequeno">{p.endereco}</p>}
                      {p.observacao && <p className="comanda-obs">Obs.: {p.observacao}</p>}
                      <div className="acoes">
                        <button className="botao pequeno" disabled={ocupado === p.id} onClick={() => mudar(p, seguinte)}>{rotulo}</button>
                        {(p.status === "RECEBIDO" || p.status === "EM_PREPARO") && (
                          <button className="botao pequeno perigo" disabled={ocupado === p.id} onClick={() => mudar(p, "CANCELADO")}>Cancelar</button>
                        )}
                      </div>
                    </li>
                  );
                })}
              </ul>
            </section>
          );
        })}
      </div>
    </section>
  );
}
