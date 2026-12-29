import { useEffect, useMemo, useRef, useState, type FormEvent } from "react";
import { alterar, itensDoPedido, reais, resumo, type Carrinho, type Item, type Loja, type Tipo } from "./carrinho";
import { codigoPedido, ContasDemo, useApp } from "./comum";
import { IconeCategoria, IconeItem, Pimenta } from "./Icones";
import { Mascote } from "./Ilustracoes";
import { Pagamento, type EstadoPagamento } from "./EtapaPagamento";
import { CARTAO_TESTE, errosCartao, pagamentoDoPedido, reaisParaCentavos } from "./pagamento";

const CATEGORIAS: [string, string][] = [
  ["entradas", "Entradas"],
  ["moquecas", "Moquecas"],
  ["pratos", "Pratos"],
  ["porcoes", "Porções"],
  ["sobremesas", "Sobremesas"],
  ["bebidas", "Bebidas"],
];

const guardado = <T,>(chave: string, padrao: T): T => JSON.parse(localStorage.getItem(chave) ?? "null") ?? padrao;

export function Cardapio() {
  const { api } = useApp();
  const [cardapio, setCardapio] = useState<Item[] | null>(null);
  const [loja, setLoja] = useState<Loja | null>(null);
  const [erro, setErro] = useState("");
  const [carrinho, setCarrinho] = useState<Carrinho>(() => guardado("casquinha.carrinho", {}));
  const [aberto, setAberto] = useState(false); // gaveta do carrinho no celular

  useEffect(() => {
    Promise.all([api.cardapio(), api.loja()])
      .then(([c, l]) => { setCardapio(c); setLoja(l); })
      .catch((e) => setErro(e.message));
    // Quem deixa a página aberta na virada do horário vê a loja abrir/fechar sem recarregar.
    const t = setInterval(() => api.loja().then(setLoja, () => {}), 60_000);
    return () => clearInterval(t);
  }, [api]);

  useEffect(() => localStorage.setItem("casquinha.carrinho", JSON.stringify(carrinho)), [carrinho]);

  if (erro) return <p className="aviso erro" role="alert">{erro}</p>;
  if (!cardapio || !loja) return <p className="carregando" aria-live="polite">Carregando o cardápio…</p>;

  const r = resumo(carrinho, cardapio, loja, "retirada");
  const recentes: { id: string }[] = guardado("casquinha.pedidos", []);

  return (
    <>
      <section className="capa">
        <div>
          <p className="sobretitulo">Frutos do mar capixabas · Vitória, ES</p>
          <h1>Moqueca na panela de barro, do jeito que Vitória gosta.</h1>
          <p>Peça pelo site, retire no balcão ou receba em casa, e acompanhe o preparo em tempo real.</p>
          <p className={`status-loja ${loja.aberto ? "aberta" : "fechada"}`}>
            <span className="ponto" aria-hidden="true" />
            {loja.aberto ? "Aberto agora" : "Fechado agora"} · {loja.horario}
          </p>
          <ContasDemo />
          {recentes.length > 0 && (
            <p className="recentes">
              Seus pedidos:{" "}
              {recentes.map((p) => (
                <a key={p.id} href={`#/pedido/${p.id}`} className="chip">#{codigoPedido(p.id)}</a>
              ))}
            </p>
          )}
        </div>
        <Mascote tamanho={220} titulo="Mascote da Casquinha: um caranguejo laranja de chapéu de chef" />
      </section>

      <nav className="categorias" aria-label="Categorias do cardápio">
        {CATEGORIAS.map(([id, nome]) => (
          <a key={id} href={`#/`} onClick={(e) => { e.preventDefault(); document.getElementById(`cat-${id}`)?.scrollIntoView({ behavior: "smooth" }); }}>
            {nome}
          </a>
        ))}
      </nav>

      <div className="layout-cardapio">
        <div>
          {CATEGORIAS.map(([id, nome]) => (
            <section key={id} id={`cat-${id}`} className="categoria" aria-labelledby={`titulo-${id}`}>
              <h2 id={`titulo-${id}`}>
                <IconeCategoria categoria={id} tamanho={40} /> {nome}
              </h2>
              <ul className="itens">
                {cardapio.filter((i) => i.categoria === id).map((item) => (
                  <CartaoItem key={item.id} item={item} quantidade={carrinho[item.id] ?? 0} mudar={(d) => setCarrinho((c) => alterar(c, item, d))} />
                ))}
              </ul>
            </section>
          ))}
        </div>

        <aside className={`carrinho ${aberto ? "aberto" : ""}`} aria-label="Seu pedido" onClick={(e) => e.target === e.currentTarget && setAberto(false)} onKeyDown={(e) => e.key === "Escape" && setAberto(false)}>
          <Sacola cardapio={cardapio} loja={loja} carrinho={carrinho} setCarrinho={setCarrinho} fechar={() => setAberto(false)} />
        </aside>
      </div>

      {r.quantidade > 0 && !aberto && (
        <button className="barra-carrinho" onClick={() => setAberto(true)}>
          <span>{r.quantidade} {r.quantidade === 1 ? "item" : "itens"}</span>
          <strong>Ver pedido · {reais(r.subtotal)}</strong>
        </button>
      )}
    </>
  );
}

