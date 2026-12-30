import L from "leaflet";

import { SCORE_COLORS, scoreIndex } from "./risk";
import type { Heatmap, Metric } from "./types";

const CELL = 6; // screen pixels per heatmap cell; the browser smooths the upscale
const MARGIN = 0.25; // extra canvas around the map, so short pans show no edge
const MAX_ALPHA = 165;

/**
 * Colors the trip corridor by forecast severity.
 *
 * The slow part, working out how strongly each forecast point affects each cell,
 * runs only when the map moves. Moving the slider just re-weighs those cells, so it
 * keeps up with the pointer.
 */
export class HeatmapLayer extends L.Layer {
  private canvas = document.createElement("canvas");
  private context = this.canvas.getContext("2d")!;
  private image: ImageData | null = null;
  private frame = 0;
  private hour = 0;
  private metric: Metric = "overall";

  // One entry for each (cell, forecast point) pair within reach.
  private entryCell = new Uint32Array(0);
  private entryPoint = new Uint16Array(0);
  private entryWeight = new Float32Array(0);
  private entries = 0;
  private cellWeight = new Float32Array(0);
  private cellAlpha = new Uint8ClampedArray(0);
  private cellTotal = new Float32Array(0);
  private values: Float32Array;

  constructor(private heatmap: Heatmap) {
    super();
    this.values = new Float32Array(heatmap.points.length);
    this.canvas.className = "heatmap leaflet-zoom-hide";
  }

  onAdd(map: L.Map) {
    map.getPane("heatmap")!.appendChild(this.canvas);
    map.on("moveend zoomend resize", this.rebuild, this);
    this.rebuild();
    return this;
  }

  onRemove(map: L.Map) {
    cancelAnimationFrame(this.frame);
    map.off("moveend zoomend resize", this.rebuild, this);
    this.canvas.remove();
    return this;
  }

  setView(hour: number, metric: Metric) {
    this.hour = hour;
    this.metric = metric;
    cancelAnimationFrame(this.frame);
    this.frame = requestAnimationFrame(() => this.draw());
  }

  private rebuild() {
    const map = this._map;
    const size = map.getSize();
    const margin = size.multiplyBy(MARGIN);
    const width = Math.ceil((size.x + margin.x * 2) / CELL);
    const height = Math.ceil((size.y + margin.y * 2) / CELL);
    if (!width || !height) return;

    this.canvas.width = width;
    this.canvas.height = height;
    this.canvas.style.width = `${width * CELL}px`;
    this.canvas.style.height = `${height * CELL}px`;
    L.DomUtil.setPosition(
      this.canvas,
      map.containerPointToLayerPoint(L.point(-margin.x, -margin.y)),
    );
    this.image = this.context.createImageData(width, height);

    const cells = width * height;
    this.cellWeight = new Float32Array(cells);
    this.cellTotal = new Float32Array(cells);
    this.cellAlpha = new Uint8ClampedArray(cells);
    const reach = new Float32Array(cells);
    this.entries = 0;

    this.heatmap.points.forEach(({ point }, index) => {
      const at = map.latLngToContainerPoint(point).add(margin).divideBy(CELL);
      const metersPerPixel =
        (40_075_016 * Math.cos((point[0] * Math.PI) / 180)) / 2 ** (map.getZoom() + 8);
      const radius = (this.heatmap.radius_miles * 1609.344) / metersPerPixel / CELL;
      const left = Math.max(0, Math.ceil(at.x - radius));
      const right = Math.min(width - 1, Math.floor(at.x + radius));
      const top = Math.max(0, Math.ceil(at.y - radius));
      const bottom = Math.min(height - 1, Math.floor(at.y + radius));
      for (let y = top; y <= bottom; y++) {
        for (let x = left; x <= right; x++) {
          const share = ((x - at.x) ** 2 + (y - at.y) ** 2) / radius ** 2;
          if (share >= 1) continue;
          const falloff = (1 - share) ** 2;
          const cell = y * width + x;
          const weight = falloff / (share + 0.02);
          this.addEntry(cell, index, weight);
          this.cellWeight[cell] += weight;
          reach[cell] = Math.max(reach[cell], falloff);
        }
      }
    });
    for (let cell = 0; cell < cells; cell++) {
      this.cellAlpha[cell] = Math.min(1, reach[cell] * 2.2) * MAX_ALPHA;
    }
    this.draw();
  }

  private addEntry(cell: number, point: number, weight: number) {
    if (this.entries === this.entryCell.length) {
      const capacity = Math.max(4096, this.entries * 2);
      const grow = <T extends Uint32Array | Uint16Array | Float32Array>(old: T, next: T) => {
        next.set(old);
        return next;
      };
      this.entryCell = grow(this.entryCell, new Uint32Array(capacity));
      this.entryPoint = grow(this.entryPoint, new Uint16Array(capacity));
      this.entryWeight = grow(this.entryWeight, new Float32Array(capacity));
    }
    this.entryCell[this.entries] = cell;
    this.entryPoint[this.entries] = point;
    this.entryWeight[this.entries++] = weight;
  }

  private draw() {
    if (!this.image) return;
    const before = Math.floor(this.hour);
    const after = Math.min(this.heatmap.hours, before + 1);
    const share = this.hour - before;
    this.heatmap.points.forEach(({ scores }, i) => {
      const hourly = scores[this.metric];
      this.values[i] = hourly[before] + (hourly[after] - hourly[before]) * share;
    });

    const { cellTotal, cellWeight, cellAlpha, entryCell, entryPoint, entryWeight, values } = this;
    cellTotal.fill(0);
    for (let i = 0; i < this.entries; i++) {
      cellTotal[entryCell[i]] += entryWeight[i] * values[entryPoint[i]];
    }
    const pixels = this.image.data;
    for (let cell = 0; cell < cellTotal.length; cell++) {
      const alpha = cellAlpha[cell];
      pixels[cell * 4 + 3] = alpha;
      if (!alpha) continue;
      const color = scoreIndex(cellTotal[cell] / cellWeight[cell]);
      pixels[cell * 4] = SCORE_COLORS[color];
      pixels[cell * 4 + 1] = SCORE_COLORS[color + 1];
      pixels[cell * 4 + 2] = SCORE_COLORS[color + 2];
    }
    this.context.putImageData(this.image, 0, 0);
  }
}
