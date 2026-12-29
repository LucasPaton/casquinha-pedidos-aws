import { cabecalhos, type Config, type Sessao } from "./auth";
import type { Item, Loja, Tipo } from "./carrinho";

export type Status = "RECEBIDO" | "EM_PREPARO" | "PRONTO" | "SAIU_PARA_ENTREGA" | "ENTREGUE" | "CANCELADO";

export type Pedido = {
  id: string;
  nome: string;
  tipo: Tipo;
  endereco: string | null;
  observacao: string | null;
  status: Status;
  itens: { id: string; nome: string; quantidade: number; preco_centavos: number }[];
  cupom: string | null;
  pagamento: { forma: "cartao" | "pix" | "dinheiro"; bandeira?: string; final?: string; troco_para_centavos?: number };
  subtotal_centavos: number;
  desconto_centavos: number;
  taxa_entrega_centavos: number;
  total_centavos: number;
  criado_em: string;
  atualizado_em: string;
  tem_comprovante: boolean;
};

export type Relatorio = {
  dia: string;
  ate: string;
  por_dia?: { dia: string; pedidos: number; faturamento_centavos: number }[];
  pedidos: number;
  faturamento_centavos: number;
  ticket_medio_centavos: number;
  por_status: Record<Status, number>;
  mais_vendidos: { id: string; nome: string; quantidade: number; receita_centavos: number }[];
};

export class ErroApi extends Error {
  constructor(public status: number, mensagem: string) {
    super(mensagem);
  }
}

function mensagemDeErro(status: number, corpo: unknown): string {
  const detalhe = (corpo as { detail?: unknown })?.detail;
  if (typeof detalhe === "string") return detalhe;
  if (Array.isArray(detalhe) && detalhe[0]?.msg) return String(detalhe[0].msg).replace(/^Value error, /, "");
  if (status === 401) return "Sua sessão expirou. Entre de novo.";
  if (status === 429) return "Muitas tentativas seguidas. Espere alguns segundos.";
  return "Não conseguimos falar com o restaurante. Tente de novo.";
}

export function criarApi(config: Config, sessao: Sessao | null) {
  async function chamar<T>(caminho: string, metodo = "GET", corpo?: unknown, extras: Record<string, string> = {}): Promise<T> {
    const resposta = await fetch(config.api + caminho, {
      method: metodo,
      headers: { "Content-Type": "application/json", ...cabecalhos(sessao), ...extras },
      body: corpo === undefined ? undefined : JSON.stringify(corpo),
    });
    const dados = await resposta.json().catch(() => null);
    if (!resposta.ok) throw new ErroApi(resposta.status, mensagemDeErro(resposta.status, dados));
    return dados as T;
  }

  return {
    loja: () => chamar<Loja>("/loja"),
    cardapio: () => chamar<Item[]>("/cardapio"),
    criarPedido: (corpo: unknown, chave: string) => chamar<Pedido>("/pedidos", "POST", corpo, { "Idempotency-Key": chave }),
    pedido: (id: string) => chamar<Pedido>(`/pedidos/${id}`),
    cancelar: (id: string) => chamar<Pedido>(`/pedidos/${id}/cancelar`, "POST"),
    comprovante: (id: string) => chamar<{ url: string }>(`/pedidos/${id}/comprovante`),
    mudarStatus: (id: string, status: Status) => chamar<Pedido>(`/pedidos/${id}/status`, "PATCH", { status }),
    filaCozinha: () => chamar<Pedido[]>("/cozinha/pedidos"),
    definirEstoque: (id: string, quantidade: number | null) =>
      quantidade === null
        ? chamar(`/gerente/estoque/${id}`, "DELETE")
        : chamar(`/gerente/estoque/${id}`, "PUT", { quantidade }),
    relatorio: (dia?: string, ate?: string) =>
      chamar<Relatorio>(`/gerente/relatorio${dia ? `?dia=${dia}${ate ? `&ate=${ate}` : ""}` : ""}`),
  };
}

export type Api = ReturnType<typeof criarApi>;
