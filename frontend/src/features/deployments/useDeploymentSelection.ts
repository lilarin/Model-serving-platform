import { useEffect, useState } from "react";
import { getDeployments } from "./api";
import type { Deployment } from "./types";

export function useDeploymentSelection(apiKey: string) {
  const [deployments, setDeployments] = useState<Deployment[]>([]);
  const [selectedId, setSelectedId] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    void getDeployments(apiKey).then((page) => {
      setDeployments(page.items);
      setSelectedId((current) => current || page.items[0]?.deployment_id || "");
    }).catch((reason: unknown) => setError(String(reason)));
  }, [apiKey]);

  return {
    deployments,
    selected: deployments.find((deployment) => deployment.deployment_id === selectedId),
    selectedId,
    setSelectedId,
    error,
  };
}