function CartaoItem({ item, quantidade, mudar }: { item: Item; quantidade: number; mudar: (delta: number) => void }) {
  const esgotado = item.restante === 0;
  return (
    <li className={`item ${esgotado ? "esgotado" : ""}`}>
      <div className="item-icone"><IconeItem id={item.id} categoria={item.categoria} /></div>
      <div className="item-texto">
        <h3>{item.nome}</h3>
        <p>{item.descricao}</p>
        <p className="etiquetas">
          {item.tags.includes("serve_2") && <span className="etiqueta">Serve 2</span>}
          {item.tags.includes("picante") && <span className="etiqueta picante"><Pimenta /> Picante</span>}
          {item.tags.includes("sem_gluten") && <span className="etiqueta verde">Sem glúten</span>}
          {esgotado && <span className="etiqueta cinza">Esgotado hoje</span>}
          {!esgotado && item.restante !== null && item.restante <= 5 && (
            <span className="etiqueta alerta">Últimas {item.restante}</span>
          )}
        </p>
      </div>
      <div className="item-acao">
        <strong className="preco">{reais(item.preco_centavos)}</strong>
        {quantidade === 0 ? (
          <button className="botao pequeno" disabled={esgotado} onClick={() => mudar(1)} aria-label={`Adicionar ${item.nome}`}>
            Adicionar
          </button>
        ) : (
          <Contador nome={item.nome} quantidade={quantidade} mudar={mudar} />
        )}
      </div>
    </li>
  );
}

function Contador({ nome, quantidade, mudar }: { nome: string; quantidade: number; mudar: (d: number) => void }) {
  return (
    <span className="contador">
      <button onClick={() => mudar(-1)} aria-label={`Tirar um ${nome}`}>−</button>
      <output aria-live="polite" aria-label={`${quantidade} ${nome}`}>{quantidade}</output>
      <button onClick={() => mudar(1)} aria-label={`Mais um ${nome}`}>+</button>
    </span>
  );
}

