import { useEffect, useState } from "react";
import { getPublicPrices } from "../features/pricing/api";
import type { PublicDeploymentPrice } from "../features/pricing/types";
import { EurAmount } from "../shared/components/EurAmount";
import { SiteFooter } from "../shared/components/SiteFooter";
import { SiteHeader } from "../shared/components/SiteHeader";
import { Spinner } from "../shared/components/Spinner";

export type PricingPageProps = { authenticated: boolean; logout?: () => void };

export function PricingPage({ authenticated, logout }: PricingPageProps) {
  const [prices, setPrices] = useState<PublicDeploymentPrice[] | null>(null);
  const [error, setError] = useState("");
  useEffect(() => { void getPublicPrices().then(setPrices).catch((reason: unknown) => setError(String(reason))); }, []);
  return <div className="pricing-page"><SiteHeader authenticated={authenticated} {...(authenticated && logout ? { logout } : {})} /><main className="pricing-content"><p className="eyebrow">Model pricing</p><h1>Clear rates for every deployment.</h1><p className="pricing-intro">Compare input and output rates across models.</p>{error ? <p className="error">{error}</p> : !prices ? <div className="shared-loading"><Spinner label="Loading model prices" size="large" /></div> : prices.length ? <div className="panel public-pricing-table-wrap"><table className="public-pricing-table"><caption>EUR / 1M tokens</caption><thead><tr><th scope="col">Model</th><th scope="col">Input</th><th scope="col">Output</th></tr></thead><tbody>{prices.map((price) => <tr key={price.deployment_id}><th scope="row">{price.deployment_name}</th><td><EurAmount value={price.input_eur_per_million} maximumFractionDigits={3} /></td><td><EurAmount value={price.output_eur_per_million} maximumFractionDigits={3} /></td></tr>)}</tbody></table></div> : <section className="panel pricing-empty"><h2>No published prices yet</h2><p>Pricing will appear here when the platform administrator publishes model rates.</p></section>}</main><SiteFooter /></div>;
}
