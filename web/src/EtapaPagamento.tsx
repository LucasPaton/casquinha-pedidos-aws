import { reais, type Tipo } from "./carrinho";
import { errosCartao, formatarNumero, type DadosCartao, type Forma } from "./pagamento";

export type EstadoPagamento = { forma: Forma; cartao: DadosCartao; troco: string; pixConfirmado: boolean };

const FORMAS: [Forma, string][] = [
  ["cartao", "Cartão de crédito"],
  ["pix", "Pix"],
  ["dinheiro", "Dinheiro"],
];

/** Etapa de pagamento. Tudo simulado: nada sai do navegador além da forma escolhida. */
export function Pagamento({ estado, mudar, total, tipo }: {
  estado: EstadoPagamento; mudar: (e: Partial<EstadoPagamento>) => void; total: number; tipo: Tipo;
}) {
  const { forma, cartao, troco, pixConfirmado } = estado;
  const erros = forma === "cartao" ? errosCartao(cartao) : [];
  const campoCartao = (campo: keyof DadosCartao, valor: string) => mudar({ cartao: { ...cartao, [campo]: valor } });

  return (
    <fieldset className="pagamento">
      <legend>Pagamento</legend>
      <p className="aviso demo" role="note">
        <strong>Pagamento de demonstração:</strong> nenhum valor é cobrado. Não digite dados reais.
      </p>
      <div className="formas" role="radiogroup" aria-label="Forma de pagamento">
        {FORMAS.map(([id, nome]) => (
          <label key={id} className={forma === id ? "ativa" : ""}>
            <input type="radio" name="forma" checked={forma === id} onChange={() => mudar({ forma: id, pixConfirmado: false })} />
            {id === "dinheiro" ? (tipo === "entrega" ? "Dinheiro na entrega" : "Dinheiro no balcão") : nome}
          </label>
        ))}
      </div>

      {forma === "cartao" && (
        <div className="cartao-form">
          <p className="mudo pequeno">Já vem preenchido com o cartão de teste 4242. O número não sai do seu navegador.</p>
          <label className="campo"><span>Número do cartão</span>
            <input inputMode="numeric" autoComplete="off" value={cartao.numero} onChange={(e) => campoCartao("numero", formatarNumero(e.target.value))} />
          </label>
          <label className="campo"><span>Nome no cartão</span>
            <input autoComplete="off" value={cartao.nome} onChange={(e) => campoCartao("nome", e.target.value.toUpperCase())} />
          </label>
          <div className="dupla">
            <label className="campo"><span>Validade</span>
              <input autoComplete="off" placeholder="MM/AA" maxLength={5} value={cartao.validade} onChange={(e) => campoCartao("validade", e.target.value)} />
            </label>
            <label className="campo"><span>CVV</span>
              <input inputMode="numeric" autoComplete="off" maxLength={4} value={cartao.cvv} onChange={(e) => campoCartao("cvv", e.target.value.replace(/\D/g, ""))} />
            </label>
          </div>
          {erros.length > 0 && <p className="aviso erro">{erros.join(" ")}</p>}
        </div>
      )}

      {forma === "pix" && (
        <div className="pix">
          <QrFicticio semente={`casquinha-${total}`} />
          <div>
            <p><strong>Pix de demonstração</strong> · {reais(total)}</p>
            <p className="mudo pequeno">QR gerado no navegador só para ilustrar. Não é um Pix de verdade e não pode ser pago.</p>
            {pixConfirmado ? (
              <p className="etiqueta verde grande" role="status">Pagamento simulado confirmado</p>
            ) : (
              <button type="button" className="botao pequeno secundario" onClick={() => mudar({ pixConfirmado: true })}>
                Simular pagamento confirmado
              </button>
            )}
          </div>
        </div>
      )}

      {forma === "dinheiro" && (
        <label className="campo"><span>Troco para <small>(opcional, em reais)</small></span>
          <input inputMode="decimal" placeholder="Ex.: 200" value={troco} onChange={(e) => mudar({ troco: e.target.value.replace(/[^\d.,]/g, "") })} />
        </label>
      )}
    </fieldset>
  );
}

/** Desenho de QR fictício: quadrados de posição + módulos pseudoaleatórios a partir da semente. */
function QrFicticio({ semente }: { semente: string }) {
  const N = 25;
  let h = 2166136261;
  for (const c of semente) h = Math.imul(h ^ c.charCodeAt(0), 16777619);
  const modulos: [number, number][] = [];
  const emFinder = (x: number, y: number) => (x < 8 && y < 8) || (x >= N - 8 && y < 8) || (x < 8 && y >= N - 8);
  for (let y = 0; y < N; y++)
    for (let x = 0; x < N; x++) {
      h = Math.imul(h ^ (h >>> 13), 1274126177);
      if (!emFinder(x, y) && (h & 1)) modulos.push([x, y]);
    }
  const finder = (x: number, y: number) => (
    <g key={`${x}-${y}`}>
      <rect x={x} y={y} width="7" height="7" fill="#0E3B53" />
      <rect x={x + 1} y={y + 1} width="5" height="5" fill="#fff" />
      <rect x={x + 2} y={y + 2} width="3" height="3" fill="#0E3B53" />
    </g>
  );
  return (
    <svg width="132" height="132" viewBox={`-2 -2 ${N + 4} ${N + 4}`} role="img" aria-label="QR Code fictício de demonstração" className="qr">
      <rect x="-2" y="-2" width={N + 4} height={N + 4} fill="#fff" />
      {modulos.map(([x, y]) => <rect key={`${x}.${y}`} x={x} y={y} width="1" height="1" fill="#0E3B53" />)}
      {finder(0, 0)}
      {finder(N - 7, 0)}
      {finder(0, N - 7)}
    </svg>
  );
}
