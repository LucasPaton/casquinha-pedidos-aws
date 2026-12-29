import { useEffect, useState } from "react";
import type { Relatorio, Status } from "./api";
import { reais, type Item } from "./carrinho";
import { ROTULO_STATUS, useApp, useIntervalo } from "./comum";
import { periodo, type TipoPeriodo } from "./periodo";

const hojeLocal = () => new Date().toLocaleDateString("sv-SE"); // AAAA-MM-DD

const STATUS: Status[] = ["RECEBIDO", "EM_PREPARO", "PRONTO", "SAIU_PARA_ENTREGA", "ENTREGUE", "CANCELADO"];

export function Gerente() {
  const { api } = useApp();
  const [relatorio, setRelatorio] = useState<Relatorio | null>(null);
  const [cardapio, setCardapio] = useState<Item[] | null>(null);
  const [erro, setErro] = useState("");
  const [diaEscolhido, setDiaEscolhido] = useState(""); // "" = hoje
  const [tipo, setTipo] = useState<TipoPeriodo>("dia");

  const atualizar = () => {
    const [de, ate] = diaEscolhido || tipo !== "dia" ? periodo(tipo, diaEscolhido || hojeLocal()) : [undefined, undefined];
    return Promise.all([api.relatorio(de, ate), api.cardapio()]).then(
      ([r, c]) => { setRelatorio(r); setCardapio(c); },
      (e) => setErro(e.message),
    );
  };
  useIntervalo(atualizar, 10000);
  useEffect(() => { if (relatorio) atualizar(); }, [diaEscolhido, tipo]); // eslint-disable-line react-hooks/exhaustive-deps

  async function estoque(item: Item, quantidade: number | null) {
    setErro("");
    try { await api.definirEstoque(item.id, quantidade); await atualizar(); }
    catch (e) { setErro((e as Error).message); }
  }

  if (!relatorio || !cardapio) return <p className="carregando" aria-live="polite">Carregando…</p>;
  const maior = Math.max(1, ...STATUS.map((s) => relatorio.por_status[s]));
  const data = (d: string, opcoes: Intl.DateTimeFormatOptions) => new Date(`${d}T12:00:00`).toLocaleDateString("pt-BR", opcoes);
  const titulo = relatorio.dia === relatorio.ate
    ? `Fechamento de ${data(relatorio.dia, { weekday: "long", day: "numeric", month: "long" })}`
    : `Fechamento de ${data(relatorio.dia, { day: "2-digit", month: "2-digit", year: "numeric" })} a ${data(relatorio.ate, { day: "2-digit", month: "2-digit", year: "numeric" })}`;
  const maiorDia = Math.max(1, ...(relatorio.por_dia ?? []).map((d) => d.faturamento_centavos));

  return (
    <section className="painel">
      <div className="painel-topo">
        <h1>Gerência</h1>
        <div className="periodo">
          <div className="segmentos" role="group" aria-label="Período do fechamento">
            {([["dia", "Dia"], ["semana", "Semana"], ["mes", "Mês"], ["ano", "Ano"]] as const).map(([v, rotulo]) => (
              <button key={v} type="button" aria-pressed={tipo === v} onClick={() => setTipo(v)}>{rotulo}</button>
            ))}
          </div>
          <input
            type="date"
            className="campo-data"
            aria-label="Escolher o dia do fechamento"
            value={diaEscolhido || hojeLocal()}
            onChange={(e) => setDiaEscolhido(e.target.value)}
          />
        </div>
      </div>
      <p className="titulo-periodo">{titulo}</p>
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
          {relatorio.mais_vendidos.length === 0 ? <p className="mudo">Nenhuma venda no período.</p> : (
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

      {relatorio.por_dia && (
        <section className="cartao">
          <h2>Faturamento por dia</h2>
          {relatorio.por_dia.length === 0 ? <p className="mudo">Nenhum pedido no período.</p> : (
            <ul className="barras">
              {relatorio.por_dia.map((d) => (
                <li key={d.dia}>
                  <span>{data(d.dia, { weekday: "short", day: "2-digit", month: "2-digit" })}</span>
                  <span className="barra" aria-hidden="true"><span className="barra-entregue" style={{ width: `${(d.faturamento_centavos / maiorDia) * 100}%` }} /></span>
                  <strong>{reais(d.faturamento_centavos)}</strong>
                </li>
              ))}
            </ul>
          )}
        </section>
      )}

      <section className="cartao">
        <h2>Estoque do dia</h2>
        <p className="mudo">Cada dia abre com o estoque padrão (entradas 40, moquecas 25, pratos 20, porções 30, sobremesas 20, bebidas 80) e baixa a cada pedido. O ajuste aqui vale só para hoje.</p>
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
