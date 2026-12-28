// Ilustrações próprias, em SVG: o mascote e um ícone por categoria do cardápio.
import type { ReactNode } from "react";

export function Mascote({ tamanho = 120, titulo }: { tamanho?: number; titulo?: string }) {
  return (
    <svg width={tamanho} height={tamanho * 0.92} viewBox="-12 30 264 200" role={titulo ? "img" : undefined} aria-hidden={titulo ? undefined : true}>
      {titulo && <title>{titulo}</title>}
      <ellipse cx="120" cy="214" rx="96" ry="10" fill="#000" fillOpacity=".12" />
      <g fill="none" stroke="#C2410C" strokeWidth="8" strokeLinecap="round">
        <path d="M66 158 Q45 148 24 166" /><path d="M174 158 Q195 148 216 166" />
        <path d="M72 172 Q52 162 32 192" /><path d="M168 172 Q188 162 208 192" />
        <path d="M84 184 Q67 174 50 210" /><path d="M156 184 Q173 174 190 210" />
      </g>
      <g fill="none" stroke="#F97316" strokeWidth="11" strokeLinecap="round">
        <path d="M58 142 Q22 140 18 112" /><path d="M182 142 Q218 140 222 112" />
      </g>
      <path d="M14 94 L-6.5 79.7 A25 25 0 1 0 16.2 69.1 Z" fill="#F97316" stroke="#C2410C" strokeWidth="3" strokeLinejoin="round" />
      <path d="M226 94 L223.8 69.1 A25 25 0 1 0 246.5 79.7 Z" fill="#F97316" stroke="#C2410C" strokeWidth="3" strokeLinejoin="round" />
      <g stroke="#C2410C" strokeWidth="5" strokeLinecap="round"><line x1="90" y1="116" x2="72" y2="84" /><line x1="150" y1="116" x2="168" y2="84" /></g>
      <ellipse cx="120" cy="150" rx="74" ry="48" fill="#F97316" stroke="#C2410C" strokeWidth="3" />
      <ellipse cx="120" cy="166" rx="50" ry="22" fill="#FDBA74" fillOpacity=".5" />
      <circle cx="70" cy="74" r="14" fill="#fff" stroke="#C2410C" strokeWidth="3" />
      <circle cx="170" cy="74" r="14" fill="#fff" stroke="#C2410C" strokeWidth="3" />
      <circle cx="73" cy="76" r="6" fill="#0B1F2A" /><circle cx="173" cy="76" r="6" fill="#0B1F2A" />
      <circle cx="75" cy="73" r="2" fill="#fff" /><circle cx="175" cy="73" r="2" fill="#fff" />
      <circle cx="92" cy="160" r="8" fill="#FB7185" fillOpacity=".55" /><circle cx="148" cy="160" r="8" fill="#FB7185" fillOpacity=".55" />
      <path d="M104 158 Q120 174 136 158" fill="none" stroke="#7C2D12" strokeWidth="4" strokeLinecap="round" />
      <g fill="#fff" stroke="#CBD5E1" strokeWidth="2">
        <circle cx="104" cy="82" r="14" /><circle cx="136" cy="82" r="14" /><circle cx="120" cy="72" r="17" />
        <rect x="102" y="86" width="36" height="20" rx="3" />
      </g>
      <rect x="103" y="80" width="34" height="12" fill="#fff" />
      <line x1="104" y1="98" x2="136" y2="98" stroke="#CBD5E1" strokeWidth="2" />
    </svg>
  );
}

