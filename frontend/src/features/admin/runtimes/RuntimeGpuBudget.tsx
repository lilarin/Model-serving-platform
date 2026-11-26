type RuntimeGpuBudgetProps = {
  totalLabel: string;
  freeLabel: string;
  allocatedLabel: string;
  largestReplicaLabel: string;
  meterMax: number;
  meterValue: number;
  meterWidth: number;
  loading: boolean;
  warning?: string;
};

export function RuntimeGpuBudget({
  totalLabel,
  freeLabel,
  allocatedLabel,
  largestReplicaLabel,
  meterMax,
  meterValue,
  meterWidth,
  loading,
  warning,
}: RuntimeGpuBudgetProps) {
  return (
    <div className="runtime-gpu-budget">
      <div className="runtime-gpu-budget-label">
        <span>GPU memory · {totalLabel} GiB total · {freeLabel} GiB free now</span>
        <strong>
          {allocatedLabel} GiB allocated · largest replica {largestReplicaLabel} GiB
        </strong>
      </div>
      <div
        className="runtime-gpu-budget-track"
        role="meter"
        aria-label="Configured GPU memory"
        aria-valuemin={0}
        aria-valuemax={meterMax}
        aria-valuenow={meterValue}
      >
        <span style={{ width: String(meterWidth) + "%" }} />
      </div>
      <small>A safe replacement temporarily needs one extra replica's memory.</small>
      {loading && <small>Reading GPU memory…</small>}
      {warning && <small className="runtime-memory-warning">{warning}</small>}
    </div>
  );
}
