export type TipoPeriodo = "dia" | "semana" | "mes" | "ano";

const iso = (d: Date) =>
  `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;

/** Primeiro e último dia do período que contém `base` (semana de segunda a domingo). */
export function periodo(tipo: TipoPeriodo, base: string): [string, string] {
  const d = new Date(`${base}T12:00:00`);
  const [a, m] = [d.getFullYear(), d.getMonth()];
  if (tipo === "semana") {
    const seg = new Date(d);
    seg.setDate(d.getDate() - ((d.getDay() + 6) % 7));
    const dom = new Date(seg);
    dom.setDate(seg.getDate() + 6);
    return [iso(seg), iso(dom)];
  }
  if (tipo === "mes") return [iso(new Date(a, m, 1, 12)), iso(new Date(a, m + 1, 0, 12))];
  if (tipo === "ano") return [`${a}-01-01`, `${a}-12-31`];
  return [base, base];
}
