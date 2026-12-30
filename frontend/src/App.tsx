import { useEffect, useMemo, useRef, useState } from "react";

import { CheckpointTable } from "./components/CheckpointTable";
import { ForecastBar } from "./components/ForecastBar";
import { RouteMap } from "./components/RouteMap";
import { RouteList } from "./components/RouteList";
import { TripForm } from "./components/TripForm";
import { ApiError, planTrip } from "./lib/api";
import type { Metric, Plan, TripInput } from "./lib/types";

export function App() {
  const [plan, setPlan] = useState<Plan | null>(null);
  const [selectedId, setSelectedId] = useState("");
  const [hour, setHour] = useState(0);
  const [metric, setMetric] = useState<Metric>("overall");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);
  const request = useRef<AbortController | null>(null);

  useEffect(() => () => request.current?.abort(), []);

  async function submit(trip: TripInput) {
    request.current?.abort();
    const controller = new AbortController();
    request.current = controller;
    setLoading(true);
    setError(null);
    try {
      const next = await planTrip(trip, controller.signal);
      setPlan(next);
      setSelectedId(next.recommendation.route_id);
      setHour(0);
    } catch (caught) {
      if (controller.signal.aborted) return;
      setError(caught instanceof ApiError ? caught : new ApiError("Something went wrong."));
    }
    if (request.current === controller) setLoading(false);
  }

  const selected = useMemo(
    () => plan?.routes.find((route) => route.id === selectedId) ?? null,
    [plan, selectedId],
  );

  return (
    <div className="app">
      <aside className="panel">
        <h1>Weather-aware truck routing</h1>
        <TripForm loading={loading} error={error} onSubmit={submit} />
        {plan && selected && (
          <div className={loading ? "results stale" : "results"}>
            <RouteList plan={plan} selectedId={selectedId} onSelect={setSelectedId} />
            <CheckpointTable route={selected} />
          </div>
        )}
      </aside>
      <main className="stage">
        <RouteMap
          plan={plan}
          selectedId={selectedId}
          hour={hour}
          metric={metric}
          onSelect={setSelectedId}
        />
        {plan && (
          <ForecastBar
            heatmap={plan.heatmap}
            hour={hour}
            metric={metric}
            onHour={setHour}
            onMetric={setMetric}
          />
        )}
      </main>
    </div>
  );
}
