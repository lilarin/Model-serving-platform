import type { UsageCostReport } from "./types";

export function utcDayOffset(offset: number): string {
  const day = new Date();
  day.setUTCDate(day.getUTCDate() + offset);
  return day.toISOString().slice(0, 10);
}

export function monthOffsetStart(offset: number): string {
  const today = new Date();
  return new Date(Date.UTC(today.getUTCFullYear(), today.getUTCMonth() + offset, 1)).toISOString().slice(0, 10);
}

function dateRange(start: string, end: string): string[] {
  if (!start || !end || start > end) return [];
  const days: string[] = [];
  const cursor = new Date(`${start}T12:00:00Z`);
  const last = new Date(`${end}T12:00:00Z`);
  while (cursor <= last) {
    days.push(cursor.toISOString().slice(0, 10));
    cursor.setUTCDate(cursor.getUTCDate() + 1);
  }
  return days;
}

export type UsageChartBucket = { date: string; label: string; values: Record<string, number> };

export function usageChartBuckets(report: UsageCostReport | null, start: string, end: string, period: string): UsageChartBucket[] {
  const days = dateRange(start, end);
  const buckets = new Map<string, { date: string; days: string[] }>();
  days.forEach((day, index) => {
    const key = period === "7" ? day : period === "180" || period === "365" ? day.slice(0, 7) : String(Math.floor(index / 7));
    const bucket = buckets.get(key);
    if (bucket) bucket.days.push(day);
    else buckets.set(key, { date: day, days: [day] });
  });
  return Array.from(buckets.values(), ({ date, days: bucketDays }) => {
    const values: Record<string, number> = {};
    for (const series of report?.series ?? []) {
      const costs = new Map(series.points.map((point) => [point.day, Number(point.charged_eur)]));
      values[series.deployment_id] = bucketDays.reduce((sum, day) => sum + (costs.get(day) ?? 0), 0);
    }
    const format = period === "180" || period === "365"
      ? { month: "short" } as const
      : { day: "2-digit", month: "short" } as const;
    const label = new Date(`${date}T12:00:00Z`).toLocaleDateString(undefined, { ...format, timeZone: "UTC" });
    return { date, label, values };
  });
}

