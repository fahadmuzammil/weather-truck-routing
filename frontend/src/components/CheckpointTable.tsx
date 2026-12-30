import { formatShortTime } from "../lib/format";
import { riskColor, riskLabel } from "../lib/risk";
import type { Checkpoint, Route } from "../lib/types";

export function CheckpointTable({ route }: { route: Route }) {
  return (
    <section aria-label="Checkpoints">
      <h2>Checkpoints, {route.name.replace(/^Via/, "via")}</h2>
      <div className="table-scroll">
        <table>
          <thead>
            <tr>
              <th>Mile</th>
              <th>ETA</th>
              <th>Wind</th>
              <th>Rain</th>
              <th>Snow</th>
              <th>Risk</th>
            </tr>
          </thead>
          <tbody>
            {route.checkpoints.map((checkpoint) => (
              <tr key={checkpoint.mile}>
                <td>{Math.round(checkpoint.mile)}</td>
                <td className="eta">{formatShortTime(checkpoint.eta)}</td>
                <td>{Math.round(checkpoint.wind_mph)}</td>
                <td>{checkpoint.rain_in_hr.toFixed(2)}</td>
                <td>{checkpoint.snow_in_hr.toFixed(1)}</td>
                <td className="risk-cell">
                  <i style={{ background: riskColor(checkpoint.risk) }} />
                  {riskLabel(checkpoint.risk)}
                  <small>{explain(checkpoint)}</small>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="note">Wind in mph. Rain and snow in inches per hour.</p>
    </section>
  );
}

export function explain({ causes, raised_by_load }: Checkpoint) {
  if (!causes.length) return "";
  return causes.join(" and ") + (raised_by_load ? ", raised for load" : "");
}
