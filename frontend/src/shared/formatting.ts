const locale = "en";

export function formatEur(value: string | number, maximumFractionDigits = 6): string {
  return formatEurParts(value, maximumFractionDigits).map((part) => part.value).join("");
}

export function formatEurParts(value: string | number, maximumFractionDigits = 6): Intl.NumberFormatPart[] {
  return new Intl.NumberFormat(locale, {
    style: "currency",
    currency: "EUR",
    minimumFractionDigits: 2,
    maximumFractionDigits,
  }).formatToParts(Number(value));
}


export function formatDate(value: string): string {
  return new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" }).format(new Date(value));
}
