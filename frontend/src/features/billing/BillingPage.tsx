import { useEffect, useState } from "react";
import { getBillingLedger } from "./api";
import type { EurLedgerEntry } from "./types";
import type { Page } from "../../shared/api/types";
import { Spinner } from "../../shared/components/Spinner";
import { Intro, PanelTitle } from "../../shared/components/PagePrimitives";
import { PageControls, PageSizeSelect } from "../../shared/components/Pagination";
import { formatTokenPair, ledgerLabel } from "./formatting";
import { formatDate } from "../../shared/formatting";
import { useBalance } from "./useBalance";
import { LedgerAmount } from "./LedgerAmount";
import { BalanceSummary } from "./BalanceSummary";

export function BillingPage({ apiKey }: { apiKey: string }) {
  const { balance, error } = useBalance(apiKey);
  const [ledger, setLedger] = useState<Page<EurLedgerEntry> | null>(null);
  const [page, setPage] = useState(1);
  const [limit, setLimit] = useState(10);
  const [ledgerError, setLedgerError] = useState("");
  useEffect(() => {
    let active = true;
    setLedger(null);
    setLedgerError("");
    void getBillingLedger(apiKey, page, limit, true)
      .then((result) => { if (active) setLedger(result); })
      .catch((reason: unknown) => { if (active) setLedgerError(String(reason)); });
    return () => { active = false; };
  }, [apiKey, page, limit]);

  return <div className="billing-page"><Intro eyebrow="Billing" copy="Review your euro balance and account activity." />
    <BalanceSummary balance={balance} />
    <section className="panel billing-activity"><div className="billing-heading"><PanelTitle title="Recent charges" /><PageSizeSelect value={limit} onChange={(value) => { setLimit(value); setPage(1); }} /></div>
      {ledgerError ? <p className="error">{ledgerError}</p> : ledger?.items.length ? <div className="data-table-wrap"><table className="workspace-data-table billing-table"><thead><tr><th>Activity</th><th>Date</th><th>Tokens</th><th className="numeric-cell">Amount</th></tr></thead><tbody>{ledger.items.map((entry) => <tr key={entry.id}><td>{ledgerLabel(entry)}</td><td>{formatDate(entry.created_at)}</td><td>{formatTokenPair(entry.input_tokens, entry.output_tokens)}</td><td className={`numeric-cell ${entry.kind === "credit" || entry.kind === "release" ? "lime-text" : ""}`}><LedgerAmount entry={entry} /></td></tr>)}</tbody></table></div> : ledger ? <div className="empty-state"><strong>No charges yet</strong><p>Completed requests will appear here.</p></div> : <div className="table-loading"><Spinner label="Loading billing activity" size="large" /></div>}
      {ledger && <PageControls page={page} total={ledger.total} limit={limit} onPageChange={setPage} />}
    </section>
    {error && <p className="error">{error}</p>}</div>;
}
