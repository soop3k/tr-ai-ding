import type { components } from "../../generated/api";
import { StatusBadge as Badge } from "../../shared/StatusBadge";

type Health = components["schemas"]["Health"];

const componentNames = [
  "api",
  "database",
  "kafka",
  "worker",
  "outbox",
  "telemetry",
];

export function HealthCards({ value }: { value: Health | null }) {
  return (
    <div className="health-grid" aria-label="Component health">
      {componentNames.map((name) => {
        const item = value?.components?.find(
          (component) => component.name.toLowerCase() === name,
        );
        return (
          <article className="health-component" key={name}>
            <div>
              <strong>
                {name === "api"
                  ? "REST API"
                  : name.charAt(0).toUpperCase() + name.slice(1)}
              </strong>
              <Badge status={item?.status ?? "UNKNOWN"} />
            </div>
            <small>
              {item?.detail ?? "Brak szczegółów."} ·{" "}
              {item?.checked_at ?? value?.checked_at ?? "—"}
            </small>
          </article>
        );
      })}
    </div>
  );
}
