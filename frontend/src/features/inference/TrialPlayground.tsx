import { useState } from "react";
import { createTrialTask, getUsageRequest } from "./api";
import { Spinner } from "../../shared/components/Spinner";
import { PanelTitle } from "../../shared/components/PagePrimitives";

export function TrialPlayground({ apiKey, deploymentId, deploymentName, maxInputCharacters, defaultOutputTokens, maxOutputTokens, defaultTemperature, supportsTemperature, maxTemperature }: {
  apiKey: string;
  deploymentId: string;
  deploymentName: string;
  maxInputCharacters: number;
  defaultOutputTokens: number;
  maxOutputTokens: number;
  defaultTemperature: number;
  supportsTemperature: boolean;
  maxTemperature: number;
}) {
  const [prompt, setPrompt] = useState("");
  const [outputLimit, setOutputLimit] = useState(String(defaultOutputTokens));
  const [temperature, setTemperature] = useState(String(defaultTemperature));
  const [result, setResult] = useState("");
  const [working, setWorking] = useState(false);
  const [error, setError] = useState("");

  const submit = async () => {
    if (!prompt.trim()) return;
    setWorking(true);
    setError("");
    setResult("");
    try {
      const task = await createTrialTask(apiKey, deploymentId, prompt, Number(outputLimit), Number(temperature));
      for (;;) {
        await new Promise((resolve) => window.setTimeout(resolve, 900));
        const detail = await getUsageRequest(apiKey, task.task_id);
        if (detail.status.state === "succeeded") {
          setResult(detail.output ?? "");
          break;
        }
        if (detail.status.state === "failed") throw new Error(detail.status.message);
      }
    } catch (reason) {
      setError(String(reason));
    } finally {
      setWorking(false);
    }
  };

  return <>
    <section className="panel model-playground"><PanelTitle title={`Try ${deploymentName}`} /><textarea aria-label="Prompt" value={prompt} maxLength={maxInputCharacters} disabled={working} onChange={(event) => setPrompt(event.target.value)} /><div className="playground-parameters"><label>Maximum output tokens<input type="number" min="1" max={maxOutputTokens} value={outputLimit} disabled={working} onChange={(event) => setOutputLimit(event.target.value)} /></label>{supportsTemperature && <label>Temperature<input type="number" min="0" max={maxTemperature} step="any" value={temperature} disabled={working} onChange={(event) => setTemperature(event.target.value)} /></label>}</div><p className="muted">The trial allowance and request limits are enforced by the service.</p><button className="lime-button" disabled={working || !prompt.trim() || !Number.isInteger(Number(outputLimit)) || Number(outputLimit) < 1 || Number(outputLimit) > maxOutputTokens || (supportsTemperature && (!temperature || !Number.isFinite(Number(temperature)) || Number(temperature) < 0 || Number(temperature) > maxTemperature))} onClick={() => void submit()}>{working ? <><Spinner label="Waiting for model response" />Waiting for model…</> : <>Try model<span>↗</span></>}</button>{result && <div className="task-result"><strong>Response</strong><p>{result}</p></div>}</section>
    {error && <p className="error">{error}</p>}
  </>;
}
