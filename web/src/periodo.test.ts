import { describe, expect, it } from "vitest";
import { periodo } from "./periodo";

describe("periodo", () => {
  it("dia, semana de segunda a domingo, mês e ano", () => {
    expect(periodo("dia", "2026-12-26")).toEqual(["2026-12-26", "2026-12-26"]);
    expect(periodo("semana", "2026-12-27")).toEqual(["2026-12-21", "2026-12-27"]); // domingo
    expect(periodo("semana", "2026-12-29")).toEqual(["2026-12-28", "2027-01-03"]); // vira o ano
    expect(periodo("mes", "2028-02-10")).toEqual(["2028-02-01", "2028-02-29"]); // bissexto
    expect(periodo("ano", "2026-07-04")).toEqual(["2026-01-01", "2026-12-31"]);
  });
});
