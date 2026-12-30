import type { RiskName } from "./types";

export const RISKS: { name: RiskName; label: string; color: string }[] = [
  { name: "LOW", label: "Low", color: "#2f9e78" },
  { name: "MODERATE", label: "Moderate", color: "#e6b422" },
  { name: "HIGH", label: "High", color: "#ec7a2c" },
  { name: "SEVERE", label: "Severe", color: "#cf2e3c" },
  { name: "NO_TRAVEL", label: "No travel", color: "#5b1a63" },
];

const byName = Object.fromEntries(RISKS.map((risk) => [risk.name, risk]));

export const riskLabel = (name: RiskName) => byName[name].label;
export const riskColor = (name: RiskName) => byName[name].color;

const STEPS_PER_LEVEL = 32;

/** Colors for scores 0 to 4, blended between levels. Three bytes per entry. */
export const SCORE_COLORS = (() => {
  const colors = RISKS.map(({ color }) =>
    [1, 3, 5].map((i) => Number.parseInt(color.slice(i, i + 2), 16)),
  );
  const table = new Uint8ClampedArray((4 * STEPS_PER_LEVEL + 1) * 3);
  for (let step = 0; step <= 4 * STEPS_PER_LEVEL; step++) {
    const level = Math.min(3, Math.floor(step / STEPS_PER_LEVEL));
    // Hold each level's own color for most of its range, then blend into the next.
    const share = step / STEPS_PER_LEVEL - level;
    const blend = Math.max(0, (share - 0.6) / 0.4);
    for (let c = 0; c < 3; c++) {
      table[step * 3 + c] = colors[level][c] + (colors[level + 1][c] - colors[level][c]) * blend;
    }
  }
  return table;
})();

export const scoreIndex = (score: number) => Math.round(score * STEPS_PER_LEVEL) * 3;
