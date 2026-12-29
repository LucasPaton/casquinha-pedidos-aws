import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { App } from "./App";
import { concluirLoginCognito, sessaoAtual, type Config } from "./auth";
import "./estilo.css";

// config.json fica fora do build: o Terraform grava a versão da AWS no bucket do site,
// então o mesmo pacote serve para qualquer ambiente.
async function iniciar() {
  const config: Config = await fetch("/config.json").then((r) => r.json());
  let erroLogin: string | null = null;
  if (config.auth === "cognito") {
    try {
      const voltarPara = await concluirLoginCognito(config);
      // Equipe que entrou pela página inicial cai direto no seu painel (como no modo local).
      const grupos = sessaoAtual()?.grupos ?? [];
      const painel = grupos.includes("gerente") ? "/gerente" : grupos.includes("cozinha") ? "/cozinha" : null;
      if (voltarPara !== null) location.hash = painel && (voltarPara === "/" || voltarPara === "") ? painel : voltarPara;
    } catch (erro) {
      erroLogin = (erro as Error).message;
    }
  }
  createRoot(document.getElementById("raiz")!).render(
    <StrictMode>
      <App config={config} erroLogin={erroLogin} />
    </StrictMode>,
  );
}

iniciar();
