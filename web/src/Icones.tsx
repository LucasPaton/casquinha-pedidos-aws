// Ícones próprios em SVG: um por prato, um por categoria e um por perfil.
// Mesmo estilo em todos: traço azul-petróleo de 2,5 px, cores da casa, legível de 40 a 56 px.
import type { ReactNode } from "react";

const TRACO = "#0E3B53";
const C = {
  laranja: "#F97316",
  laranjaClaro: "#FDBA74",
  dourado: "#F59E0B",
  amarelo: "#FDE68A",
  creme: "#FFF7ED",
  barro: "#B45309",
  barroEscuro: "#7C2D12",
  verde: "#65A30D",
  verdeClaro: "#BEF264",
  vermelho: "#DC2626",
  roxo: "#7E22CE",
  cinza: "#CBD5E1",
  agua: "#BAE6FD",
  branco: "#FFFFFF",
};

// ---------- peças reaproveitadas ----------

const Vapor = ({ x = 32, y = 10 }: { x?: number; y?: number }) => (
  <path d={`M${x - 8} ${y + 6} q3 -4 0 -8 M${x} ${y + 6} q3 -4 0 -8 M${x + 8} ${y + 6} q3 -4 0 -8`} fill="none" strokeWidth="2" opacity=".55" />
);

const Prato = ({ y = 50 }: { y?: number }) => <ellipse cx="32" cy={y} rx="27" ry="7" fill={C.branco} />;

/** Panela de barro capixaba com o conteúdo por cima. `p` = pequena (porção individual). */
const Panela = ({ children, p = false }: { children?: ReactNode; p?: boolean }) => (
  <g transform={p ? "translate(8 10) scale(.75)" : undefined}>
    <path d="M6 30 Q6 54 32 54 Q58 54 58 30 Z" fill={C.barro} />
    <path d="M2 31 H9 M55 31 H62" strokeWidth="5" />
    <ellipse cx="32" cy="30" rx="26" ry="7" fill={C.laranja} />
    {children}
  </g>
);

const Camarao = ({ x = 0, y = 0, s = 1 }: { x?: number; y?: number; s?: number }) => (
  <g transform={`translate(${x} ${y}) scale(${s})`}>
    <path d="M14 2 Q24 10 16 18 Q10 22 4 18" fill="none" stroke={TRACO} strokeWidth="7" />
    <path d="M14 2 Q24 10 16 18 Q10 22 4 18" fill="none" stroke={C.laranja} strokeWidth="4" />
    <path d="M4 18 L0 15 M4 18 L1 22" strokeWidth="2" />
  </g>
);

const Peixe = ({ x = 0, y = 0, s = 1, cor = C.laranjaClaro }: { x?: number; y?: number; s?: number; cor?: string }) => (
  <g transform={`translate(${x} ${y}) scale(${s})`}>
    <path d="M0 8 Q12 -2 26 8 Q12 18 0 8 Z" fill={cor} />
    <path d="M26 8 L34 2 V14 Z" fill={cor} />
    <circle cx="6" cy="7" r="1.4" fill={TRACO} stroke="none" />
  </g>
);

const Copo = ({ suco, children }: { suco: string; children?: ReactNode }) => (
  <>
    <path d="M14 14 L18 56 H38 L42 14 Z" fill={C.agua} opacity=".6" />
    <path d="M15.6 26 L18 56 H38 L40.4 26 Z" fill={suco} />
    <path d="M14 14 L18 56 H38 L42 14 Z" fill="none" />
    <path d="M30 26 L36 4 H44" fill="none" stroke={C.vermelho} strokeWidth="3" />
    {children}
  </>
);

const Sorvete = ({ x = 44, y = 18 }: { x?: number; y?: number }) => (
  <g>
    <circle cx={x} cy={y} r="8" fill={C.creme} />
    <path d={`M${x - 6} ${y + 4} q2 3 4 0 q2 3 4 0 q2 3 4 0`} fill="none" strokeWidth="2" />
  </g>
);

