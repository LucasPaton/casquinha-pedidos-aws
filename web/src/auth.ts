// Login. Na AWS: Hosted UI do Cognito com authorization code + PKCE (sem segredo no navegador).
// Local: escolha de um perfil de demonstração, enviado à API nos cabeçalhos X-Usuario/X-Grupos.

export type Config = {
  api: string;
  auth: "local" | "cognito";
  cognitoDominio?: string; // https://<prefixo>.auth.<região>.amazoncognito.com
  clientId?: string;
};

export type Sessao = {
  sub: string;
  nome: string;
  grupos: string[];
  token?: string;
  expira?: number; // epoch em segundos
};

const CHAVE = "casquinha.sessao";
const CHAVE_PKCE = "casquinha.pkce";

export const PERFIS_LOCAIS: (Sessao & { papel: string; descricao: string })[] = [
  { sub: "cliente-marina", nome: "Marina", grupos: ["cliente"], papel: "Cliente", descricao: "Faz pedidos e acompanha o preparo." },
  { sub: "cozinha-tonico", nome: "Chef Tonico", grupos: ["cozinha"], papel: "Cozinha", descricao: "Vê a fila e avança o status." },
  { sub: "gerente-lurdes", nome: "Dona Lurdes", grupos: ["gerente"], papel: "Gerente", descricao: "Estoque do dia e fechamento." },
];

export function sessaoAtual(): Sessao | null {
  const bruto = sessionStorage.getItem(CHAVE);
  if (!bruto) return null;
  const sessao = JSON.parse(bruto) as Sessao;
  if (sessao.expira && sessao.expira * 1000 < Date.now()) {
    sessionStorage.removeItem(CHAVE);
    return null;
  }
  return sessao;
}

export function salvarSessao(sessao: Sessao) {
  sessionStorage.setItem(CHAVE, JSON.stringify(sessao));
}

export function cabecalhos(sessao: Sessao | null): Record<string, string> {
  if (!sessao) return {};
  if (sessao.token) return { Authorization: `Bearer ${sessao.token}` };
  return { "X-Usuario": sessao.sub, "X-Grupos": sessao.grupos.join(",") };
}

const base64url = (bytes: Uint8Array) =>
  btoa(String.fromCharCode(...bytes)).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");

const retorno = () => `${location.origin}/`;

export async function entrarCognito(config: Config, voltarPara: string) {
  const verificador = base64url(crypto.getRandomValues(new Uint8Array(32)));
  const desafio = base64url(new Uint8Array(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(verificador))));
  const estado = base64url(crypto.getRandomValues(new Uint8Array(16)));
  sessionStorage.setItem(CHAVE_PKCE, JSON.stringify({ verificador, estado, voltarPara }));
  const url = new URL(`${config.cognitoDominio}/oauth2/authorize`);
  url.search = new URLSearchParams({
    response_type: "code",
    client_id: config.clientId!,
    redirect_uri: retorno(),
    scope: "openid email profile",
    state: estado,
    code_challenge: desafio,
    code_challenge_method: "S256",
    lang: "pt-BR",
  }).toString();
  location.assign(url);
}

/** Na volta do Hosted UI (?code=...), troca o código pelos tokens. Devolve a rota de retorno. */
export async function concluirLoginCognito(config: Config): Promise<string | null> {
  const params = new URLSearchParams(location.search);
  const codigo = params.get("code");
  const guardado = sessionStorage.getItem(CHAVE_PKCE);
  if (!codigo || !guardado) return null;
  const { verificador, estado, voltarPara } = JSON.parse(guardado);
  sessionStorage.removeItem(CHAVE_PKCE);
  history.replaceState(null, "", location.pathname + location.hash);
  if (params.get("state") !== estado) throw new Error("Login inválido (state não confere).");

  const resposta = await fetch(`${config.cognitoDominio}/oauth2/token`, {
    method: "POST",
    headers: { "Content-Type": "application/x-www-form-urlencoded" },
    body: new URLSearchParams({
      grant_type: "authorization_code",
      client_id: config.clientId!,
      code: codigo,
      redirect_uri: retorno(),
      code_verifier: verificador,
    }),
  });
  if (!resposta.ok) throw new Error("Não foi possível concluir o login.");
  const { id_token } = await resposta.json();
  const claims = JSON.parse(atob(id_token.split(".")[1].replace(/-/g, "+").replace(/_/g, "/")));
  salvarSessao({
    sub: claims.sub,
    nome: claims.name || claims.email,
    grupos: claims["cognito:groups"] ?? [],
    token: id_token, // o autorizador JWT da API valida a assinatura, o emissor e a audiência
    expira: claims.exp,
  });
  return voltarPara;
}

export function sair(config: Config) {
  sessionStorage.removeItem(CHAVE);
  if (config.auth === "cognito") {
    const url = new URL(`${config.cognitoDominio}/logout`);
    url.search = new URLSearchParams({ client_id: config.clientId!, logout_uri: retorno() }).toString();
    location.assign(url);
  }
}
