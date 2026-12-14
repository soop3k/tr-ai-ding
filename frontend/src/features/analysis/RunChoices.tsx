import type { components } from "../../generated/api";
import { roles } from "../monitoring/monitoringLabels";

type Config = components["schemas"]["AIConfiguration"];
type Role = components["schemas"]["AIRole"];
type Override = components["schemas"]["AIModelOverride"];
type Draft = { route: string; temperature: string; tokens: string };

export const defaultRoles: Role[] = ["technical", "fundamental", "synthesis"];
const defaultDraft: Draft = { route: "", temperature: "", tokens: "" };

const defaultReady = (config?: Config) =>
  config?.ready_agents ?? (config?.status === "READY" ? config.agents : []);

export function hasRunnableRoute(config?: Config) {
  return (
    defaultReady(config).length > 0 ||
    !!config?.models.some(
      ({ override_allowed, available }) =>
        override_allowed && available !== false,
    )
  );
}

export function prepareRunChoices(
  selected: Role[],
  drafts: Partial<Record<Role, Draft>>,
  config: Config | undefined,
): {
  value: { agents?: Role[]; model_overrides?: Partial<Record<Role, Override>> };
  error?: string;
} {
  if (
    !selected.length ||
    selected.some((role) => !config?.agents.includes(role)) ||
    (selected.includes("synthesis") &&
      (!selected.includes("technical") || !selected.includes("fundamental")))
  )
    return {
      value: {},
      error: "Wybierz co najmniej jednego agenta. Synteza wymaga obu analiz.",
    };

  const overrides: Partial<Record<Role, Override>> = {};
  for (const role of selected) {
    const draft = drafts[role];
    if (!draft?.route) {
      if (!defaultReady(config).includes(role))
        return {
          value: {},
          error: `Brak domyślnej trasy: ${roles[role]}. Wybierz dozwoloną trasę lub odznacz agenta.`,
        };
      continue;
    }
    const model = config?.models.find(
      ({ alias, override_allowed, available }) =>
        alias === draft.route && override_allowed && available !== false,
    );
    if (!model)
      return { value: {}, error: "Wybrana trasa nie jest już dozwolona." };
    const temperature =
      draft.temperature === "" ? undefined : Number(draft.temperature);
    const tokens = draft.tokens === "" ? undefined : Number(draft.tokens);
    if (
      (temperature !== undefined &&
        (!Number.isFinite(temperature) ||
          temperature < 0 ||
          temperature > 2)) ||
      (tokens !== undefined &&
        (!Number.isInteger(tokens) ||
          tokens < 1 ||
          tokens > model.max_output_tokens))
    )
      return {
        value: {},
        error: "Sprawdź zakres temperatury i limit tokenów wybranej trasy.",
      };
    overrides[role] = {
      route: model.alias,
      ...(temperature === undefined ? {} : { temperature }),
      ...(tokens === undefined ? {} : { max_output_tokens: tokens }),
    };
  }
  return {
    value: {
      ...(defaultRoles.every((role) => selected.includes(role))
        ? {}
        : { agents: selected }),
      ...(Object.keys(overrides).length ? { model_overrides: overrides } : {}),
    },
  };
}

export function RunChoices({
  config,
  disabled,
  selected,
  drafts,
  setSelected,
  setDraft,
  error,
}: {
  config: Config;
  disabled: boolean;
  selected: Role[];
  drafts: Partial<Record<Role, Draft>>;
  setSelected: (roles: Role[]) => void;
  setDraft: (role: Role, draft: Draft) => void;
  error?: string;
}) {
  const available = config.models.filter(
    ({ override_allowed, available }) =>
      override_allowed && available !== false,
  );
  const canSynthesize =
    selected.includes("technical") && selected.includes("fundamental");
  return (
    <details className="result-block">
      <summary>Agenci i modele tego uruchomienia</summary>
      <p className="muted">
        Wybór dotyczy tylko tego zadania. Bez nadpisania stosowane są domyślne
        ustawienia serwera.
      </p>
      <fieldset disabled={disabled}>
        <legend>Zakres i parametry AI</legend>
        {config.agents.map((role) => {
          const label = roles[role];
          const checked = selected.includes(role);
          const draft = drafts[role] ?? defaultDraft;
          const model = available.find(({ alias }) => alias === draft.route);
          return (
            <div key={role} className="indicator-row">
              <label>
                <input
                  type="checkbox"
                  checked={checked}
                  disabled={role === "synthesis" && !canSynthesize}
                  onChange={(event) => {
                    const next = new Set(selected);
                    if (event.target.checked) next.add(role);
                    else {
                      next.delete(role);
                      if (role !== "synthesis") next.delete("synthesis");
                    }
                    setSelected(
                      config.agents.filter((allowed) => next.has(allowed)),
                    );
                  }}
                />{" "}
                {label}
              </label>
              {checked && (available.length > 0 || draft.route) && (
                <div className="parameter-row">
                  <label>
                    Trasa: {label}
                    <select
                      value={draft.route}
                      onChange={(event) =>
                        setDraft(role, {
                          ...defaultDraft,
                          route: event.target.value,
                        })
                      }
                    >
                      <option value="">Domyślna</option>
                      {draft.route && !model && (
                        <option value={draft.route} disabled>
                          Trasa już niedostępna
                        </option>
                      )}
                      {available.map((route) => (
                        <option key={route.alias} value={route.alias}>
                          {route.alias} · {route.model}
                        </option>
                      ))}
                    </select>
                  </label>
                  {model && (
                    <>
                      <label>
                        Temperatura: {label}
                        <input
                          type="number"
                          step="any"
                          min={0}
                          max={2}
                          placeholder={String(model.temperature)}
                          value={draft.temperature}
                          onChange={(event) =>
                            setDraft(role, {
                              ...draft,
                              temperature: event.target.value,
                            })
                          }
                        />
                      </label>
                      <label>
                        Limit tokenów: {label}
                        <input
                          type="number"
                          step={1}
                          min={1}
                          max={model.max_output_tokens}
                          placeholder={String(model.max_output_tokens)}
                          value={draft.tokens}
                          onChange={(event) =>
                            setDraft(role, {
                              ...draft,
                              tokens: event.target.value,
                            })
                          }
                        />
                      </label>
                    </>
                  )}
                </div>
              )}
            </div>
          );
        })}
        {!canSynthesize && (
          <p className="muted">
            Synteza wymaga agenta technicznego i fundamentalnego.
          </p>
        )}
        {error && <p role="status">{error}</p>}
      </fieldset>
    </details>
  );
}

export type RunOverrideDraft = Draft;
