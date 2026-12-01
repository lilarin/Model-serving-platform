import { apiClient } from "../../shared/api/client";
import type { OpenApiDocument } from "./types";
import openApiDocument from "../../../openapi.json";

export async function getDocs() {
  const result = await apiClient.GET("/api/v1/docs");
  if (result.error) throw new Error("Failed to load documentation");
  return result.data;
}

export async function getOpenApi(): Promise<OpenApiDocument> {
  return openApiDocument as OpenApiDocument;
}

