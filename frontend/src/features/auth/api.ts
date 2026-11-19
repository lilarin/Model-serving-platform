import { apiClient } from "../../shared/api/client";
import type { Auth } from "../../shared/types/auth";

export async function register(email: string, password: string): Promise<Auth> {
  const result = await apiClient.POST("/api/v1/auth/register", {
    body: { email, password },
  });
  if (result.error) throw new Error("Could not create account");
  return result.data;
}

export async function login(email: string, password: string): Promise<Auth> {
  const result = await apiClient.POST("/api/v1/auth/login", {
    body: { email, password },
  });
  if (result.error) throw new Error("Invalid email or password");
  return result.data;
}