const ICONES: Record<string, ReactNode> = {
  // casquinha de siri na concha
  entradas: (
    <>
      <path d="M8 34 Q32 4 56 34 Z" fill="#FDBA74" stroke="#C2410C" strokeWidth="2.5" strokeLinejoin="round" />
      <path d="M32 10 V34 M20 18 L26 34 M44 18 L38 34" stroke="#C2410C" strokeWidth="2" />
      <path d="M6 36 H58 Q56 46 32 46 Q8 46 6 36 Z" fill="#F97316" stroke="#C2410C" strokeWidth="2.5" />
    </>
  ),
  // panela de barro
  moquecas: (
    <>
      <path d="M22 14 Q26 8 22 4 M32 14 Q36 8 32 4 M42 14 Q46 8 42 4" stroke="#94A3B8" strokeWidth="2" fill="none" strokeLinecap="round" />
      <ellipse cx="32" cy="22" rx="24" ry="5" fill="#B45309" stroke="#7C2D12" strokeWidth="2.5" />
      <path d="M8 22 Q8 46 32 46 Q56 46 56 22" fill="#C2410C" stroke="#7C2D12" strokeWidth="2.5" />
      <path d="M2 24 H8 M56 24 H62" stroke="#7C2D12" strokeWidth="4" strokeLinecap="round" />
      <circle cx="24" cy="21" r="2" fill="#22C55E" /><circle cx="38" cy="22" r="2" fill="#FACC15" />
    </>
  ),
  // peixe no prato
  pratos: (
    <>
      <ellipse cx="32" cy="34" rx="28" ry="12" fill="#F8FAFC" stroke="#94A3B8" strokeWidth="2.5" />
      <path d="M14 33 Q26 22 40 33 Q26 44 14 33 Z" fill="#F97316" stroke="#C2410C" strokeWidth="2" />
      <path d="M40 33 L50 26 V40 Z" fill="#F97316" stroke="#C2410C" strokeWidth="2" strokeLinejoin="round" />
      <circle cx="20" cy="31" r="1.6" fill="#0B1F2A" />
    </>
  ),
  // camarão
  porcoes: (
    <>
      <path d="M46 14 Q60 30 44 44 Q30 54 16 44" fill="none" stroke="#F97316" strokeWidth="12" strokeLinecap="round" />
      <path d="M44 20 L50 24 M50 30 L56 32 M46 40 L52 44" stroke="#C2410C" strokeWidth="2" />
      <path d="M16 44 L6 38 M16 44 L8 52" stroke="#C2410C" strokeWidth="3" strokeLinecap="round" />
      <circle cx="44" cy="16" r="2" fill="#0B1F2A" />
      <path d="M46 12 Q40 2 30 4" stroke="#C2410C" strokeWidth="1.5" fill="none" />
    </>
  ),
  // pudim
  sobremesas: (
    <>
      <ellipse cx="32" cy="46" rx="26" ry="5" fill="#E2E8F0" stroke="#94A3B8" strokeWidth="2" />
      <path d="M14 44 L20 18 H44 L50 44 Z" fill="#FDE68A" stroke="#B45309" strokeWidth="2.5" strokeLinejoin="round" />
      <path d="M20 18 H44 L42 26 Q38 22 34 27 Q30 22 26 27 Q23 22 22 26 Z" fill="#92400E" />
    </>
  ),
  // coco com canudo
  bebidas: (
    <>
      <circle cx="30" cy="36" r="18" fill="#65A30D" stroke="#3F6212" strokeWidth="2.5" />
      <ellipse cx="30" cy="22" rx="10" ry="4" fill="#ECFCCB" stroke="#3F6212" strokeWidth="2" />
      <path d="M32 22 L44 4 H52" stroke="#F97316" strokeWidth="3.5" fill="none" strokeLinecap="round" strokeLinejoin="round" />
    </>
  ),
};

export function IconeCategoria({ categoria, tamanho = 56 }: { categoria: string; tamanho?: number }) {
  return (
    <svg width={tamanho} height={tamanho} viewBox="0 0 64 56" aria-hidden="true">
      {ICONES[categoria]}
    </svg>
  );
}

export function Pimenta() {
  return (
    <svg width="12" height="12" viewBox="0 0 16 16" aria-hidden="true">
      <path d="M11 3 Q13 1 14 2" stroke="#15803D" strokeWidth="1.6" fill="none" />
      <path d="M11 4 Q15 8 9 13 Q4 16 2 14 Q8 11 9 6 Z" fill="#DC2626" />
    </svg>
  );
}
