import type { Balance } from "./types";
import { floorBalance } from "./formatting";
import { EurAmount } from "../../shared/components/EurAmount";
import { PanelTitle } from "../../shared/components/PagePrimitives";

export function BalanceSummary({ balance }: { balance: Balance | null }) {
  return <section className="panel balance-panel"><PanelTitle title="Account balance" /><div className="balance-values"><strong>{balance ? <EurAmount value={floorBalance(balance.available_eur)} maximumFractionDigits={3} /> : "—"}</strong><small>available</small></div><p className="muted">The estimated request cost is reserved before inference and adjusted to actual usage after completion.</p></section>;
}
