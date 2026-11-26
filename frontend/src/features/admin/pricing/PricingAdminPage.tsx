import { useEffect, useState } from "react";
import { getDeploymentPrices, setDeploymentPrice } from "./api";
import type { AdminDeploymentPrice } from "./types";
import { Spinner } from "../../../shared/components/Spinner";
import { SteppedNumberInput } from "../../../shared/components/SteppedNumberInput";
import { Intro, PanelTitle } from "../../../shared/components/PagePrimitives";
import { rateInput } from "./formatting";

export function PricingAdminPage({ apiKey }: { apiKey: string }) {
  const [prices, setPrices] = useState<AdminDeploymentPrice[]>([]);
  const [values, setValues] = useState<Record<string, { input: string; output: string }>>({});
  const [saving, setSaving] = useState<Record<string, boolean>>({});
  const [saveErrors, setSaveErrors] = useState<Record<string, string>>({});
  const [error, setError] = useState("");
  const load = () => void getDeploymentPrices(apiKey).then((entries) => {
    setPrices(entries);
    setValues(Object.fromEntries(entries.map((entry) => [entry.deployment_id, { input: rateInput(entry.input_eur_per_million), output: rateInput(entry.output_eur_per_million) }])));
  }).catch((reason: unknown) => setError(String(reason)));
  useEffect(load, [apiKey]);
  const save = async (deploymentId: string) => {
    const value = values[deploymentId];
    if (!value) return;
    setSaving((current) => ({ ...current, [deploymentId]: true }));
    setSaveErrors((current) => ({ ...current, [deploymentId]: "" }));
    try {
      const saved = await setDeploymentPrice(apiKey, deploymentId, value.input, value.output);
      setPrices((current) => current.map((entry) => entry.deployment_id === deploymentId
        ? { ...entry, ...saved, is_configured: true }
        : entry));
      setValues((current) => ({ ...current, [deploymentId]: { input: rateInput(saved.input_eur_per_million), output: rateInput(saved.output_eur_per_million) } }));
    } catch (reason) {
      setSaveErrors((current) => ({ ...current, [deploymentId]: String(reason) }));
    } finally {
      setSaving((current) => ({ ...current, [deploymentId]: false }));
    }
  };
  const update = (id: string, field: "input" | "output", value: string) => setValues((current) => {
    const previous = current[id] ?? { input: "", output: "" };
    return { ...current, [id]: { ...previous, [field]: value } };
  });
  return <><Intro eyebrow="Pricing" copy="Set published model rates per one million input and output tokens. Rates are stored per deployment and applied to new requests." /><section className="panel pricing-admin-panel"><PanelTitle title="Deployment rates" />{prices.map((price) => <div className="pricing-admin-row" key={price.deployment_id}><div className="pricing-admin-title"><strong>{price.deployment_name}</strong><small>{price.is_public ? "Published" : "Private"} · {price.is_configured ? "rate configured" : "not priced"}</small></div><label>Input · EUR / 1M<SteppedNumberInput value={values[price.deployment_id]?.input ?? ""} min={0} step={0.01} label={`${price.deployment_name} input rate in EUR per million tokens`} onChange={(value) => update(price.deployment_id, "input", value)} /></label><label>Output · EUR / 1M<SteppedNumberInput value={values[price.deployment_id]?.output ?? ""} min={0} step={0.01} label={`${price.deployment_name} output rate in EUR per million tokens`} onChange={(value) => update(price.deployment_id, "output", value)} /></label><div className="pricing-admin-save"><button type="button" className="outline-button" disabled={saving[price.deployment_id]} onClick={() => void save(price.deployment_id)}>{saving[price.deployment_id] ? <Spinner label="Saving rates" /> : "Save rates"}</button>{saveErrors[price.deployment_id] && <small className="error">{saveErrors[price.deployment_id]}</small>}</div></div>)}{prices.length === 0 && <p className="muted">No deployments are registered yet.</p>}</section>{error && <p className="error">{error}</p>}</>;
}

