import { type FormEvent, type ReactNode, useState } from "react";

import type { ApiError } from "../lib/api";
import { nextHourLocal, timeZoneName } from "../lib/format";
import type { TripInput } from "../lib/types";

interface Props {
  loading: boolean;
  error: ApiError | null;
  onSubmit: (trip: TripInput) => void;
}

const INTERVALS = [10, 25, 50];

export function TripForm({ loading, error, onSubmit }: Props) {
  const [origin, setOrigin] = useState("Denver, CO");
  const [destination, setDestination] = useState("Chicago, IL");
  const [departure, setDeparture] = useState(() => nextHourLocal());
  const [load, setLoad] = useState("38000");
  const [interval, setInterval] = useState(25);

  function submit(event: FormEvent) {
    event.preventDefault();
    onSubmit({
      origin,
      destination,
      departure: new Date(departure).toISOString(),
      load_lb: Number(load),
      interval_miles: interval,
    });
  }

  const fields = error?.fields ?? {};
  return (
    <form className="trip-form" onSubmit={submit}>
      <Field label="Origin" id="origin" error={fields.origin}>
        <input
          id="origin" required maxLength={200} value={origin}
          onChange={(e) => setOrigin(e.target.value)}
        />
      </Field>
      <Field label="Destination" id="destination" error={fields.destination}>
        <input
          id="destination" required maxLength={200} value={destination}
          onChange={(e) => setDestination(e.target.value)}
        />
      </Field>
      <div className="pair">
        <Field label={`Departure (${timeZoneName()})`} id="departure" error={fields.departure}>
          <input
            id="departure" type="datetime-local" required value={departure}
            onChange={(e) => setDeparture(e.target.value)}
          />
        </Field>
        <Field label="Load (lb)" id="load" error={fields.load_lb}>
          <input
            id="load" type="number" required min={1} max={80000} step={1} value={load}
            onChange={(e) => setLoad(e.target.value)}
          />
        </Field>
      </div>
      <fieldset>
        <legend>Check weather every</legend>
        <div className="segmented">
          {INTERVALS.map((miles) => (
            <label key={miles}>
              <input
                type="radio" name="interval" checked={interval === miles}
                onChange={() => setInterval(miles)}
              />
              <span>{miles} mi</span>
            </label>
          ))}
        </div>
      </fieldset>
      <button type="submit" className="primary" disabled={loading}>
        {loading ? "Checking roads and weather…" : "Compare routes"}
      </button>
      {error && (
        <p className="form-error" role="alert">
          {error.message}
        </p>
      )}
    </form>
  );
}

function Field(props: { label: string; id: string; error?: string; children: ReactNode }) {
  return (
    <div className={props.error ? "field invalid" : "field"}>
      <label htmlFor={props.id}>{props.label}</label>
      {props.children}
      {props.error && <p className="field-error">{props.error}</p>}
    </div>
  );
}
