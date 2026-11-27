import { apiClient, authHeaders } from "../../../shared/api/client";
import type { Page } from "../../../shared/api/types";
import type { Tenant, TenantWallet, TenantWithWallet } from "./types";

export async function getTenants(apiKey: string): Promise<Page<Tenant>> {
  const result = await apiClient.GET("/api/v1/admin/tenants", {
    params: { query: { page: 1, limit: 100 } }, headers: authHeaders(apiKey),
  });
  if (result.error) throw new Error("Failed to load tenants");
  return result.data;
}

export async function getTenantWallets(apiKey: string, tenantIds: string[]): Promise<TenantWallet[]> {
  const result = await apiClient.POST("/api/v1/admin/tenant-wallets", {
    headers: authHeaders(apiKey),
    body: { tenant_ids: tenantIds },
  });
  if (result.error) throw new Error("Failed to load tenant wallets");
  return result.data;
}

export async function allocateTenantEur(apiKey: string, tenantId: string, amount: string): Promise<TenantWallet> {
  const result = await apiClient.POST("/api/v1/admin/tenants/{tenant_id}/credits", {
    params: { path: { tenant_id: tenantId } }, headers: authHeaders(apiKey),
    body: { amount_eur: amount },
  });
  if (result.error) throw new Error("Failed to credit tenant wallet");
  return result.data;
}

export async function getTenantsWithWallets(apiKey: string): Promise<TenantWithWallet[]> {
  const tenants = await getTenants(apiKey);
  const wallets = await getTenantWallets(
    apiKey,
    tenants.items.map(({ tenant_id }) => tenant_id),
  );
  const walletsByTenant = new Map(wallets.map((wallet) => [wallet.tenant_id, wallet]));
  return tenants.items.map((tenant) => {
    return {
      ...tenant,
      wallet: walletsByTenant.get(tenant.tenant_id) ?? null,
    };
  });
}

