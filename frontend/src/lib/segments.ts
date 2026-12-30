import { riskColor } from "./risk";
import type { Checkpoint, Point, Route } from "./types";

/** Splits a route line where its checkpoints' risk changes, for coloring. */
export function riskSegments(route: Route): { points: Point[]; color: string }[] {
  const { geometry, checkpoints } = route;
  const miles = [0];
  for (let i = 1; i < geometry.length; i++) {
    miles.push(miles[i - 1] + flatDistance(geometry[i - 1], geometry[i]));
  }
  const scale = checkpoints[checkpoints.length - 1].mile / (miles[miles.length - 1] || 1);

  const segments: { points: Point[]; color: string }[] = [];
  let index = 1;
  let current: Point[] = [geometry[0]];
  checkpoints.forEach((checkpoint, i) => {
    const isLast = i === checkpoints.length - 1;
    while (index < geometry.length && (isLast || miles[index] * scale < checkpoint.to_mile)) {
      current.push(geometry[index++]);
    }
    if (!isLast && index < geometry.length) {
      const start = miles[index - 1] * scale;
      const share = (checkpoint.to_mile - start) / (miles[index] * scale - start);
      current.push(between(geometry[index - 1], geometry[index], share));
    }
    const color = riskColor(checkpoint.risk);
    const previous = segments[segments.length - 1];
    if (previous?.color === color) previous.points.push(...current.slice(1));
    else segments.push({ points: current, color });
    current = [current[current.length - 1]];
  });
  return segments;
}

/** Where the truck is at a moment, or null once it has arrived. */
export function truckPosition(checkpoints: Checkpoint[], moment: number): Point | null {
  const next = checkpoints.findIndex((checkpoint) => Date.parse(checkpoint.eta) >= moment);
  if (next === -1) return null;
  if (next === 0) return checkpoints[0].point;
  const [a, b] = [checkpoints[next - 1], checkpoints[next]];
  const share = (moment - Date.parse(a.eta)) / (Date.parse(b.eta) - Date.parse(a.eta));
  return between(a.point, b.point, share);
}

const between = (a: Point, b: Point, share: number): Point => [
  a[0] + (b[0] - a[0]) * share,
  a[1] + (b[1] - a[1]) * share,
];

// Close enough for dividing up one line; the server measures real distances.
const flatDistance = (a: Point, b: Point) =>
  Math.hypot(b[0] - a[0], (b[1] - a[1]) * Math.cos((a[0] * Math.PI) / 180));
