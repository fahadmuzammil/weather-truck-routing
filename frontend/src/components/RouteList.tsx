import { formatDuration, formatMiles, formatTime } from "../lib/format";
import { RISKS, riskColor, riskLabel } from "../lib/risk";
import type { Plan, Route } from "../lib/types";

interface Props {
  plan: Plan;
  selectedId: string;
  onSelect: (id: string) => void;
}

export function RouteList({ plan, selectedId, onSelect }: Props) {
  const { recommendation } = plan;
  const ranked = recommendation.ranking.map((id) => plan.routes.find((r) => r.id === id)!);
  return (
    <section aria-label="Routes">
      <p className={recommendation.travel_advised ? "advice" : "advice stop"} role="status">
        {recommendation.reason}
      </p>
      <ul className="routes">
        {ranked.map((route) => (
          <li key={route.id}>
            <RouteCard
              route={route}
              selected={route.id === selectedId}
              tag={
                route.id !== recommendation.route_id
                  ? null
                  : recommendation.travel_advised
                    ? "Recommended"
                    : "Least risk"
              }
              onSelect={() => onSelect(route.id)}
            />
          </li>
        ))}
      </ul>
      {plan.routes.length < 3 && (
        <p className="note">Only {plan.routes.length} practical route(s) found for this trip.</p>
      )}
    </section>
  );
}

function RouteCard(props: {
  route: Route;
  selected: boolean;
  tag: string | null;
  onSelect: () => void;
}) {
  const { name, arrival, summary } = props.route;
  const present = RISKS.filter((risk) => summary.miles_by_level[risk.name] > 0);
  return (
    <button
      type="button" className="route" aria-pressed={props.selected} onClick={props.onSelect}
    >
      <span className="route-head">
        <strong>{name}</strong>
        {props.tag && <span className="tag">{props.tag}</span>}
      </span>
      <span className="route-time">
        {formatDuration(summary.duration_seconds)}
        <small>{formatMiles(summary.distance_miles)}</small>
      </span>
      <span className="risk-bar" aria-hidden="true">
        {present.map(({ name: level, color }) => (
          <span key={level} style={{ flexGrow: summary.miles_by_level[level], background: color }} />
        ))}
      </span>
      <span className="route-foot">
        {present.map(({ name: level, label }) => (
          <span key={level}>
            <i style={{ background: riskColor(level) }} />
            {label} {formatMiles(summary.miles_by_level[level])}
          </span>
        ))}
      </span>
      <span className="route-foot">
        Arrives {formatTime(arrival)}. Worst: {riskLabel(summary.worst_risk).toLowerCase()}, average{" "}
        {summary.average_risk.toFixed(2)} of 4.
      </span>
    </button>
  );
}
