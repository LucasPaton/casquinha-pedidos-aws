// Cálculos do carrinho, só para mostrar na tela. Quem decide o valor cobrado é a API:
// o pedido vai sem preço e volta com subtotal, desconto, taxa e total calculados no servidor.

export type Item = {
  id: string;
  categoria: string;
  nome: string;
  descricao: string;
  preco_centavos: number;
  tags: string[];
  restante: number | null; // null = sem limite hoje; 0 = esgotado
};

export type Loja = {
  aberto: boolean;
  horario: string;
  pedido_minimo_centavos: number;
  taxa_entrega_centavos: number;
  previsao_minutos: Record<Tipo, [number, number]>;
};

export type Carrinho = Record<string, number>;
export type Tipo = "retirada" | "entrega";

export const MAXIMO_POR_ITEM = 20;

const formatoReais = new Intl.NumberFormat("pt-BR", { style: "currency", currency: "BRL" });

export function reais(centavos: number): string {
  // Intl usa espaço não separável entre "R$" e o número; normaliza para espaço comum.
  return formatoReais.format(centavos / 100).replace(/\s/g, " ");
}

/** Soma `delta` ao item, respeitando o estoque do dia e o máximo por item. */
export function alterar(carrinho: Carrinho, item: Item, delta: number): Carrinho {
  const limite = Math.min(MAXIMO_POR_ITEM, item.restante ?? MAXIMO_POR_ITEM);
  const quantidade = Math.max(0, Math.min(limite, (carrinho[item.id] ?? 0) + delta));
  const novo = { ...carrinho };
  if (quantidade === 0) delete novo[item.id];
  else novo[item.id] = quantidade;
  return novo;
}

export function resumo(carrinho: Carrinho, cardapio: Item[], loja: Loja, tipo: Tipo) {
  const linhas = cardapio
    .filter((item) => carrinho[item.id])
    .map((item) => ({ item, quantidade: carrinho[item.id], total: carrinho[item.id] * item.preco_centavos }));
  const subtotal = linhas.reduce((soma, l) => soma + l.total, 0);
  const taxa = tipo === "entrega" && linhas.length > 0 ? loja.taxa_entrega_centavos : 0;
  return {
    linhas,
    quantidade: linhas.reduce((soma, l) => soma + l.quantidade, 0),
    subtotal,
    taxa,
    total: subtotal + taxa,
    faltaParaMinimo: tipo === "entrega" ? Math.max(0, loja.pedido_minimo_centavos - subtotal) : 0,
  };
}

/** Corpo de POST /pedidos: só ids e quantidades, nunca preço. */
export function itensDoPedido(carrinho: Carrinho) {
  return Object.entries(carrinho).map(([item_id, quantidade]) => ({ item_id, quantidade }));
}