// ---------- um desenho por prato ----------

const ITENS: Record<string, ReactNode> = {
  "casquinha-siri": (
    <>
      <path d="M10 38 Q32 4 54 38 Z" fill={C.laranjaClaro} />
      <path d="M32 12 V38 M21 19 L26 38 M43 19 L38 38" strokeWidth="2" />
      <path d="M7 38 H57 Q55 50 32 50 Q9 50 7 38 Z" fill={C.laranja} />
      <path d="M14 38 Q32 28 50 38" fill={C.amarelo} strokeWidth="2" />
      <circle cx="24" cy="35" r="1.6" fill={C.barro} stroke="none" />
      <circle cx="33" cy="33" r="1.6" fill={C.barro} stroke="none" />
      <circle cx="41" cy="35" r="1.6" fill={C.barro} stroke="none" />
    </>
  ),
  "bolinho-bacalhau": (
    <>
      <Prato y={50} />
      <ellipse cx="20" cy="40" rx="11" ry="8" fill={C.dourado} />
      <ellipse cx="44" cy="40" rx="11" ry="8" fill={C.dourado} />
      <ellipse cx="32" cy="28" rx="11" ry="8" fill={C.dourado} />
      <path d="M28 26 l2 1 M35 30 l2 -1 M17 39 l2 1 M46 38 l2 1" strokeWidth="2" />
      <path d="M44 14 q4 -6 10 -4" fill="none" stroke={C.verde} strokeWidth="3" />
    </>
  ),
  "pastel-camarao": (
    <>
      <path d="M6 44 A26 26 0 0 1 58 44 Z" fill={C.amarelo} />
      <path d="M10 33 l-4 -2 M16 24 l-3 -4 M24 19 l-1 -4 M32 18 V13 M40 19 l1 -4 M48 24 l3 -4 M54 33 l4 -2" strokeWidth="2" />
      <path d="M6 44 H58" />
      <Camarao x={22} y={26} s={0.75} />
    </>
  ),
  "caldinho-sururu": (
    <>
      <Vapor y={6} />
      <path d="M12 22 H52 L48 54 H16 Z" fill={C.creme} />
      <path d="M52 28 Q60 30 58 38 Q56 44 50 42" fill="none" strokeWidth="3" />
      <ellipse cx="32" cy="22" rx="20" ry="5" fill={C.laranja} />
      <ellipse cx="26" cy="22" rx="4" ry="2" fill={C.barroEscuro} stroke="none" />
      <ellipse cx="37" cy="21" rx="4" ry="2" fill={C.barroEscuro} stroke="none" />
      <path d="M30 24 l3 -3" stroke={C.verde} strokeWidth="2" />
    </>
  ),
  "ostras-frescas": (
    <>
      <path d="M6 36 Q8 20 30 22 Q52 18 56 34 Q50 50 30 50 Q10 50 6 36 Z" fill={C.cinza} />
      <path d="M14 36 Q16 28 30 29 Q46 27 48 35 Q44 44 30 44 Q16 44 14 36 Z" fill={C.creme} />
      <ellipse cx="31" cy="36" rx="6" ry="4" fill={C.agua} />
      <path d="M46 12 A10 10 0 0 1 60 22 L46 22 Z" fill={C.verdeClaro} />
    </>
  ),
  "moqueca-peixe": (
    <>
      <Vapor y={4} />
      <Panela>
        <Peixe x={16} y={21} s={0.9} cor={C.creme} />
        <path d="M44 27 l3 -2 M48 30 l3 -1" stroke={C.verde} strokeWidth="2.5" />
      </Panela>
    </>
  ),
  "moqueca-camarao": (
    <>
      <Vapor y={4} />
      <Panela>
        <Camarao x={14} y={18} s={0.7} />
        <Camarao x={32} y={18} s={0.7} />
      </Panela>
    </>
  ),
  "moqueca-mista": (
    <>
      <Vapor y={4} />
      <Panela>
        <Peixe x={10} y={24} s={0.55} cor={C.creme} />
        <Camarao x={30} y={19} s={0.6} />
        <path d="M44 28 l4 -9 a5 5 0 1 1 6 4 Z" fill={C.vermelho} />
      </Panela>
    </>
  ),
  "moqueca-banana": (
    <>
      <Vapor y={4} />
      <Panela>
        <circle cx="22" cy="29" r="5" fill={C.amarelo} />
        <circle cx="34" cy="31" r="5" fill={C.amarelo} />
        <circle cx="44" cy="27" r="4.5" fill={C.amarelo} />
        <path d="M28 25 q4 -8 12 -6 q-4 6 -12 6 Z" fill={C.verde} />
      </Panela>
    </>
  ),
  "moqueca-individual": (
    <>
      <Panela p>
        <Peixe x={18} y={22} s={0.75} cor={C.creme} />
      </Panela>
      <path d="M50 12 L44 46" strokeWidth="3" />
      <ellipse cx="51" cy="10" rx="4" ry="6" fill={C.cinza} />
    </>
  ),
  "torta-capixaba": (
    <>
      <Prato y={52} />
      <path d="M8 44 L54 30 L54 44 L8 50 Z" fill={C.dourado} />
      <path d="M8 44 L54 30 L46 22 Z" fill={C.amarelo} />
      <circle cx="40" cy="30" r="2.6" fill={TRACO} stroke="none" />
      <circle cx="30" cy="34" r="2.6" fill={TRACO} stroke="none" />
      <path d="M18 44 L22 48 M30 41 L32 46 M42 38 L44 43" strokeWidth="2" stroke={C.barroEscuro} />
    </>
  ),
  "peixe-grelhado": (
    <>
      <Prato y={46} />
      <Peixe x={8} y={32} s={1.2} cor={C.laranjaClaro} />
      <path d="M16 36 l4 -6 M24 38 l4 -7 M32 38 l4 -7" strokeWidth="2" stroke={C.barroEscuro} />
      <circle cx="50" cy="48" r="4" fill={C.verde} />
      <circle cx="44" cy="50" r="3" fill={C.laranja} />
    </>
  ),
  "camarao-moranga": (
    <>
      <path d="M30 8 q2 -4 6 -4" fill="none" stroke={C.verde} strokeWidth="3" />
      <path d="M8 30 Q8 54 32 54 Q56 54 56 30 Q56 14 32 14 Q8 14 8 30 Z" fill={C.laranja} />
      <path d="M22 16 Q16 34 22 53 M42 16 Q48 34 42 53" fill="none" strokeWidth="2" />
      <ellipse cx="32" cy="22" rx="18" ry="6" fill={C.creme} />
      <Camarao x={22} y={12} s={0.6} />
    </>
  ),
  "risoto-mar": (
    <>
      <path d="M6 32 Q6 54 32 54 Q58 54 58 32 Z" fill={C.branco} />
      <ellipse cx="32" cy="32" rx="26" ry="8" fill={C.amarelo} />
      <path d="M14 30 q2 -1 4 0 M22 34 q2 -1 4 0 M40 34 q2 -1 4 0" strokeWidth="1.5" />
      <path d="M34 22 q8 -6 14 2 q-6 8 -14 -2 Z" fill={TRACO} />
      <Camarao x={14} y={18} s={0.6} />
    </>
  ),
  "camarao-alho": (
    <>
      <Prato y={50} />
      <Camarao x={8} y={22} s={1.1} />
      <Camarao x={28} y={18} s={1.1} />
      <path d="M48 36 q6 -2 6 6 q-6 4 -8 -2 Z" fill={C.branco} />
      <path d="M14 14 q8 -8 16 -4 q-6 2 -16 4 Z" fill={C.vermelho} />
    </>
  ),
  "isca-peixe": (
    <>
      <path d="M10 26 H46 L42 54 H14 Z" fill={C.vermelho} />
      <path d="M10 26 H46" />
      <rect x="14" y="10" width="7" height="20" rx="3" fill={C.dourado} transform="rotate(-10 17 20)" />
      <rect x="24" y="6" width="7" height="22" rx="3" fill={C.dourado} />
      <rect x="34" y="10" width="7" height="20" rx="3" fill={C.dourado} transform="rotate(10 37 20)" />
      <path d="M46 44 H60 L58 54 H48 Z" fill={C.creme} />
      <path d="M50 47 h6" stroke={C.verde} strokeWidth="2" />
    </>
  ),
  "lula-dore": (
    <>
      <Prato y={50} />
      <circle cx="20" cy="36" r="10" fill={C.dourado} />
      <circle cx="20" cy="36" r="4" fill={C.branco} />
      <circle cx="38" cy="32" r="10" fill={C.dourado} />
      <circle cx="38" cy="32" r="4" fill={C.branco} />
      <circle cx="30" cy="20" r="9" fill={C.dourado} />
      <circle cx="30" cy="20" r="3.5" fill={C.branco} />
      <path d="M48 44 A8 8 0 0 1 60 38 L52 48 Z" fill={C.verdeClaro} />
    </>
  ),
  caranguejada: (
    <>
      <path d="M16 38 L6 46 M18 42 L10 52 M48 38 L58 46 M46 42 L54 52" strokeWidth="3" />
      <path d="M18 28 Q12 22 12 14 M46 28 Q52 22 52 14" fill="none" strokeWidth="3" />
      <path d="M12 16 l-6 -6 a6 6 0 1 1 9 -1 Z" fill={C.vermelho} />
      <path d="M52 16 l6 -6 a6 6 0 1 0 -9 -1 Z" fill={C.vermelho} />
      <ellipse cx="32" cy="36" rx="18" ry="12" fill={C.vermelho} />
      <circle cx="26" cy="24" r="3" fill={C.branco} />
      <circle cx="38" cy="24" r="3" fill={C.branco} />
      <path d="M44 56 L58 42" stroke={C.barro} strokeWidth="4" />
      <rect x="54" y="36" width="9" height="6" rx="1" fill={C.barro} transform="rotate(-45 58 39)" />
    </>
  ),
  "aipim-frito": (
    <>
      <rect x="14" y="12" width="9" height="30" rx="3" fill={C.amarelo} transform="rotate(-14 18 27)" />
      <rect x="27" y="8" width="9" height="32" rx="3" fill={C.dourado} />
      <rect x="40" y="12" width="9" height="30" rx="3" fill={C.amarelo} transform="rotate(14 44 27)" />
      <path d="M8 34 H56 L50 56 H14 Z" fill={C.creme} />
      <path d="M18 42 h28" strokeWidth="2" />
    </>
  ),
  "cocada-forno": (
    <>
      <Prato y={52} />
      <path d="M8 40 L32 32 L52 40 L28 48 Z" fill={C.amarelo} />
      <path d="M8 40 V46 L28 54 V48 Z M28 48 V54 L52 46 V40 Z" fill={C.dourado} />
      <path d="M20 40 l3 1 M30 38 l3 1 M38 42 l3 1" strokeWidth="2" stroke={C.barroEscuro} />
      <Sorvete x={44} y={24} />
    </>
  ),
  "pudim-leite": (
    <>
      <ellipse cx="32" cy="50" rx="26" ry="6" fill={C.branco} />
      <path d="M14 48 L20 20 H44 L50 48 Z" fill={C.amarelo} />
      <path d="M20 20 H44 L42 28 Q38 24 34 29 Q30 24 26 29 Q23 24 22 28 Z" fill={C.barroEscuro} />
    </>
  ),
  "banana-canela": (
    <>
      <Prato y={50} />
      <path d="M8 40 Q30 54 52 34 Q48 46 28 48 Q14 48 8 40 Z" fill={C.dourado} />
      <path d="M14 42 l2 2 M24 46 l1 2 M36 44 l1 2" strokeWidth="2" stroke={C.barroEscuro} />
      <rect x="10" y="22" width="22" height="5" rx="2" fill={C.barro} transform="rotate(-18 21 24)" />
      <Sorvete x={44} y={22} />
    </>
  ),
  "suco-caju": (
    <Copo suco={C.dourado}>
      <path d="M44 42 Q44 34 52 34 Q60 34 60 42 Q60 52 52 52 Q44 52 44 42 Z" fill={C.vermelho} />
      <path d="M50 34 Q46 26 52 24 Q58 26 54 34" fill={C.cinza} />
    </Copo>
  ),
  "suco-maracuja": (
    <Copo suco={C.amarelo}>
      <circle cx="52" cy="44" r="9" fill={C.roxo} />
      <circle cx="52" cy="44" r="6" fill={C.amarelo} />
      <circle cx="50" cy="43" r="1.2" fill={TRACO} stroke="none" />
      <circle cx="54" cy="45" r="1.2" fill={TRACO} stroke="none" />
    </Copo>
  ),
  "agua-coco": (
    <>
      <circle cx="30" cy="38" r="20" fill={C.verde} />
      <ellipse cx="30" cy="22" rx="11" ry="4" fill={C.verdeClaro} />
      <path d="M32 22 L44 4 H54" fill="none" stroke={C.laranja} strokeWidth="3.5" />
      <path d="M16 44 q6 6 14 6" fill="none" strokeWidth="2" opacity=".5" />
    </>
  ),
  refrigerante: (
    <>
      <rect x="18" y="10" width="28" height="46" rx="5" fill={C.laranja} />
      <path d="M18 16 H46 M18 50 H46" />
      <rect x="20" y="6" width="24" height="6" rx="2" fill={C.cinza} />
      <path d="M22 30 Q32 22 42 30 Q32 38 22 30 Z" fill={C.branco} />
    </>
  ),
};

