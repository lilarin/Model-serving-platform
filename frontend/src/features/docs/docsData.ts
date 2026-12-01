import { getDocs, getOpenApi } from "./api";

export type DocsDocumentData = Awaited<ReturnType<typeof getDocs>>;
export type DocsData = [DocsDocumentData, Awaited<ReturnType<typeof getOpenApi>>];
let data: DocsData | undefined;
let pending: Promise<DocsData> | undefined;
let docsDocument: DocsDocumentData | undefined;
let docsDocumentPending: Promise<DocsDocumentData> | undefined;

export function loadDocsDocument(): Promise<DocsDocumentData> {
  if (docsDocument) return Promise.resolve(docsDocument);
  return docsDocumentPending ??= getDocs().then((document) => {
    docsDocument = document;
    return document;
  }).catch((error: unknown) => {
    docsDocumentPending = undefined;
    throw error;
  });
}

function fetchDocs(): Promise<DocsData> {
  return Promise.all([loadDocsDocument(), getOpenApi()]);
}

export const cachedDocs = () => data;
export function loadDocs() {
  return pending ??= fetchDocs().then((result) => {
    data = result;
    return result;
  }).catch((error: unknown) => {
    pending = undefined;
    throw error;
  });
}
