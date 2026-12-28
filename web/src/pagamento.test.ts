import { describe, expect, it } from "vitest";
import {
  bandeira,
  CARTAO_TESTE,
  errosCartao,
  formatarNumero,
  luhnValido,
  pagamentoDoPedido,
  reaisParaCentavos,
  validadeFutura,
} from "./pagamento";

const HOJE = new Date(2026, 11, 28); // 28/12/2026

describe("luhnValido", () => {
  it("aceita o cartão de teste e recusa dígito trocado", () => {
    expect(luhnValido("4242 4242 4242 4242")).toBe(true);
    expect(luhnValido("4242 4242 4242 4241")).toBe(false);
    expect(luhnValido("1234")).toBe(false);
  });
});

describe("validadeFutura", () => {
  it("vale até o fim do mês e recusa formato errado", () => {
    expect(validadeFutura("12/26", HOJE)).toBe(true);
    expect(validadeFutura("11/26", HOJE)).toBe(false);
    expect(validadeFutura("13/30", HOJE)).toBe(false);
    expect(validadeFutura("1230", HOJE)).toBe(false);
  });
});

describe("cartão", () => {
  it("identifica a bandeira e formata o número", () => {
    expect(bandeira("4242424242424242")).toBe("visa");
    expect(bandeira("5555555555554444")).toBe("mastercard");
    expect(bandeira("378282246310005")).toBe("amex");
    expect(formatarNumero("4242424242424242")).toBe("4242 4242 4242 4242");
  });

  it("o preenchimento de teste é válido", () => {
    expect(errosCartao(CARTAO_TESTE, HOJE)).toEqual([]);
    expect(errosCartao({ ...CARTAO_TESTE, cvv: "1" }, HOJE)).toEqual(["CVV inválido."]);
  });
});

describe("pagamentoDoPedido", () => {
  it("manda só bandeira e final, nunca número, validade ou CVV", () => {
    const enviado = pagamentoDoPedido("cartao", CARTAO_TESTE, null);
    expect(enviado).toEqual({ forma: "cartao", bandeira: "visa", final: "4242" });
    expect(JSON.stringify(enviado)).not.toContain("4242 4242");
    expect(JSON.stringify(enviado)).not.toContain(CARTAO_TESTE.cvv);
  });

  it("dinheiro leva o troco; pix só a forma", () => {
    expect(pagamentoDoPedido("dinheiro", CARTAO_TESTE, 20000)).toEqual({ forma: "dinheiro", troco_para_centavos: 20000 });
    expect(pagamentoDoPedido("dinheiro", CARTAO_TESTE, null)).toEqual({ forma: "dinheiro" });
    expect(pagamentoDoPedido("pix", CARTAO_TESTE, null)).toEqual({ forma: "pix" });
  });

  it("converte reais digitados em centavos", () => {
    expect(reaisParaCentavos("150")).toBe(15000);
    expect(reaisParaCentavos("1.150,50")).toBe(115050);
    expect(reaisParaCentavos("")).toBeNull();
  });
});
