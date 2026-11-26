import { EurAmount } from "../../shared/components/EurAmount";
import type { EurLedgerEntry } from "./types";

export function LedgerAmount({ entry }: { entry: EurLedgerEntry }) {
  if (entry.kind === "reservation") return <EurAmount value={entry.reserved_delta_eur} />;
  if (entry.kind === "release") return <>+<EurAmount value={entry.available_delta_eur} /></>;
  if (entry.kind === "settlement") return <>−<EurAmount value={Math.abs(Number(entry.amount_eur))} /></>;
  return <>+<EurAmount value={entry.amount_eur} /></>;
}
