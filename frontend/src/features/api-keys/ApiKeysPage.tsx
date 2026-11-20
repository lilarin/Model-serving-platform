import { useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { createApiKey, getApiKeys, revokeApiKey } from "./api";
import type { ApiKeyCreated, ApiKeyView } from "./types";
import { CopyButton } from "../../shared/components/CopyButton";
import { Spinner } from "../../shared/components/Spinner";
import { Intro, PanelTitle } from "../../shared/components/PagePrimitives";
import { Select } from "../../shared/components/Select";

export function ApiKeysPage({ apiKey }: { apiKey: string }) {
  return <><Intro eyebrow="Developer access" copy="Create private application keys, choose their lifetime and revoke access when you no longer need it." /><ApiKeyPanel apiKey={apiKey} /></>;
}

const keyExpiryOptions = [{ value: "30", label: "30 days" }, { value: "90", label: "90 days" }, { value: "365", label: "1 year" }, { value: "730", label: "2 years" }];

function ApiKeyPanel({ apiKey }: { apiKey: string }) {
  const [keys, setKeys] = useState<ApiKeyView[]>([]);
  const [created, setCreated] = useState<ApiKeyCreated | null>(null);
  const [createOpen, setCreateOpen] = useState(false);
  const [modalVisible, setModalVisible] = useState(false);
  const [expiryDays, setExpiryDays] = useState("365");
  const [creating, setCreating] = useState(false);
  const [error, setError] = useState("");
  const closeTimer = useRef<number | undefined>(undefined);
  const load = () => void getApiKeys(apiKey).then(setKeys).catch((reason: unknown) => setError(String(reason)));
  useEffect(load, [apiKey]);
  useEffect(() => () => window.clearTimeout(closeTimer.current), []);
  const openModal = () => { window.clearTimeout(closeTimer.current); setError(""); setModalVisible(true); setCreateOpen(true); };
  const closeModal = (forceOrEvent: boolean | unknown = false) => { const force = typeof forceOrEvent === "boolean" ? forceOrEvent : false; if (creating && !force) return; setCreateOpen(false); closeTimer.current = window.setTimeout(() => setModalVisible(false), 180); };
  const create = () => { setCreating(true); setError(""); void createApiKey(apiKey, Number(expiryDays)).then((key) => { setCreated(key); closeModal(true); return load(); }).catch((reason: unknown) => setError(String(reason))).finally(() => setCreating(false)); };
  const revoke = (keyId: string) => void revokeApiKey(apiKey, keyId).then(load).catch((reason: unknown) => setError(String(reason)));
  return <>
    <section className="panel api-key-panel">
      <PanelTitle title="API keys" />
      <p className="muted">A key grants access to the model API until it expires or is revoked.</p>
      <button className="lime-button" onClick={openModal}>Create API key <span>↗</span></button>
      {created && <div className="created-key"><div><small>New key · copy it now</small><code>{created.api_key}</code></div><CopyButton className="api-key-copy" value={created.api_key} label="Copy API key" /></div>}
      <div className="api-key-list">{keys.map((key) => <div className="api-key-row" key={key.key_id}><div><code>{key.key_id.slice(0, 8)}…</code><small>{key.revoked_at ? "revoked" : `expires ${new Date(key.expires_at).toLocaleDateString()}`}</small></div>{!key.revoked_at && <button className="text-button" onClick={() => revoke(key.key_id)}>Revoke</button>}</div>)}</div>
      {error && <p className="error">{error}</p>}
    </section>
    {modalVisible && createPortal(
      <div
        className={`modal-backdrop ${createOpen ? "is-open" : "is-closing"}`}
        role="presentation"
        onMouseDown={(event) => { if (event.target === event.currentTarget) closeModal(); }}
      >
        <section className={`key-modal ${createOpen ? "is-open" : "is-closing"}`} role="dialog" aria-modal="true" aria-labelledby="create-key-title">
          <div className="key-modal-header">
            <div><p className="eyebrow">Developer access</p><h2 id="create-key-title">Create API key</h2></div>
            <button className="modal-close" aria-label="Close dialog" disabled={creating} onClick={closeModal}>×</button>
          </div>
          <p className="key-modal-copy">Create a key for your application. You can revoke it whenever access should end.</p>
          <div className="key-expiry-field">
            <span>Key lifetime</span>
            <Select value={expiryDays} options={keyExpiryOptions} onChange={setExpiryDays} label="Key lifetime" className="key-expiry-control" disabled={creating} />
          </div>
          <div className="key-modal-note"><strong>Keep it private.</strong><span>The full secret is shown only once after creation.</span></div>
          <div className="key-modal-actions">
            <button className="text-button" disabled={creating} onClick={closeModal}>Cancel</button>
            <button className="lime-button" disabled={creating} onClick={create}>{creating ? <Spinner label="Creating API key" /> : <>Create key<span>↗</span></>}</button>
          </div>
        </section>
      </div>,
      document.body,
    )}
  </>;
}