// ---------- categorias: símbolos, não pratos ----------

const CATEGORIAS: Record<string, ReactNode> = {
  // concha (petiscos do mar para começar)
  entradas: (
    <>
      <path d="M32 54 L10 26 Q32 2 54 26 Z" fill={C.laranjaClaro} />
      <path d="M32 54 L22 12 M32 54 V8 M32 54 L42 12 M32 54 L14 20 M32 54 L50 20" strokeWidth="2" />
      <path d="M26 54 H38" strokeWidth="4" />
    </>
  ),
  // panela de barro fumegando
  moquecas: (
    <>
      <Vapor y={4} />
      <Panela />
    </>
  ),
  // prato com garfo e faca
  pratos: (
    <>
      <circle cx="32" cy="32" r="18" fill={C.branco} />
      <circle cx="32" cy="32" r="11" fill={C.creme} />
      <path d="M6 12 V26 M10 12 V26 M8 26 V54 M4 12 V22 Q4 26 8 26 Q12 26 12 22 V12" fill="none" />
      <path d="M58 12 Q50 22 56 32 V54" fill={C.cinza} />
    </>
  ),
  // tábua de petiscos com palitos
  porcoes: (
    <>
      <path d="M4 40 H52 Q56 40 56 44 V48 H4 Z" fill={C.barro} />
      <circle cx="58" cy="44" r="4" fill="none" strokeWidth="2.5" />
      <rect x="10" y="28" width="12" height="12" rx="3" fill={C.dourado} />
      <rect x="26" y="26" width="12" height="14" rx="3" fill={C.amarelo} />
      <rect x="42" y="28" width="10" height="12" rx="3" fill={C.dourado} />
      <path d="M16 28 V16 M32 26 V12 M47 28 V18" strokeWidth="2" />
    </>
  ),
  // taça de sorvete
  sobremesas: (
    <>
      <circle cx="24" cy="22" r="9" fill={C.laranjaClaro} />
      <circle cx="40" cy="22" r="9" fill={C.creme} />
      <circle cx="32" cy="14" r="8" fill="#FBCFE8" />
      <path d="M12 28 H52 Q50 40 32 40 Q14 40 12 28 Z" fill={C.agua} />
      <path d="M32 40 V52 M22 54 H42" />
    </>
  ),
  // copo com canudo e limão
  bebidas: (
    <>
      <path d="M16 16 L20 56 H40 L44 16 Z" fill={C.agua} />
      <path d="M17.4 28 L20 56 H40 L42.6 28 Z" fill={C.laranjaClaro} />
      <path d="M32 28 L38 4 H46" fill="none" stroke={C.vermelho} strokeWidth="3" />
      <path d="M42 18 A9 9 0 0 1 58 22 L44 26 Z" fill={C.verdeClaro} />
    </>
  ),
};

