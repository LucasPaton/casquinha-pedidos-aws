// Vitrine dos ícones (só no desenvolvimento: http://localhost:5173/icones.html; não entra no build).
import { createRoot } from "react-dom/client";
import cardapio from "../../app/cardapio.json";
import { IconeCategoria, IconeItem, IconePerfil } from "./Icones";
import "./estilo.css";

const categorias = ["entradas", "moquecas", "pratos", "porcoes", "sobremesas", "bebidas"];

createRoot(document.getElementById("raiz")!).render(
  <main className="vitrine">
    <h1>Ícones do cardápio</h1>
    <h2>Categorias e perfis</h2>
    <ul>
      {categorias.map((c) => (
        <li key={c}><IconeCategoria categoria={c} tamanho={56} /><span>{c}</span></li>
      ))}
      {["cliente", "cozinha", "gerente"].map((g) => (
        <li key={g}><IconePerfil grupo={g} tamanho={56} /><span>perfil {g}</span></li>
      ))}
    </ul>
    <h2>Pratos</h2>
    <ul>
      {cardapio.map((i) => (
        <li key={i.id}><span className="item-icone"><IconeItem id={i.id} categoria={i.categoria} /></span><span>{i.nome}</span></li>
      ))}
    </ul>
  </main>,
);
