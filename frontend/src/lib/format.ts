const dateTime = new Intl.DateTimeFormat(undefined, {
  weekday: "short",
  month: "short",
  day: "numeric",
  hour: "numeric",
  minute: "2-digit",
});
const shortTime = new Intl.DateTimeFormat(undefined, {
  weekday: "short",
  hour: "numeric",
  minute: "2-digit",
});
const zone = new Intl.DateTimeFormat(undefined, { timeZoneName: "short" });

export const formatTime = (moment: string | number | Date) => dateTime.format(new Date(moment));

export const formatShortTime = (moment: string) => shortTime.format(new Date(moment));

export const timeZoneName = () =>
  zone.formatToParts(new Date()).find((part) => part.type === "timeZoneName")?.value ?? "local time";

export function formatDuration(seconds: number) {
  const minutes = Math.round(seconds / 60);
  return `${Math.floor(minutes / 60)} h ${String(minutes % 60).padStart(2, "0")} min`;
}

export const formatMiles = (miles: number) => `${Math.round(miles).toLocaleString()} mi`;

/** A value for <input type="datetime-local">, rounded up to the next hour. */
export function nextHourLocal(now = new Date()) {
  const next = new Date(now);
  next.setHours(next.getHours() + 1, 0, 0, 0);
  const local = new Date(next.getTime() - next.getTimezoneOffset() * 60_000);
  return local.toISOString().slice(0, 16);
}
