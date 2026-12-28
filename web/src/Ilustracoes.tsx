// O mascote da casa, em SVG próprio (os ícones dos pratos ficam em Icones.tsx).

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
