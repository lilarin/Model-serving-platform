import { useEffect, useState } from "react";
import { allocateTenantEur, getTenantsWithWallets } from "./api";
import type { TenantWithWallet } from "./types";
import { EurAmount } from "../../../shared/components/EurAmount";
import { SteppedNumberInput } from "../../../shared/components/SteppedNumberInput";
import { Intro, PanelTitle } from "../../../shared/components/PagePrimitives";

export function AdminCreditsPage({ apiKey }: { apiKey: string }) {
  const [tenants, setTenants] = useState<TenantWithWallet[]>([]);
  const [amounts, setAmounts] = useState<Record<string, string>>({});
  const [error, setError] = useState("");
  const load = () => void getTenantsWithWallets(apiKey).then(setTenants).catch((reason: unknown) => setError(String(reason)));
  useEffect(load, [apiKey]);
  const credit = async (tenantId: string) => {
    const amount = amounts[tenantId];
    if (!amount) return;
    try {
      await allocateTenantEur(apiKey, tenantId, amount);
      setAmounts({ ...amounts, [tenantId]: "" });
      load();
    } catch (reason) { setError(String(reason)); }
  };
  return <><Intro eyebrow="Tenant wallets" copy="Add EUR credit to a workspace. Every credit and inference charge is recorded in its ledger." /><section className="panel tenants-panel"><PanelTitle title="Tenant balances" /><div className="tenant-table"><div className="tenant-row tenant-head"><span>Account</span><span>Available</span><span>Reserved</span><span>Credit (EUR)</span></div>{tenants.map((tenant) => <div className="tenant-row" key={tenant.tenant_id}><div><strong>{tenant.email}</strong><small>{tenant.tenant_id.slice(0, 12)}…</small></div>{tenant.wallet ? <><div className="tenant-metric"><small>Available</small><strong className="lime-text"><EurAmount value={tenant.wallet.available_eur} /></strong></div><div className="tenant-metric"><small>Reserved</small><span><EurAmount value={tenant.wallet.reserved_eur} /></span></div><div className="credit-cell"><SteppedNumberInput value={amounts[tenant.tenant_id] ?? ""} min={0} step={1} label={`Credit ${tenant.email} in EUR`} placeholder="Amount in EUR" onChange={(value) => setAmounts({ ...amounts, [tenant.tenant_id]: value })} /><button disabled={!Number.isFinite(Number(amounts[tenant.tenant_id])) || Number(amounts[tenant.tenant_id]) <= 0} onClick={() => void credit(tenant.tenant_id)}>Credit</button></div></> : <><div className="tenant-metric"><span>Wallet not created</span></div><div className="tenant-metric"><span>Not available</span></div><div className="credit-cell"><span>Wallet not created</span></div></>}</div>)}</div></section>{error && <p className="error">{error}</p>}</>;
}

