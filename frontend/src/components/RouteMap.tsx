import L from "leaflet";
import { useEffect, useRef } from "react";

import { formatTime } from "../lib/format";
import { HeatmapLayer } from "../lib/heatmapLayer";
import { riskColor, riskLabel } from "../lib/risk";
import { riskSegments, truckPosition } from "../lib/segments";
import type { Checkpoint, Metric, Plan } from "../lib/types";
import { explain } from "./CheckpointTable";

interface Props {
  plan: Plan | null;
  selectedId: string;
  hour: number;
  metric: Metric;
  onSelect: (id: string) => void;
}

export function RouteMap({ plan, selectedId, hour, metric, onSelect }: Props) {
  const container = useRef<HTMLDivElement>(null);
  const map = useRef<L.Map | null>(null);
  const heatmap = useRef<HeatmapLayer | null>(null);
  const truck = useRef<L.CircleMarker | null>(null);

  useEffect(() => {
    const instance = L.map(container.current!, { preferCanvas: true }).setView([39.5, -98.35], 4);
    // Keep the weather under the routes.
    instance.createPane("heatmap").style.zIndex = "350";
    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
      maxZoom: 18,
      attribution:
        '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors, ' +
        'weather by <a href="https://open-meteo.com/">Open-Meteo</a>',
    }).addTo(instance);
    map.current = instance;

    const observer = new ResizeObserver(() => instance.invalidateSize());
    observer.observe(container.current!);
    return () => {
      observer.disconnect();
      instance.remove();
      map.current = null;
    };
  }, []);

  useEffect(() => {
    if (!plan || !map.current) return;
    const points = plan.routes.flatMap((route) => route.geometry);
    map.current.fitBounds(L.latLngBounds(points), { padding: [40, 40] });
    const layer = new HeatmapLayer(plan.heatmap);
    layer.addTo(map.current);
    heatmap.current = layer;
    return () => {
      layer.remove();
      heatmap.current = null;
    };
  }, [plan]);

  useEffect(() => heatmap.current?.setView(hour, metric), [plan, hour, metric]);

  useEffect(() => {
    if (!plan || !map.current) return;
    const group = L.layerGroup().addTo(map.current);
    for (const route of plan.routes) {
      if (route.id === selectedId) continue;
      L.polyline(route.geometry, { color: "#fff", weight: 7, interactive: false }).addTo(group);
      L.polyline(route.geometry, { color: "#5d6f82", weight: 4 })
        .bindTooltip(`${route.name}. Select this route.`, { sticky: true })
        .on("click", () => onSelect(route.id))
        .addTo(group);
    }
    const selected = plan.routes.find((route) => route.id === selectedId);
    if (selected) {
      L.polyline(selected.geometry, { color: "#10263c", weight: 10, interactive: false }).addTo(group);
      for (const { points, color } of riskSegments(selected)) {
        L.polyline(points, { color, weight: 6, interactive: false }).addTo(group);
      }
      for (const checkpoint of selected.checkpoints) {
        L.circleMarker(checkpoint.point, {
          radius: 5,
          color: "#10263c",
          weight: 1.5,
          fillColor: riskColor(checkpoint.risk),
          fillOpacity: 1,
        })
          .bindPopup(() => checkpointPopup(checkpoint))
          .addTo(group);
      }
      truck.current = L.circleMarker(selected.checkpoints[0].point, {
        radius: 9,
        color: "#10263c",
        weight: 3,
        fillColor: "#fff",
        fillOpacity: 1,
      })
        .bindTooltip("Truck position at the slider time")
        .addTo(group);
    }
    return () => {
      group.remove();
      truck.current = null;
    };
  }, [plan, selectedId, onSelect]);

  useEffect(() => {
    const route = plan?.routes.find(({ id }) => id === selectedId);
    if (!plan || !route || !truck.current) return;
    const moment = Date.parse(plan.heatmap.start) + hour * 3_600_000;
    const last = route.checkpoints[route.checkpoints.length - 1].point;
    truck.current.setLatLng(truckPosition(route.checkpoints, moment) ?? last);
  }, [plan, selectedId, hour]);

  return <div ref={container} className="map" aria-label="Route map" />;
}

function checkpointPopup(checkpoint: Checkpoint) {
  const element = document.createElement("div");
  const title = document.createElement("strong");
  title.textContent = `Mile ${Math.round(checkpoint.mile)}: ${riskLabel(checkpoint.risk)}`;
  element.append(title);
  const reason = explain(checkpoint);
  for (const line of [
    ...(reason ? [`Cause: ${reason}`] : []),
    `ETA ${formatTime(checkpoint.eta)}`,
    `Wind ${checkpoint.wind_mph} mph, gusts ${checkpoint.gust_mph} mph`,
    `Rain ${checkpoint.rain_in_hr} in/hr, snow ${checkpoint.snow_in_hr} in/hr`,
  ]) {
    const row = document.createElement("div");
    row.textContent = line;
    element.append(row);
  }
  return element;
}
