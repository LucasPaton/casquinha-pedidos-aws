// Pagamento de DEMONSTRAÇÃO. Nada é cobrado. O cartão é validado só aqui no navegador
// (formato, Luhn e validade); número, validade e CVV nunca vão para a API nem para o
// armazenamento do navegador. O pedido leva só a forma, a bandeira e os 4 últimos dígitos.

export type Forma = "cartao" | "pix" | "dinheiro";
export type Bandeira = "visa" | "mastercard" | "elo" | "amex" | "outra";

export type DadosCartao = { numero: string; nome: string; validade: string; cvv: string };

// Cartão de teste público (não existe de verdade) e dados fictícios.
export const CARTAO_TESTE: DadosCartao = {
  numero: "4242 4242 4242 4242",
  nome: "CLIENTE DEMONSTRACAO",
  validade: "12/30",
  cvv: "123",
};

const digitos = (texto: string) => texto.replace(/\D/g, "");

/** Algoritmo de Luhn: o dígito verificador de todo número de cartão. */
export function luhnValido(numero: string): boolean {
  const d = digitos(numero);
  if (d.length < 13 || d.length > 19) return false;
  let soma = 0;
  for (let i = 0; i < d.length; i++) {
    let n = Number(d[d.length - 1 - i]);
    if (i % 2 === 1) {
      n *= 2;
      if (n > 9) n -= 9;
    }
    soma += n;
  }
  return soma % 10 === 0;
}

/** "MM/AA" ainda não vencido (o cartão vale até o último dia do mês). */
export function validadeFutura(validade: string, hoje = new Date()): boolean {
  const m = /^(\d{2})\/(\d{2})$/.exec(validade.trim());
  if (!m) return false;
  const mes = Number(m[1]);
  if (mes < 1 || mes > 12) return false;
  const fimDoMes = new Date(2000 + Number(m[2]), mes, 1); // 1º dia do mês seguinte
  return fimDoMes > hoje;
}

export function bandeira(numero: string): Bandeira {
  const d = digitos(numero);
  if (/^(4011|4312|4389|4514|4576|5041|5066|5067|509|6277|6362|6363|650|6516|6550)/.test(d)) return "elo";
  if (/^4/.test(d)) return "visa";
  if (/^(5[1-5]|2[2-7])/.test(d)) return "mastercard";
  if (/^3[47]/.test(d)) return "amex";
  return "outra";
}

/** Formata enquanto digita: grupos de 4. */
export const formatarNumero = (texto: string) => digitos(texto).slice(0, 19).replace(/(\d{4})(?=\d)/g, "$1 ");

export function errosCartao(c: DadosCartao, hoje = new Date()): string[] {
  const erros = [];
  if (!luhnValido(c.numero)) erros.push("Número do cartão inválido.");
  if (c.nome.trim().length < 3) erros.push("Informe o nome impresso no cartão.");
  if (!validadeFutura(c.validade, hoje)) erros.push("Validade inválida ou vencida (MM/AA).");
  if (!/^\d{3,4}$/.test(c.cvv)) erros.push("CVV inválido.");
  return erros;
}

/** O que vai para a API: nunca número completo, validade ou CVV. */
export function pagamentoDoPedido(forma: Forma, cartao: DadosCartao, trocoCentavos: number | null) {
  if (forma === "cartao") return { forma, bandeira: bandeira(cartao.numero), final: digitos(cartao.numero).slice(-4) };
  if (forma === "dinheiro") return trocoCentavos ? { forma, troco_para_centavos: trocoCentavos } : { forma };
  return { forma };
}

/** "150" ou "150,50" em reais -> centavos; vazio -> null. */
export function reaisParaCentavos(texto: string): number | null {
  const limpo = texto.trim().replace(/\./g, "").replace(",", ".");
  if (!limpo) return null;
  const valor = Number(limpo);
  return Number.isFinite(valor) && valor >= 0 ? Math.round(valor * 100) : null;
}
