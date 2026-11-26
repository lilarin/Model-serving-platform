import { formatEurParts } from "../formatting";

export function EurAmount({ value, maximumFractionDigits = 6 }: {
  value: string | number;
  maximumFractionDigits?: number;
}) {
  return <span className="eur-amount">{formatEurParts(value, maximumFractionDigits).map((part, index) =>
    part.type === "decimal" || part.type === "fraction"
      ? <span className="eur-fraction" key={index}>{part.value}</span>
      : part.value,
  )}</span>;
}