function Sacola({ cardapio, loja, carrinho, setCarrinho, fechar }: {
  cardapio: Item[]; loja: Loja; carrinho: Carrinho; setCarrinho: (c: Carrinho) => void; fechar: () => void;
}) {
  const { api, sessao, entrar, ir } = useApp();
  const [tipo, setTipo] = useState<Tipo>("retirada");
  // O Cognito manda o e-mail como nome quando a conta não tem nome: aí o campo começa vazio.
  const [nome, setNome] = useState(sessao?.nome && !sessao.nome.includes("@") ? sessao.nome : "");
  const [endereco, setEndereco] = useState("");
  const [observacao, setObservacao] = useState("");
  const [cupom, setCupom] = useState("");
  // Dados do cartão ficam só neste estado (memória da página): nunca vão para a API nem para o
  // localStorage, e somem ao recarregar.
  const [pag, setPag] = useState<EstadoPagamento>({ forma: "cartao", cartao: CARTAO_TESTE, troco: "", pixConfirmado: false });
  const mudarPag = (parte: Partial<EstadoPagamento>) => setPag((p) => ({ ...p, ...parte }));
  const [enviando, setEnviando] = useState(false);
  const [erro, setErro] = useState("");
  const r = resumo(carrinho, cardapio, loja, tipo);
  const pagamentoPendente =
    pag.forma === "cartao" && errosCartao(pag.cartao).length > 0 ? "Confira os dados do cartão de teste."
    : pag.forma === "pix" && !pag.pixConfirmado ? "Simule a confirmação do Pix para continuar."
    : pag.forma === "dinheiro" && (reaisParaCentavos(pag.troco) ?? Infinity) < r.total ? `O troco precisa ser para ${reais(r.total)} ou mais.`
    : "";

  const corpo = useMemo(
    () => ({ itens: itensDoPedido(carrinho), tipo, nome: nome.trim(), endereco: tipo === "entrega" ? endereco.trim() : null, observacao: observacao.trim() || null, cupom: cupom.trim() || null, pagamento: pagamentoDoPedido(pag.forma, pag.cartao, reaisParaCentavos(pag.troco)) }),
    [carrinho, tipo, nome, endereco, observacao, cupom, pag],
  );
  // Mesma chave enquanto o pedido não muda: clicar duas vezes ou repetir após erro de rede
  // não cria dois pedidos. Mudou o pedido, chave nova.
  const chave = useRef("");
  const corpoDaChave = useRef("");
  if (JSON.stringify(corpo) !== corpoDaChave.current) {
    corpoDaChave.current = JSON.stringify(corpo);
    chave.current = crypto.randomUUID();
  }

  async function enviar(e: FormEvent) {
    e.preventDefault();
    if (!sessao) return entrar("/");
    setEnviando(true);
    setErro("");
    try {
      const pedido = await api.criarPedido(corpo, chave.current);
      const recentes = [{ id: pedido.id }, ...guardado<{ id: string }[]>("casquinha.pedidos", []).filter((p) => p.id !== pedido.id)];
      localStorage.setItem("casquinha.pedidos", JSON.stringify(recentes.slice(0, 5)));
      setCarrinho({});
      localStorage.removeItem("casquinha.carrinho"); // a página sai antes do efeito que salva
      ir(`/pedido/${pedido.id}`);
    } catch (falha) {
      setErro((falha as Error).message);
    } finally {
      setEnviando(false);
    }
  }

  return (
    <form onSubmit={enviar} className="sacola">
      <div className="sacola-topo">
        <h2>Seu pedido</h2>
        <button type="button" className="link fechar" onClick={fechar} aria-label="Fechar o pedido">Fechar</button>
      </div>
      {r.linhas.length === 0 ? (
        <p className="mudo">Escolha os pratos no cardápio. Retirada no balcão não tem pedido mínimo; entrega a partir de {reais(loja.pedido_minimo_centavos)}.</p>
      ) : (
        <>
          <ul className="linhas">
            {r.linhas.map(({ item, quantidade, total }) => (
              <li key={item.id}>
                <Contador nome={item.nome} quantidade={quantidade} mudar={(d) => setCarrinho(alterar(carrinho, item, d))} />
                <span className="linha-nome">{item.nome}</span>
                <span>{reais(total)}</span>
              </li>
            ))}
          </ul>

          {!loja.aberto ? (
            <div className="loja-fechada" role="status">
              <strong>Estamos fechados agora</strong>
              <p>Funcionamos {loja.horario}. Seu carrinho fica guardado: volte nesse horário para pagar e enviar o pedido.</p>
            </div>
          ) : (<>
          <fieldset className="tipo">
            <legend>Como você quer receber?</legend>
            <label><input type="radio" name="tipo" checked={tipo === "retirada"} onChange={() => setTipo("retirada")} /> Retirar no balcão <small>sem taxa</small></label>
            <label><input type="radio" name="tipo" checked={tipo === "entrega"} onChange={() => setTipo("entrega")} /> Entrega <small>{reais(loja.taxa_entrega_centavos)}</small></label>
          </fieldset>

          <label className="campo"><span>Nome para chamar</span>
            <input required minLength={2} maxLength={60} value={nome} onChange={(e) => setNome(e.target.value)} autoComplete="given-name" />
          </label>
          {tipo === "entrega" && (
            <label className="campo"><span>Endereço completo</span>
              <input required minLength={10} maxLength={200} value={endereco} onChange={(e) => setEndereco(e.target.value)} placeholder="Rua, número, bairro" autoComplete="street-address" />
            </label>
          )}
          <label className="campo"><span>Observação <small>(opcional)</small></span>
            <input maxLength={200} value={observacao} onChange={(e) => setObservacao(e.target.value)} placeholder="Ex.: pirão à parte" />
          </label>
          <label className="campo"><span>Cupom <small>(opcional)</small></span>
            <input maxLength={30} value={cupom} onChange={(e) => setCupom(e.target.value.toUpperCase())} placeholder="BEMVINDO10" />
          </label>

          <Pagamento estado={pag} mudar={mudarPag} total={r.total} tipo={tipo} />

          <dl className="totais" aria-live="polite">
            <div><dt>Subtotal</dt><dd>{reais(r.subtotal)}</dd></div>
            {r.taxa > 0 && <div><dt>Entrega</dt><dd>{reais(r.taxa)}</dd></div>}
            {cupom && <div className="mudo"><dt>Cupom</dt><dd>calculado ao confirmar</dd></div>}
            <div className="total"><dt>Total</dt><dd>{reais(r.total)}</dd></div>
          </dl>
          {r.faltaParaMinimo > 0 && <p className="aviso">Faltam {reais(r.faltaParaMinimo)} para o pedido mínimo da entrega. Na retirada não há mínimo.</p>}
          {pagamentoPendente && <p className="aviso">{pagamentoPendente}</p>}
          {erro && <p className="aviso erro" role="alert">{erro}</p>}
          <button className="botao largo" disabled={enviando || r.faltaParaMinimo > 0 || !loja.aberto || !!pagamentoPendente}>
            {enviando ? "Enviando…" : !sessao ? "Entrar para pedir" : cupom ? "Fazer pedido" : `Fazer pedido · ${reais(r.total)}`}
          </button>
          <p className="mudo pequeno">O valor final é calculado pelo restaurante a partir do cardápio.</p>
          </>)}
        </>
      )}
    </form>
  );
}
