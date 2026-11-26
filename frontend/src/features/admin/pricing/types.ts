export type AdminDeploymentPrice = {
  deployment_id: string;
  deployment_name: string;
  is_public: boolean;
  is_configured: boolean;
  input_eur_per_million: string;
  output_eur_per_million: string;
  updated_at?: string;
};

export type DeploymentRate = Pick<
  AdminDeploymentPrice,
  "deployment_id" | "input_eur_per_million" | "output_eur_per_million" | "updated_at"
>;
