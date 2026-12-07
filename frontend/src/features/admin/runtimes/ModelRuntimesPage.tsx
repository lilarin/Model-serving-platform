import { useCallback, useEffect, useState } from "react";

import { Intro, PanelTitle } from "../../../shared/components/PagePrimitives";
import { RuntimeDeploymentRow } from "./RuntimeDeploymentRow";
import { RuntimeGpuBudget } from "./RuntimeGpuBudget";
import { configureModelRuntime, getModelRuntimes } from "./api";
import type { AdminModelRuntime, AdminModelRuntimes } from "./types";

const GIB = 1024 ** 3;

type RuntimeDraft = { replicas: string; gpuMemory: string };

function configuredMemory(runtime: AdminModelRuntime): number {
  if (runtime.rollout_gpu_memory_gib !== null) {
    return Number(runtime.rollout_gpu_memory_gib);
  }
  return runtime.enabled && runtime.gpu_memory_gib !== null
    ? runtime.replicas * Number(runtime.gpu_memory_gib)
    : 0;
}

function gibLabel(value: number): string {
  return value.toFixed(1);
}

export function ModelRuntimesPage({ apiKey }: { apiKey: string }) {
  const [data, setData] = useState<AdminModelRuntimes | null>(null);
  const [drafts, setDrafts] = useState<Record<string, RuntimeDraft>>({});
  const [saving, setSaving] = useState<Record<string, boolean>>({});
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [error, setError] = useState("");
  const [refreshing, setRefreshing] = useState(false);

  const refresh = useCallback(async () => {
    setRefreshing(true);
    try {
      const result = await getModelRuntimes(apiKey);
      setData(result);
      setDrafts((current) => Object.fromEntries(result.deployments.map((runtime) => [
        runtime.deployment_id,
        current[runtime.deployment_id] ?? {
          replicas: String(runtime.replicas),
          gpuMemory: runtime.gpu_memory_gib ?? "",
        },
      ])));
      setError("");
    } catch (reason) {
      setError(String(reason));
    } finally {
      setRefreshing(false);
    }
  }, [apiKey]);

  useEffect(() => {
    void refresh();
    const interval = window.setInterval(() => void refresh(), 5000);
    return () => window.clearInterval(interval);
  }, [refresh]);

  const updateDraft = (
    runtime: AdminModelRuntime,
    field: keyof RuntimeDraft,
    value: string,
  ) => {
    const deploymentId = runtime.deployment_id;
    setDrafts((current) => ({
      ...current,
      [deploymentId]: {
        ...(current[deploymentId] ?? {
          replicas: String(runtime.replicas),
          gpuMemory: runtime.gpu_memory_gib ?? "",
        }),
        [field]: value,
      },
    }));
  };

  const save = async (runtime: AdminModelRuntime, enabled: boolean) => {
    const draft = drafts[runtime.deployment_id];
    if (!draft) return;
    const replicas = Number(draft.replicas);
    const gpuMemory = Number(draft.gpuMemory);
    if (!Number.isInteger(replicas) || replicas < 1 || !Number.isFinite(gpuMemory) || gpuMemory <= 0) {
      setErrors((current) => ({ ...current, [runtime.deployment_id]: "Enter a valid replica count and GPU memory limit." }));
      return;
    }

    setSaving((current) => ({ ...current, [runtime.deployment_id]: true }));
    setErrors((current) => ({ ...current, [runtime.deployment_id]: "" }));
    try {
      const saved = await configureModelRuntime(
        apiKey,
        runtime.deployment_id,
        enabled,
        replicas,
        gpuMemory,
      );
      setData((current) => current && ({
        ...current,
        deployments: current.deployments.map((item) =>
          item.deployment_id === saved.deployment_id ? saved : item,
        ),
      }));
      setDrafts((current) => ({
        ...current,
        [runtime.deployment_id]: {
          replicas: String(saved.replicas),
          gpuMemory: saved.gpu_memory_gib ?? draft.gpuMemory,
        },
      }));
    } catch (reason) {
      setErrors((current) => ({
        ...current,
        [runtime.deployment_id]: String(reason),
      }));
    } finally {
      setSaving((current) => ({ ...current, [runtime.deployment_id]: false }));
    }
  };

  const totalGpuMemory = (data?.gpu_memory?.total_bytes ?? 0) / GIB;
  const freeGpuMemory = (data?.gpu_memory?.free_bytes ?? 0) / GIB;
  const allocatedGpuMemory = data?.deployments.reduce(
    (total, runtime) => total + configuredMemory(runtime),
    0,
  ) ?? 0;
  const largestReplica = Math.max(
    0,
    ...(data?.deployments.filter((runtime) => runtime.enabled)
      .map((runtime) => Number(runtime.gpu_memory_gib ?? 0)) ?? []),
  );

  return (
    <>
      <Intro
        eyebrow="Model runtimes"
        copy="Configure model replicas and their per-replica GPU memory limits. Changes are checked against the shared GPU capacity."
      />
      <section className="panel pricing-admin-panel">
        <PanelTitle title="Deployments" />
        {data && (
          <RuntimeGpuBudget
            totalLabel={data.gpu_memory ? gibLabel(totalGpuMemory) : "unavailable"}
            freeLabel={data.gpu_memory ? gibLabel(freeGpuMemory) : "unavailable"}
            allocatedLabel={gibLabel(allocatedGpuMemory)}
            largestReplicaLabel={gibLabel(largestReplica)}
            meterMax={totalGpuMemory}
            meterValue={Math.min(totalGpuMemory, allocatedGpuMemory)}
            meterWidth={totalGpuMemory > 0 ? Math.min(100, allocatedGpuMemory / totalGpuMemory * 100) : 0}
            warning={data.gpu_memory_error ?? ""}
          />
        )}
        {!data && !error && <p className="muted">Loading deployments…</p>}
        {data?.deployments.map((runtime) => {
          const draft = drafts[runtime.deployment_id] ?? {
            replicas: String(runtime.replicas),
            gpuMemory: runtime.gpu_memory_gib ?? "",
          };
          const replicas = Number(draft.replicas);
          const gpuMemory = Number(draft.gpuMemory);
          const proposedMemory = replicas * gpuMemory;
          const ownAllocationExceedsGpu =
            !Number.isFinite(proposedMemory) || proposedMemory > totalGpuMemory;
          const otherAllocation = data.deployments
            .filter((item) => item.deployment_id !== runtime.deployment_id)
            .reduce((total, item) => total + configuredMemory(item), 0);
          const enabledAllocationExceedsGpu =
            otherAllocation + proposedMemory > totalGpuMemory;
          let capacityMessage = errors[runtime.deployment_id] ?? "";
          if (!capacityMessage && ownAllocationExceedsGpu) {
            capacityMessage = "This replica configuration exceeds total GPU capacity.";
          } else if (
            !capacityMessage &&
            !runtime.enabled &&
            enabledAllocationExceedsGpu
          ) {
            capacityMessage = "Enabling this deployment would exceed shared GPU capacity.";
          }

          return (
            <RuntimeDeploymentRow
              key={runtime.deployment_id}
              runtime={runtime}
              replicas={draft.replicas}
              gpuMemory={draft.gpuMemory}
              allocationLabel={runtime.gpu_memory_gib === null
                ? "GPU memory unavailable"
                : runtime.enabled
                  ? gibLabel(configuredMemory(runtime)) + " GiB active"
                  : "Disabled · " + gibLabel(proposedMemory) + " GiB configured"}
              maximumGpuMemory={totalGpuMemory}
              saving={saving[runtime.deployment_id] ?? false}
              gpuMemoryAvailable={data.gpu_memory !== null}
              rolloutInProgress={runtime.rollout_gpu_memory_gib !== null}
              allocationExceedsGpu={ownAllocationExceedsGpu}
              enabledAllocationExceedsGpu={enabledAllocationExceedsGpu}
              capacityMessage={capacityMessage}
              onReplicasChange={(value) => updateDraft(runtime, "replicas", value)}
              onGpuMemoryChange={(value) => updateDraft(runtime, "gpuMemory", value)}
              onApply={() => void save(runtime, runtime.enabled)}
              onToggle={() => void save(runtime, !runtime.enabled)}
            />
          );
        })}
        {data?.deployments.length === 0 && (
          <p className="muted">No model deployments are registered yet.</p>
        )}
        {error && <p className="error">{error}</p>}
      </section>
    </>
  );
}
