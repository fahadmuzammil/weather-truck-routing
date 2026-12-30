export type RiskName = "LOW" | "MODERATE" | "HIGH" | "SEVERE" | "NO_TRAVEL";
export type Metric = "overall" | "wind" | "rain" | "snow";
export type Point = [lat: number, lon: number];

export interface Checkpoint {
  mile: number;
  point: Point;
  eta: string;
  covers_miles: number;
  from_mile: number;
  to_mile: number;
  risk: RiskName;
  causes: string[];
  raised_by_load: boolean;
  wind_mph: number;
  gust_mph: number;
  rain_in_hr: number;
  snow_in_hr: number;
}

export interface Route {
  id: string;
  name: string;
  geometry: Point[];
  arrival: string;
  checkpoints: Checkpoint[];
  summary: {
    distance_miles: number;
    duration_seconds: number;
    miles_by_level: Record<RiskName, number>;
    average_risk: number;
    worst_risk: RiskName;
    max_wind_mph: number;
    max_rain_in_hr: number;
    max_snow_in_hr: number;
  };
}

export interface Heatmap {
  start: string;
  hours: number;
  radius_miles: number;
  points: { point: Point; scores: Record<Metric, number[]> }[];
}

export interface Plan {
  trip: {
    origin: { name: string; point: Point };
    destination: { name: string; point: Point };
    departure: string;
    load_lb: number;
    interval_miles: number;
  };
  recommendation: {
    route_id: string;
    ranking: string[];
    travel_advised: boolean;
    reason: string;
  };
  routes: Route[];
  heatmap: Heatmap;
}

export interface TripInput {
  origin: string;
  destination: string;
  departure: string;
  load_lb: number;
  interval_miles: number;
}
