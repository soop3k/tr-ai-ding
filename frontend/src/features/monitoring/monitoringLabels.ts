import type { components } from "../../generated/api";

export const roles: Record<components["schemas"]["AIRole"], string> = {
  technical: "Techniczny",
  fundamental: "Fundamentalny",
  synthesis: "Synteza",
};

const steps: Record<string, string> = {
  diagnostic_checksum: "Suma kontrolna",
  source_test: "Test źródła",
  market_import: "Import danych",
  technical_data_acquisition: "Sprawdzanie i pobieranie świec",
  technical_calculation: "Obliczenie wskaźników",
  analysis_capture: "Zapis danych wejściowych",
  analysis_technical_calculation: "Obliczenie wskaźników",
  analysis_technical: "Interpretacja techniczna",
  analysis_fundamental: "Analiza fundamentalna",
  analysis_synthesis: "Synteza",
};

export function stepLabel(key: string) {
  return steps[key] ?? key;
}

export function unit(value: number | null | undefined, suffix: string) {
  return value == null ? "—" : `${value.toLocaleString("pl-PL")} ${suffix}`;
}
