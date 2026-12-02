import { CopyButton } from "../../../shared/components/CopyButton";
import type { OpenApiDocument, OpenApiOperation, OpenApiSchema } from "../types";

type ApiOperationEntry = { path: string; method: string; operation: OpenApiOperation };

function openApiEntries(spec: OpenApiDocument): ApiOperationEntry[] {
  const allowedPaths = new Set(["/v1/models", "/v1/chat/completions"]);
  return Object.entries(spec.paths).flatMap(([path, pathItem]) =>
    allowedPaths.has(path)
      ? Object.entries(pathItem ?? {})
          .filter(([method]) => ["get", "post"].includes(method))
          .map(([method, operation]) => ({
            path,
            method: method.toUpperCase(),
            operation: operation as OpenApiOperation,
          }))
      : [],
  );
}

function openApiId(path: string, method: string) {
  return `api-${method.toLowerCase()}-${path.replace(/[^a-zA-Z0-9]+/g, "-")}`;
}

function schemaLabel(schema: OpenApiSchema | undefined) {
  if (!schema) return "—";
  return schema.$ref?.split("/").at(-1) ?? schema.type ?? "object";
}

function resolvedSchema(
  spec: OpenApiDocument,
  schema: OpenApiSchema,
  references = new Set<string>(),
): { schema: OpenApiSchema; references: Set<string>; circular: boolean } {
  let current = schema;
  const resolvedReferences = new Set(references);
  let circular = false;

  while (current.$ref) {
    const name = current.$ref.split("/").at(-1);
    if (!name) break;
    if (resolvedReferences.has(name)) {
      circular = true;
      break;
    }

    const referenced = spec.components?.schemas?.[name];
    if (!referenced) break;

    resolvedReferences.add(name);
    current = referenced;
  }

  return { schema: current, references: resolvedReferences, circular };
}

function schemaFields(
  spec: OpenApiDocument,
  schema: OpenApiSchema | undefined,
  prefix = "",
  references = new Set<string>(),
): Array<{ field: string; type: string; required: boolean; description: string | undefined }> {
  if (!schema) return [];
  const {
    schema: resolved,
    references: resolvedReferences,
    circular,
  } = resolvedSchema(
    spec,
    schema,
    references,
  );
  if (circular) return [];
  return Object.entries(resolved.properties ?? {}).flatMap(([field, fieldSchema]) => {
    const fullField = `${prefix}${field}`;
    const current = {
      field: fullField,
      type: schemaLabel(fieldSchema),
      required: resolved.required?.includes(field) ?? false,
      description: fieldSchema.description,
    };
    const nested = fieldSchema.items
      ? schemaFields(spec, fieldSchema.items, `${fullField}[].`, resolvedReferences)
      : fieldSchema.$ref || fieldSchema.properties
        ? schemaFields(spec, fieldSchema, `${fullField}.`, resolvedReferences)
        : [];
    return [current, ...nested];
  });
}

function schemaExample(
  spec: OpenApiDocument,
  schema: OpenApiSchema | undefined,
  references = new Set<string>(),
): unknown {
  if (!schema) return null;
  if (schema.example !== undefined) return schema.example;
  if (schema.default !== undefined) return schema.default;
  const {
    schema: resolved,
    references: resolvedReferences,
    circular,
  } = resolvedSchema(
    spec,
    schema,
    references,
  );
  if (circular) return null;
  if (resolved.properties) {
    return Object.fromEntries(
      Object.entries(resolved.properties).map(([name, property]) => [
        name,
        schemaExample(spec, property, resolvedReferences),
      ]),
    );
  }
  if (resolved.type === "array") return [];
  if (resolved.type === "integer" || resolved.type === "number") return 0;
  if (resolved.type === "boolean") return false;
  return "";
}

function ApiCopyButton({ value }: { value: string }) {
  return <CopyButton className="api-copy" value={value} label="Copy cURL" />;
}

export function ApiReference({ spec }: { spec: OpenApiDocument }) {
  const entries = openApiEntries(spec);
  return (
    <section id="api-reference" className="api-reference">
      <div className="api-reference-head">
        <p className="eyebrow">04 / API reference</p>
        <h2>Use the public model interface.</h2>
        <p>
          Only the model catalog and chat generation operations are shown. Endpoints,
          fields, examples and responses come from the published OpenAPI contract.
        </p>
      </div>
      <div className="api-reference-list">
        {entries.map(({ path, method, operation }) => {
          const requestMedia = Object.values(operation.requestBody?.content ?? {})[0];
          const requestSchema = requestMedia?.schema;
          const mediaExample =
            requestMedia?.example ?? Object.values(requestMedia?.examples ?? {})[0]?.value;
          const requestExample = requestSchema
            ? JSON.stringify(mediaExample ?? schemaExample(spec, requestSchema), null, 2)
            : "";
          const curl = [
            `curl -X ${method} ${window.location.origin}${path}`,
            '  -H "Authorization: Bearer platform_<api-key>"',
            ...(requestSchema
              ? [
                  '  -H "Content-Type: application/json"',
                  `  -d '${requestExample.replaceAll("'", "'\\''")}'`,
                ]
              : []),
          ].join(" \\\n");

          return (
            <article
              id={openApiId(path, method)}
              className="api-operation"
              key={`${method}-${path}`}
            >
              <div className="api-operation-top">
                <span className={`api-method api-method-${method.toLowerCase()}`}>
                  {method}
                </span>
                <code>{path}</code>
                <ApiCopyButton value={curl} />
              </div>
              <h3>{operation.summary ?? operation.operationId ?? "Endpoint"}</h3>
              {operation.description && <p>{operation.description}</p>}
              {method === "POST" && path === "/v1/chat/completions" && (
                <p className="api-model-id-note">
                  Replace <code>REPLACE_WITH_MODEL_ID_FROM_GET_V1_MODELS</code> with a
                  model ID returned by <code>GET /v1/models</code>.
                </p>
              )}
              {operation.parameters && operation.parameters.length > 0 && (
                <div className="api-detail">
                  <small>Parameters</small>
                  {operation.parameters.map((parameter) => (
                    <span key={`${parameter.in}-${parameter.name}`}>
                      <code>{parameter.name}</code> · {parameter.in}
                      {parameter.required ? " · required" : ""} ·{" "}
                      {parameter.schema?.format ?? parameter.schema?.type ?? "value"}
                    </span>
                  ))}
                </div>
              )}
              {requestSchema && (
                <div className="api-detail">
                  <small>Request body · {schemaLabel(requestSchema)}</small>
                  {schemaFields(spec, requestSchema).map((field) => (
                    <span key={field.field}>
                      <code>{field.field}</code> · {field.type}
                      {field.required ? " · required" : ""}
                      {field.description ? ` · ${field.description}` : ""}
                    </span>
                  ))}
                  <pre className="api-example">
                    <code>{requestExample}</code>
                  </pre>
                </div>
              )}
              <div className="api-detail">
                <small>Responses</small>
                {Object.entries(operation.responses ?? {}).map(([status, response]) => (
                  <span key={status}>
                    <code>{status}</code> · {response.description ?? "response"}
                    {Object.values(response.content ?? {})
                      .map((content) => ` · ${schemaLabel(content.schema)}`)
                      .join("")}
                  </span>
                ))}
              </div>
            </article>
          );
        })}
      </div>
    </section>
  );
}
