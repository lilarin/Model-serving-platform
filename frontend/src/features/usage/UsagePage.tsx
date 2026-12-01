import { useEffect, useState, type CSSProperties } from "react";
import { getUsageCosts, getUsageModels, getUsageRequests } from "./api";
import type { UsageCostReport, UsageDeployment, UsageRequest } from "./types";
import type { Page } from "../../shared/api/types";
import { EurAmount } from "../../shared/components/EurAmount";
import { Spinner } from "../../shared/components/Spinner";
import { formatDate, formatEur, formatEurParts } from "../../shared/formatting";
import { Intro, PanelTitle } from "../../shared/components/PagePrimitives";
import { PageControls, PageSizeSelect } from "../../shared/components/Pagination";
import { usageChartBuckets, utcDayOffset, monthOffsetStart } from "./chart";

export function UsagePage({ apiKey }: { apiKey: string }) {
  const [models, setModels] = useState<UsageDeployment[]>([]);
  const [modelsLoaded, setModelsLoaded] = useState(false);
  const [selectedModels, setSelectedModels] = useState<string[]>([]);
  const [report, setReport] = useState<UsageCostReport | null>(null);
  const [requests, setRequests] = useState<Page<UsageRequest> | null>(null);
  const [requestsError, setRequestsError] = useState("");
  const [requestsLoading, setRequestsLoading] = useState(false);
  const [error, setError] = useState("");
  const [period, setPeriod] = useState("30");
  const [requestPage, setRequestPage] = useState(1);
  const [requestLimit, setRequestLimit] = useState(10);
  const [startDate, setStartDate] = useState(() => utcDayOffset(-29));
  const [endDate, setEndDate] = useState(() => utcDayOffset(0));
  useEffect(() => {
    setModelsLoaded(false);
    void getUsageModels(apiKey).then((entries) => {
      setModels(entries);
      setSelectedModels(entries.map((entry) => entry.deployment_id));
      setModelsLoaded(true);
    }).catch((reason: unknown) => setError(String(reason)));
  }, [apiKey]);
  useEffect(() => {
    if (!modelsLoaded || selectedModels.length === 0) {
      setReport(null);
      return;
    }
    let active = true;
    void getUsageCosts(apiKey, startDate, endDate, selectedModels)
      .then((result) => { if (active) setReport(result); })
      .catch((reason: unknown) => { if (active) setError(String(reason)); });
    return () => { active = false; };
  }, [apiKey, modelsLoaded, selectedModels, startDate, endDate]);
  useEffect(() => {
    setRequestPage(1);
  }, [selectedModels, startDate, endDate, requestLimit]);
  useEffect(() => {
    if (!modelsLoaded || selectedModels.length === 0) {
      setRequests(null);
      setRequestsLoading(false);
      return;
    }
    let active = true;
    setRequestsLoading(true);
    setRequestsError("");
    void getUsageRequests(apiKey, requestPage, requestLimit, startDate, endDate, selectedModels)
      .then((result) => { if (active) { setRequests(result); setRequestsLoading(false); } })
      .catch((reason: unknown) => { if (active) { setRequestsError(String(reason)); setRequestsLoading(false); } });
    return () => { active = false; };
  }, [apiKey, modelsLoaded, requestPage, requestLimit, selectedModels, startDate, endDate]);
  const chartBuckets = usageChartBuckets(report, startDate, endDate, period);
  const totals = chartBuckets.map((bucket) => Object.values(bucket.values).reduce((sum, value) => sum + value, 0));
  const chartMax = Math.max(0, ...totals);
  const chartTicks = chartMax === 0 ? [0] : [0, chartMax / 4, chartMax / 2, chartMax * 3 / 4, chartMax];
  const chartX = (index: number) => 76 + index * (760 / Math.max(chartBuckets.length - 1, 1));
  const chartY = (value: number) => 242 - (value / (chartMax || 1)) * 210;
  const toggleModel = (deploymentId: string) => {
    setSelectedModels((current) => current.includes(deploymentId)
      ? current.filter((id) => id !== deploymentId)
      : [...current, deploymentId]);
  };
  const choosePeriod = (value: string) => {
    setRequestPage(1);
    setPeriod(value);
    setStartDate(value === "180" ? monthOffsetStart(-5) : value === "365" ? monthOffsetStart(-11) : utcDayOffset(1 - Number(value)));
    setEndDate(utcDayOffset(0));
  };
  const chartSeries = report?.series ?? [];

  return <>
    <Intro eyebrow="Usage" copy="Compare inference costs across models and time ranges." />
    <section className="panel usage-chart-panel">
      <div className="usage-panel-heading"><PanelTitle title="Daily cost" /><div className="usage-periods" aria-label="Date range">
        {([ ["7", "Week"], ["30", "Month"], ["90", "3 months"], ["180", "6 months"], ["365", "Year"] ] as const).map(([value, label]) => <button type="button" className={period === value ? "active" : ""} aria-pressed={period === value} key={value} onClick={() => choosePeriod(value)}>{label}</button>)}
      </div></div>
      <div className="usage-model-toggles" aria-label="Models on chart">{models.map((model, index) => <button type="button" className={`usage-model-toggle ${selectedModels.includes(model.deployment_id) ? "selected" : ""}`} aria-pressed={selectedModels.includes(model.deployment_id)} key={model.deployment_id} onClick={() => toggleModel(model.deployment_id)}><span className="usage-series-dot" style={{ "--usage-series": `var(--usage-series-${index % 12})` } as CSSProperties} />{model.deployment_name}</button>)}</div>
      <div className="usage-chart-wrap" role="img" aria-label="Daily settled inference cost in euros by model">
        {!modelsLoaded || (selectedModels.length > 0 && !report) ? <div className="usage-loading"><Spinner label="Loading usage" size="large" /></div> : selectedModels.length === 0 ? <p className="muted">Select a model to display usage.</p> : <svg className="usage-line-chart" viewBox="0 0 880 290" preserveAspectRatio="none" aria-hidden="true">
          {chartTicks.map((tick, index) => <g key={tick}><line x1="76" x2="836" y1={chartY(tick)} y2={chartY(tick)} className="usage-gridline" /><text x="66" y={chartY(tick) + 4} textAnchor="end" className="usage-axis-label">{formatEurParts(tick).map((part, partIndex) => part.type === "decimal" || part.type === "fraction" ? <tspan className="eur-fraction" key={partIndex}>{part.value}</tspan> : part.value)}</text></g>)}
          {chartSeries.map((series) => {
            const modelIndex = models.findIndex((model) => model.deployment_id === series.deployment_id);
            const values = chartBuckets.map((bucket) => bucket.values[series.deployment_id] ?? 0);
            const path = values.map((value, index) => `${index === 0 ? "M" : "L"} ${chartX(index)} ${chartY(value)}`).join(" ");
            const seriesStyle = { "--usage-series": `var(--usage-series-${modelIndex % 12})` } as CSSProperties;
            return <g key={series.deployment_id}><path d={path} className="usage-series-line" style={seriesStyle} />{values.map((value, index) => <circle key={chartBuckets[index]?.date} cx={chartX(index)} cy={chartY(value)} r="2.5" className="usage-series-point" style={seriesStyle}><title>{`${series.deployment_name} · ${chartBuckets[index]?.label} · ${formatEur(value)}`}</title></circle>)}</g>;
          })}
          {chartBuckets.map((bucket, index) => period === "90" && index % 2 === 1 ? null : <text key={bucket.date} x={chartX(index)} y="276" textAnchor="middle" className="usage-axis-label">{bucket.label}</text>)}
        </svg>}
      </div>
    </section>
    <section className="panel usage-requests-panel"><div className="billing-heading"><PanelTitle title="Requests" /><PageSizeSelect value={requestLimit} onChange={(value) => { setRequestLimit(value); setRequestPage(1); }} /></div>
      {selectedModels.length === 0 ? <div className="empty-state"><strong>No models selected</strong><p>Select a model above to view its requests.</p></div> : requests?.items.length ? <div className="data-table-wrap" aria-busy={requestsLoading}><table className="workspace-data-table usage-requests-table"><thead><tr><th>Model</th><th>Date</th><th>Status</th><th className="numeric-cell">Input</th><th className="numeric-cell">Output</th><th className="numeric-cell">Cost</th></tr></thead><tbody>{requests.items.map((request) => <tr key={request.task_id}><td><span className="request-model">{request.deployment_name}</span>{request.is_trial && <small className="request-trial">trial</small>}</td><td>{formatDate(request.accepted_at)}</td><td><span className={`request-state request-state-${request.status.state}`}>{request.status.state}</span></td><td className="numeric-cell">{request.input_tokens.toLocaleString()}</td><td className="numeric-cell">{request.output_tokens.toLocaleString()}</td><td className="numeric-cell"><EurAmount value={request.charged_eur} /></td></tr>)}</tbody></table></div> : requestsError ? <p className="error">{requestsError}</p> : requests ? <div className="empty-state"><strong>No requests in this period</strong><p>Completed requests will appear here.</p></div> : <div className="table-loading"><Spinner label="Loading requests" size="large" /></div>}
      {requestsError && requests && <p className="error">{requestsError}</p>}
      {requests && <PageControls page={requests.page} total={requests.total} limit={requests.limit} disabled={requestsLoading} onPageChange={setRequestPage} />}
    </section>
    {error && <p className="error">{error}</p>}
  </>;
}
