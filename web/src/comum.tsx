import { createContext, useContext, useEffect, useRef } from "react";
import type { Api, Pedido, Status } from "./api";
import { reais } from "./carrinho";
import type { Config, Sessao } from "./auth";

export type Contexto = {
  config: Config;
  sessao: Sessao | null;
  api: Api;
  ir: (rota: string) => void;
  entrar: (voltarPara: string) => void;
};

export const AppContexto = createContext<Contexto>(null!);
export const useApp = () => useContext(AppContexto);

export const ROTULO_STATUS: Record<Status, string> = {
  RECEBIDO: "Recebido",
  EM_PREPARO: "Em preparo",
  PRONTO: "Pronto",
  SAIU_PARA_ENTREGA: "Saiu para entrega",
  ENTREGUE: "Entregue",
  CANCELADO: "Cancelado",
};

/** Roda `tarefa` agora e a cada `ms` enquanto `ativo`; pausa com a aba escondida. */
export function useIntervalo(tarefa: () => void, ms: number, ativo = true) {
  const atual = useRef(tarefa);
  atual.current = tarefa;
  useEffect(() => {
    if (!ativo) return;
    atual.current();
    const id = setInterval(() => document.visibilityState === "visible" && atual.current(), ms);
    return () => clearInterval(id);
  }, [ms, ativo]);
}

export function descreverPagamento({ pagamento }: Pedido): string {
  if (pagamento.forma === "cartao") return `Cartão ${pagamento.bandeira} final ${pagamento.final}`;
  if (pagamento.forma === "pix") return "Pix";
  return pagamento.troco_para_centavos ? `Dinheiro, troco para ${reais(pagamento.troco_para_centavos)}` : "Dinheiro, sem troco";
}

export const codigoPedido = (id: string) => id.slice(0, 6).toUpperCase();

export const hora = (iso: string) =>
  new Date(iso).toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit", timeZone: "America/Sao_Paulo" });

export function minutosDesde(iso: string) {
  return Math.max(0, Math.floor((Date.now() - new Date(iso).getTime()) / 60000));
}

// Contas públicas de demonstração (infra/demo.tf). Só aparecem no site da AWS e sem ninguém logado.
const CONTAS_DEMO = [
  ["Cliente", "cliente@example.com"],
  ["Cozinha", "cozinha@example.com"],
  ["Gerente", "gerente@example.com"],
];

export function ContasDemo() {
  const { config, sessao } = useApp();
  if (config.auth !== "cognito" || sessao) return null;
  return (
    <div className="aviso demo contas-demo">
      <strong>Quer testar tudo?</strong> Entre com uma destas contas (senha <code>Casquinha2026</code>):
      <ul>
        {CONTAS_DEMO.map(([papel, email]) => (
          <li key={email}>
            {papel}: <code>{email}</code>
          </li>
        ))}
      </ul>
      Ou crie a sua com seu e-mail: ela entra como cliente.
    </div>
  );
}
