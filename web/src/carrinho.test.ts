import { describe, expect, it } from "vitest";
import { alterar, itensDoPedido, reais, resumo, type Item, type Loja } from "./carrinho";

const item = (id: string, preco: number, restante: number | null = null): Item => ({
  id,
  categoria: "moquecas",
  nome: id,
  descricao: "",
  preco_centavos: preco,
  tags: [],
  restante,
});

const MOQUECA = item("moqueca-peixe", 13990);
const SUCO = item("suco-caju", 990);
const ULTIMAS = item("moqueca-mista", 16990, 2);
const LOJA: Loja = {
  aberto: true,
  horario: "",
  pedido_minimo_centavos: 3000,
  taxa_entrega_centavos: 800,
  previsao_minutos: { retirada: [20, 30], entrega: [40, 55] },
};

describe("reais", () => {
  it("formata centavos em reais", () => {
    expect(reais(13990)).toBe("R$ 139,90");
    expect(reais(5)).toBe("R$ 0,05");
  });
});

describe("alterar", () => {
  it("adiciona, soma e remove ao chegar a zero", () => {
    let c = alterar({}, SUCO, 1);
    c = alterar(c, SUCO, 2);
    expect(c).toEqual({ "suco-caju": 3 });
    expect(alterar(c, SUCO, -3)).toEqual({});
  });

  it("não passa do estoque do dia nem do máximo por item", () => {
    expect(alterar({}, ULTIMAS, 5)).toEqual({ "moqueca-mista": 2 });
    expect(alterar({}, SUCO, 50)).toEqual({ "suco-caju": 20 });
    expect(alterar({}, item("x", 100, 0), 1)).toEqual({});
  });
});

describe("resumo", () => {
  const cardapio = [MOQUECA, SUCO];

  it("retirada não tem taxa", () => {
    const r = resumo({ "moqueca-peixe": 1, "suco-caju": 2 }, cardapio, LOJA, "retirada");
    expect(r.subtotal).toBe(13990 + 1980);
    expect(r.taxa).toBe(0);
    expect(r.total).toBe(15970);
    expect(r.quantidade).toBe(3);
  });

  it("entrega soma a taxa", () => {
    const r = resumo({ "moqueca-peixe": 1 }, cardapio, LOJA, "entrega");
    expect(r.total).toBe(13990 + 800);
  });

  it("avisa quanto falta para o pedido mínimo só na entrega", () => {
    expect(resumo({ "suco-caju": 2 }, cardapio, LOJA, "entrega").faltaParaMinimo).toBe(1020);
    expect(resumo({ "suco-caju": 2 }, cardapio, LOJA, "retirada").faltaParaMinimo).toBe(0);
    expect(resumo({ "moqueca-peixe": 1 }, cardapio, LOJA, "entrega").faltaParaMinimo).toBe(0);
  });

  it("carrinho vazio não cobra taxa", () => {
    expect(resumo({}, cardapio, LOJA, "entrega").total).toBe(0);
  });
});

describe("itensDoPedido", () => {
  it("manda só id e quantidade, sem preço", () => {
    expect(itensDoPedido({ "suco-caju": 2 })).toEqual([{ item_id: "suco-caju", quantidade: 2 }]);
  });
});
