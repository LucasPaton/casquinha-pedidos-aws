import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { App } from "./App";
import { concluirLoginCognito, type Config } from "./auth";
import "./estilo.css";

// config.json fica fora do build: o Terraform grava a versão da AWS no bucket do site,
// então o mesmo pacote serve para qualquer ambiente.
async function iniciar() {
  const config: Config = await fetch("/config.json").then((r) => r.json());
  let erroLogin: string | null = null;
  if (config.auth === "cognito") {
    try {
      const voltarPara = await concluirLoginCognito(config);
      if (voltarPara) location.hash = voltarPara;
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
