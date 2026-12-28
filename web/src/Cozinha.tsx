import { useState } from "react";
import type { Pedido, Status } from "./api";
import { codigoPedido, hora, minutosDesde, ROTULO_STATUS, useApp, useIntervalo } from "./comum";

const COLUNAS: Status[] = ["RECEBIDO", "EM_PREPARO", "PRONTO"];
const PROXIMO: Partial<Record<Status, [Status, string]>> = {
  RECEBIDO: ["EM_PREPARO", "Começar preparo"],
  EM_PREPARO: ["PRONTO", "Marcar pronto"],
  PRONTO: ["ENTREGUE", "Marcar entregue"],
};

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
                  const [proximo, rotulo] = PROXIMO[p.status]!;
                  const minutos = minutosDesde(p.criado_em);
                  return (
                    <li key={p.id} className="comanda">
                      <header>
                        <strong>#{codigoPedido(p.id)}</strong>
                        <span className={minutos >= 30 && coluna !== "PRONTO" ? "atrasado" : "mudo"}>{hora(p.criado_em)} · há {minutos} min</span>
                      </header>
                      <p className="comanda-cliente">{p.nome} · {p.tipo === "entrega" ? "Entrega" : "Retirada"}</p>
                      <ul className="comanda-itens">
                        {p.itens.map((i) => <li key={i.id}><b>{i.quantidade}×</b> {i.nome}</li>)}
                      </ul>
                      {p.observacao && <p className="comanda-obs">Obs.: {p.observacao}</p>}
                      <div className="acoes">
                        <button className="botao pequeno" disabled={ocupado === p.id} onClick={() => mudar(p, proximo)}>{rotulo}</button>
                        {p.status !== "PRONTO" && (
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
