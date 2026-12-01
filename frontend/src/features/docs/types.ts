import type { components } from "../../generated/api";
export type DocsDocument = components["schemas"]["DocsDocument"];
export type OpenApiSchema = {
  $ref?: string;
  type?: string;
  format?: string;
  description?: string;
  enum?: string[];
  default?: unknown;
  example?: unknown;
  properties?: Record<string, OpenApiSchema>;
  required?: string[];
  items?: OpenApiSchema;
};
export type OpenApiOperation = {
  summary?: string;
  description?: string;
  operationId?: string;
  tags?: string[];
  parameters?: Array<{ name: string; in: string; required?: boolean; schema?: { type?: string; format?: string; $ref?: string } }>;
  requestBody?: { required?: boolean; content?: Record<string, { schema?: OpenApiSchema; example?: unknown; examples?: Record<string, { summary?: string; description?: string; value?: unknown }> }> };
  responses?: Record<string, { description?: string; content?: Record<string, { schema?: OpenApiSchema }> }>;
};
export type OpenApiDocument = {
  info: { title: string; version: string };
  paths: Record<string, Record<string, OpenApiOperation>>;
  components?: { schemas?: Record<string, OpenApiSchema> };
};
