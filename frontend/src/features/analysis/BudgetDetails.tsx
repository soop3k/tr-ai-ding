import type { components } from "../../generated/api";

type Budget = components["schemas"]["LLMBudget"];

export function usd(value: string | null | undefined) {
  return value == null ? "Nieznany" : `${value} USD`;
}

export function BudgetDetails({ budget }: { budget: Budget }) {
  return (
    <details className="result-block">
      <summary>Budżet AI (USD)</summary>
      <div className="table-wrap">
        <table>
          <caption className="sr-only">Dzienny i miesięczny budżet AI</caption>
          <thead>
            <tr>
              <th scope="col">Okres (UTC)</th>
              <th scope="col">Limit</th>
              <th scope="col">Wydano</th>
              <th scope="col">Zarezerwowano</th>
              <th scope="col">Nierozliczone</th>
              <th scope="col">Pozostało</th>
            </tr>
          </thead>
          <tbody>
            {(
              [
                ["Dzienny", budget.daily],
                ["Miesięczny", budget.monthly],
              ] as const
            ).map(([name, period]) => (
              <tr key={name}>
                <th scope="row">
                  {name} ·{" "}
                  <time dateTime={period.starts_on}>{period.starts_on}</time>
                </th>
                <td>{usd(period.limit_usd)}</td>
                <td>{usd(period.spent_usd)}</td>
                <td>{usd(period.reserved_usd)}</td>
                <td>{usd(period.uncertain_usd)}</td>
                <td>{usd(period.remaining_usd)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="muted">
        Nierozliczone środki są uwzględniane w limicie; nie są potwierdzonym
        kosztem.
      </p>
    </details>
  );
}
