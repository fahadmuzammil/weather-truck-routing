import { useEffect, useRef, useState } from "react";

import { formatTime } from "../lib/format";
import { RISKS } from "../lib/risk";
import type { Heatmap, Metric } from "../lib/types";

interface Props {
  heatmap: Heatmap;
  hour: number;
  metric: Metric;
  onHour: (hour: number) => void;
  onMetric: (metric: Metric) => void;
}

const METRICS: [Metric, string][] = [
  ["overall", "All"],
  ["wind", "Wind"],
  ["rain", "Rain"],
  ["snow", "Snow"],
];
const HOURS_PER_SECOND = 4;

export function ForecastBar({ heatmap, hour, metric, onHour, onMetric }: Props) {
  const [playing, setPlaying] = useState(false);
  const latest = useRef(hour);
  latest.current = hour;

  useEffect(() => setPlaying(false), [heatmap]);

  useEffect(() => {
    if (!playing) return;
    let frame = 0;
    let previous = performance.now();
    const tick = (now: number) => {
      const next = latest.current + ((now - previous) / 1000) * HOURS_PER_SECOND;
      previous = now;
      onHour(Math.min(next, heatmap.hours));
      if (next >= heatmap.hours) setPlaying(false);
      else frame = requestAnimationFrame(tick);
    };
    frame = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame);
  }, [playing, heatmap, onHour]);

  function togglePlay() {
    if (!playing && hour >= heatmap.hours) onHour(0);
    setPlaying(!playing);
  }

  const moment = Date.parse(heatmap.start) + hour * 3_600_000;
  return (
    <section className="forecast" aria-label="Weather forecast">
      <div className="forecast-row">
        <button type="button" className="play" onClick={togglePlay}>
          {playing ? "Pause" : "Play"}
        </button>
        <div className="forecast-slider">
          <input
            type="range" min={0} max={heatmap.hours} step={0.25} value={hour}
            aria-label="Hours after departure"
            aria-valuetext={`${Math.round(hour)} hours after departure, ${formatTime(moment)}`}
            onChange={(e) => {
              setPlaying(false);
              onHour(Number(e.target.value));
            }}
          />
          <div className="ticks" aria-hidden="true">
            {[0, 12, 24, 36, 48].map((tick) => (
              <span key={tick}>+{tick} h</span>
            ))}
          </div>
        </div>
        <output>
          {formatTime(moment)}
          <small>+{Math.floor(hour)} h after departure</small>
        </output>
      </div>
      <div className="forecast-row">
        <div className="segmented" role="group" aria-label="Weather shown on the map">
          {METRICS.map(([value, label]) => (
            <button
              key={value} type="button" aria-pressed={metric === value}
              onClick={() => onMetric(value)}
            >
              {label}
            </button>
          ))}
        </div>
        <ul className="legend" aria-label="Risk colors">
          {RISKS.map(({ name, label, color }) => (
            <li key={name}>
              <i style={{ background: color }} />
              {label}
            </li>
          ))}
        </ul>
      </div>
    </section>
  );
}