// ---------- perfis ----------

const PERFIS: Record<string, ReactNode> = {
  cliente: (
    <>
      <circle cx="32" cy="32" r="28" fill={C.laranjaClaro} />
      <circle cx="32" cy="26" r="10" fill={C.creme} />
      <path d="M14 52 Q16 38 32 38 Q48 38 50 52" fill={C.creme} />
    </>
  ),
  cozinha: (
    <>
      <circle cx="32" cy="32" r="28" fill={C.agua} />
      <path d="M20 34 Q10 30 14 20 Q18 12 26 16 Q30 8 38 12 Q46 10 48 18 Q56 24 46 34 Z" fill={C.branco} />
      <rect x="20" y="34" width="26" height="12" rx="2" fill={C.branco} />
      <path d="M20 40 H46" />
    </>
  ),
  gerente: (
    <>
      <circle cx="32" cy="32" r="28" fill={C.verdeClaro} />
      <rect x="18" y="14" width="28" height="38" rx="3" fill={C.branco} />
      <rect x="25" y="10" width="14" height="7" rx="2" fill={C.cinza} />
      <path d="M24 44 V38 M31 44 V30 M38 44 V34" stroke={C.laranja} strokeWidth="4" />
    </>
  ),
};

function Desenho({ conteudo, tamanho, titulo }: { conteudo: ReactNode; tamanho: number; titulo?: string }) {
  return (
    <svg width={tamanho} height={tamanho} viewBox="0 0 64 64" role={titulo ? "img" : undefined} aria-hidden={titulo ? undefined : true}>
      {titulo && <title>{titulo}</title>}
      <g stroke={TRACO} strokeWidth="2.5" strokeLinejoin="round" strokeLinecap="round">
        {conteudo}
      </g>
    </svg>
  );
}

export const IDS_COM_ICONE = Object.keys(ITENS);

export function IconeItem({ id, categoria, tamanho = 56 }: { id: string; categoria: string; tamanho?: number }) {
  return <Desenho conteudo={ITENS[id] ?? CATEGORIAS[categoria]} tamanho={tamanho} />;
}

export function IconeCategoria({ categoria, tamanho = 40 }: { categoria: string; tamanho?: number }) {
  return <Desenho conteudo={CATEGORIAS[categoria]} tamanho={tamanho} />;
}

export function IconePerfil({ grupo, tamanho = 32, titulo }: { grupo: string; tamanho?: number; titulo?: string }) {
  return <Desenho conteudo={PERFIS[grupo] ?? PERFIS.cliente} tamanho={tamanho} titulo={titulo} />;
}

export function Pimenta() {
  return (
    <svg width="12" height="12" viewBox="0 0 16 16" aria-hidden="true">
      <path d="M11 3 Q13 1 14 2" stroke="#15803D" strokeWidth="1.6" fill="none" />
      <path d="M11 4 Q15 8 9 13 Q4 16 2 14 Q8 11 9 6 Z" fill="#DC2626" />
    </svg>
  );
}
