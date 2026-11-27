export type Tenant = { tenant_id: string; email: string };
export type TenantWallet = {
  tenant_id: string;
  available_eur: string;
  reserved_eur: string;
};
export type TenantWithWallet = Tenant & { wallet: TenantWallet | null };
