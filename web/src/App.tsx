import { useEffect, useMemo, useState, type ReactNode } from "react";
import { Acompanhar } from "./Acompanhar";
import { criarApi } from "./api";
import { entrarCognito, PERFIS_LOCAIS, sair, salvarSessao, sessaoAtual, type Config } from "./auth";
import { Cardapio } from "./Cardapio";
import { AppContexto, ContasDemo, useApp, type Contexto } from "./comum";
import { Cozinha } from "./Cozinha";
import { Gerente } from "./Gerente";
import { IconePerfil } from "./Icones";
import { Mascote } from "./Ilustracoes";

// Rotas por hash (#/cozinha): o site é estático no S3/CloudFront e não precisa de regra de reescrita.
function useRota() {
  const [rota, setRota] = useState(location.hash.slice(1) || "/");
  useEffect(() => {
    const mudar = () => {
      setRota(location.hash.slice(1) || "/");
      window.scrollTo(0, 0);
    };
    addEventListener("hashchange", mudar);
    return () => removeEventListener("hashchange", mudar);
  }, []);
  return rota;
}

export function App({ config, erroLogin }: { config: Config; erroLogin: string | null }) {
  const rota = useRota();
  const [sessao, setSessao] = useState(sessaoAtual);
  const contexto = useMemo<Contexto>(
    () => ({
      config,
      sessao,
      api: criarApi(config, sessao),
      ir: (destino) => (location.hash = destino),
      entrar: (voltarPara) =>
        config.auth === "cognito" ? entrarCognito(config, voltarPara) : (location.hash = `/entrar?voltar=${encodeURIComponent(voltarPara)}`),
    }),
    [config, sessao],
  );

  const [caminho, consulta] = rota.split("?");
  let pagina;
  if (caminho.startsWith("/pedido/")) pagina = <Acompanhar id={caminho.slice("/pedido/".length)} />;
  else if (caminho === "/cozinha") pagina = <Restrita grupo="cozinha"><Cozinha /></Restrita>;
  else if (caminho === "/gerente") pagina = <Restrita grupo="gerente"><Gerente /></Restrita>;
  else if (caminho === "/entrar") pagina = <Entrar voltar={new URLSearchParams(consulta).get("voltar") || "/"} aoEntrar={setSessao} />;
  else pagina = <Cardapio />;

  // O topo quebra em duas linhas no celular: a altura real vira --topo, usada pelas barras fixas.
  useEffect(() => {
    const topo = document.querySelector<HTMLElement>(".topo");
    if (!topo) return;
    const obs = new ResizeObserver(() => document.documentElement.style.setProperty("--topo", `${topo.offsetHeight}px`));
    obs.observe(topo);
    return () => obs.disconnect();
  }, []);

  const grupos = sessao?.grupos ?? [];
  const ehGerente = grupos.includes("gerente");
  const papel = ehGerente ? "gerente" : grupos.includes("cozinha") ? "cozinha" : "cliente";
  return (
    <AppContexto.Provider value={contexto}>
      <a className="pular" href="#conteudo" onClick={(e) => { e.preventDefault(); document.getElementById("conteudo")?.focus(); }}>
        Pular para o conteúdo
      </a>
      <header className="topo">
        <a href="#/" className="marca" aria-label="Casquinha, página inicial">
          <Mascote tamanho={44} />
          <span>Casquinha</span>
        </a>
        <nav aria-label="Principal">
          <a href="#/" aria-current={caminho === "/" ? "page" : undefined}>Cardápio</a>
          {(grupos.includes("cozinha") || ehGerente) && (
            <a href="#/cozinha" aria-current={caminho === "/cozinha" ? "page" : undefined}>Cozinha</a>
          )}
          {ehGerente && <a href="#/gerente" aria-current={caminho === "/gerente" ? "page" : undefined}>Gerência</a>}
          {sessao ? (
            <button className="link perfil-topo" onClick={() => { sair(config); setSessao(null); location.hash = "/"; }}>
              <IconePerfil grupo={papel} tamanho={26} /> Sair <span className="quem">({sessao.nome})</span>
            </button>
          ) : (
            <button className="link" onClick={() => contexto.entrar(caminho)}>Entrar</button>
          )}
        </nav>
      </header>
      {erroLogin && <p className="aviso erro" role="alert">{erroLogin}</p>}
      <main id="conteudo" tabIndex={-1}>{pagina}</main>
      <footer className="rodape">
        <p>
          <strong>Casquinha</strong> · Frutos do mar capixabas · Praia do Canto, Vitória (ES)
        </p>
        <p className="mudo">Restaurante fictício, projeto de portfólio. Nenhum pedido é cobrado ou entregue.</p>
      </footer>
    </AppContexto.Provider>
  );
}

function Restrita({ grupo, children }: { grupo: string; children: ReactNode }) {
  const { sessao, entrar } = useApp();
  const grupos = sessao?.grupos ?? [];
  if (grupos.includes(grupo) || grupos.includes("gerente")) return <>{children}</>;
  return (
    <section className="cartao vazio">
      <h1>Área da equipe</h1>
      <p>{sessao ? `Seu usuário não está no grupo "${grupo}".` : "Entre com um usuário da equipe para continuar."}</p>
      <ContasDemo />
      {!sessao && <button className="botao" onClick={() => entrar(location.hash.slice(1))}>Entrar</button>}
    </section>
  );
}

function Entrar({ voltar, aoEntrar }: { voltar: string; aoEntrar: (s: ReturnType<typeof sessaoAtual>) => void }) {
  const { config, ir } = useApp();
  if (config.auth === "cognito") return null;
  return (
    <section className="entrar">
      <h1>Entrar</h1>
      <p className="mudo">
        Ambiente local: escolha um perfil de demonstração. Na AWS, o login é feito pelo Amazon Cognito.
      </p>
      <ul className="perfis">
        {PERFIS_LOCAIS.map(({ papel, descricao, ...perfil }) => (
          <li key={perfil.sub}>
            <button
              className="perfil"
              onClick={() => {
                salvarSessao(perfil);
                aoEntrar(perfil);
                ir(perfil.grupos[0] === "cliente" ? voltar : `/${perfil.grupos[0]}`);
              }}
            >
              <IconePerfil grupo={perfil.grupos[0]} tamanho={48} />
              <strong>{papel}</strong>
              <span>{perfil.nome}</span>
              <small>{descricao}</small>
            </button>
          </li>
        ))}
      </ul>
    </section>
  );
}
