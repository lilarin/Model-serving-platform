import { apiClient, authHeaders } from "../../shared/api/client";
import type { Page } from "../../shared/api/types";
import type { Balance, EurLedgerEntry } from "./types";

export async function getBalance(apiKey: string): Promise<Balance> {
  const result = await apiClient.GET("/api/v1/billing/balance", {
    headers: authHeaders(apiKey),
  });
  if (result.error) throw new Error("Failed to load EUR balance");
  return result.data;
}

export async function getBillingLedger(apiKey: string, page: number, limit: number, expensesOnly: boolean): Promise<Page<EurLedgerEntry>> {
  const result = await apiClient.GET("/api/v1/billing/ledger", {
    params: { query: { page, limit, expenses_only: expensesOnly } }, headers: authHeaders(apiKey),
  });
  if (result.error) throw new Error("Failed to load billing activity");
  return result.data;
}

