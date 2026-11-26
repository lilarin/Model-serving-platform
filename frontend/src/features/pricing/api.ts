import { apiClient } from "../../shared/api/client";
import type { PublicDeploymentPrice } from "./types";

export async function getPublicPrices(): Promise<PublicDeploymentPrice[]> {
  const result = await apiClient.GET("/api/v1/pricing");
  if (result.error) throw new Error("Failed to load model prices");
  return result.data;
}

