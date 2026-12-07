import { Spinner } from "../../../shared/components/Spinner";
import { SteppedNumberInput } from "../../../shared/components/SteppedNumberInput";
import type { AdminModelRuntime } from "./types";

type RuntimeDeploymentRowProps = {
  runtime: AdminModelRuntime;
  replicas: string;
  gpuMemory: string;
  allocationLabel: string;
  maximumGpuMemory: number;
  saving: boolean;
  gpuMemoryAvailable: boolean;
  rolloutInProgress: boolean;
  allocationExceedsGpu: boolean;
  enabledAllocationExceedsGpu: boolean;
  capacityMessage: string;
  onReplicasChange: (value: string) => void;
  onGpuMemoryChange: (value: string) => void;
  onApply: () => void;
  onToggle: () => void;
};

export function RuntimeDeploymentRow({
  runtime,
  replicas,
  gpuMemory,
  allocationLabel,
  maximumGpuMemory,
  saving,
  gpuMemoryAvailable,
  rolloutInProgress,
  allocationExceedsGpu,
  enabledAllocationExceedsGpu,
  capacityMessage,
  onReplicasChange,
  onGpuMemoryChange,
  onApply,
  onToggle,
}: RuntimeDeploymentRowProps) {
  const configDisabled =
    !gpuMemoryAvailable || saving || rolloutInProgress || allocationExceedsGpu;

  return (
    <div className="pricing-admin-row runtime-admin-row">
      <div className="pricing-admin-title">
        <strong>{runtime.deployment_name}</strong>
        <small className="runtime-state">
          {runtime.state}
          {" · " + runtime.available_replicas + " / " + runtime.replicas + " ready"}
        </small>
        <small className="runtime-allocation">{allocationLabel}</small>
      </div>
      <label>
        Replicas
        <SteppedNumberInput
          value={replicas}
          min={1}
          step={1}
          label={runtime.deployment_name + " replicas"}
          onChange={onReplicasChange}
        />
      </label>
      <label>
        GPU memory per replica (GiB)
        <SteppedNumberInput
          value={gpuMemory}
          min={0.01}
          max={maximumGpuMemory}
          step={0.1}
          label={runtime.deployment_name + " GPU memory per replica in GiB"}
          onChange={onGpuMemoryChange}
        />
      </label>
      <button
        type="button"
        className="outline-button"
        disabled={configDisabled || (runtime.enabled && enabledAllocationExceedsGpu)}
        onClick={onApply}
      >
        {runtime.enabled ? "Apply" : "Save config"}
      </button>
      <button
        type="button"
        className={runtime.enabled ? "outline-button" : "lime-button"}
        disabled={saving || (!runtime.enabled && (configDisabled || enabledAllocationExceedsGpu))}
        onClick={onToggle}
      >
        {saving ? (
          <Spinner label="Updating runtime" />
        ) : runtime.enabled ? (
          "Disable"
        ) : (
          "Enable"
        )}
      </button>
      {runtime.error_message && (
        <small className="runtime-capacity-error runtime-deployment-error">
          {runtime.error_message}
        </small>
      )}
      {capacityMessage && (
        <small className="runtime-capacity-error">{capacityMessage}</small>
      )}
    </div>
  );
}
