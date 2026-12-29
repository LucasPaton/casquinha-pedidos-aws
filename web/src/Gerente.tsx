import { useEffect, useState } from "react";
import type { Relatorio, Status } from "./api";
import { reais, type Item } from "./carrinho";
import { ROTULO_STATUS, useApp, useIntervalo } from "./comum";

const STATUS: Status[] = ["RECEBIDO", "EM_PREPARO", "PRONTO", "SAIU_PARA_ENTREGA", "ENTREGUE", "CANCELADO"];

export function Gerente() {
  const { api } = useApp();
  const [relatorio, setRelatorio] = useState<Relatorio | null>(null);
  const [cardapio, setCardapio] = useState<Item[] | null>(null);
  const [erro, setErro] = useState("");
  const [diaEscolhido, setDiaEscolhido] = useState(""); // "" = hoje

  const atualizar = () =>
    Promise.all([api.relatorio(diaEscolhido || undefined), api.cardapio()]).then(
      ([r, c]) => { setRelatorio(r); setCardapio(c); },
      (e) => setErro(e.message),
    );
  useIntervalo(atualizar, 10000);
  useEffect(() => { if (relatorio) atualizar(); }, [diaEscolhido]); // eslint-disable-line react-hooks/exhaustive-deps

  async function estoque(item: Item, quantidade: number | null) {
    setErro("");
    try { await api.definirEstoque(item.id, quantidade); await atualizar(); }
    catch (e) { setErro((e as Error).message); }
  }

  if (!relatorio || !cardapio) return <p className="carregando" aria-live="polite">Carregando…</p>;
  const maior = Math.max(1, ...STATUS.map((s) => relatorio.por_status[s]));
  const dia = new Date(`${relatorio.dia}T12:00:00`).toLocaleDateString("pt-BR", { weekday: "long", day: "numeric", month: "long" });

  return (
    <section className="painel">
      <div className="painel-topo">
        <h1>Gerência</h1>
        <p className="mudo">
          Fechamento de {dia}{" "}
          <input
            type="date"
            aria-label="Escolher o dia do fechamento"
            value={relatorio.dia}
            onChange={(e) => setDiaEscolhido(e.target.value)}
          />
        </p>
      </div>
      {erro && <p className="aviso erro" role="alert">{erro}</p>}

      <div className="numeros">
        <div className="numero"><span>Faturamento</span><strong>{reais(relatorio.faturamento_centavos)}</strong></div>
        <div className="numero"><span>Ticket médio</span><strong>{reais(relatorio.ticket_medio_centavos)}</strong></div>
        <div className="numero"><span>Pedidos</span><strong>{relatorio.pedidos}</strong></div>
        <div className="numero"><span>Cancelados</span><strong>{relatorio.por_status.CANCELADO}</strong></div>
      </div>

      <div className="duas-colunas">
        <section className="cartao">
          <h2>Pedidos por status</h2>
          <ul className="barras">
            {STATUS.map((s) => (
              <li key={s}>
                <span>{ROTULO_STATUS[s]}</span>
                <span className="barra" aria-hidden="true"><span className={`barra-${s.toLowerCase()}`} style={{ width: `${(relatorio.por_status[s] / maior) * 100}%` }} /></span>
                <strong>{relatorio.por_status[s]}</strong>
              </li>
            ))}
          </ul>
        </section>
        <section className="cartao">
          <h2>Mais vendidos</h2>
          {relatorio.mais_vendidos.length === 0 ? <p className="mudo">Nenhuma venda ainda hoje.</p> : (
            <table className="tabela">
              <thead><tr><th scope="col">Item</th><th scope="col">Qtd.</th><th scope="col">Receita</th></tr></thead>
              <tbody>
                {relatorio.mais_vendidos.map((i) => (
                  <tr key={i.id}><td>{i.nome}</td><td>{i.quantidade}</td><td>{reais(i.receita_centavos)}</td></tr>
                ))}
              </tbody>
            </table>
          )}
        </section>
      </div>

      <section className="cartao">
        <h2>Estoque do dia</h2>
        <p className="mudo">Sem limite, o item vende à vontade. O limite vale só para hoje e zera à meia-noite.</p>
        <table className="tabela estoque">
          <thead><tr><th scope="col">Item</th><th scope="col">Situação</th><th scope="col">Ajustar</th></tr></thead>
          <tbody>
            {cardapio.map((item) => <LinhaEstoque key={item.id} item={item} definir={(q) => estoque(item, q)} />)}
          </tbody>
        </table>
      </section>
    </section>
  );
}

function LinhaEstoque({ item, definir }: { item: Item; definir: (q: number | null) => void }) {
  const [valor, setValor] = useState("");
  const situacao = item.restante === null ? "Sem limite" : item.restante === 0 ? "Esgotado" : `${item.restante} restantes`;
  return (
    <tr>
      <td>{item.nome}</td>
      <td><span className={`etiqueta ${item.restante === 0 ? "cinza" : item.restante === null ? "verde" : "alerta"}`}>{situacao}</span></td>
      <td>
        <form className="ajuste" onSubmit={(e) => { e.preventDefault(); if (valor !== "") { definir(Number(valor)); setValor(""); } }}>
          <label className="invisivel" htmlFor={`qtd-${item.id}`}>Quantidade de {item.nome}</label>
          <input id={`qtd-${item.id}`} type="number" min={0} max={999} inputMode="numeric" value={valor} onChange={(e) => setValor(e.target.value)} placeholder="Qtd." />
          <button className="botao pequeno secundario" disabled={valor === ""}>Definir</button>
          {item.restante !== 0 && <button type="button" className="botao pequeno perigo" onClick={() => definir(0)}>Esgotado</button>}
          {item.restante !== null && <button type="button" className="botao pequeno secundario" onClick={() => definir(null)}>Sem limite</button>}
        </form>
      </td>
    </tr>
  );
}
