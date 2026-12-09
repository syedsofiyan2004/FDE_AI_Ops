type Revision = { id: string; version: number };

export function requestedRevision(search: string): { version: string | null; id: string | null } | null {
  const params = new URLSearchParams(search);
  if (!params.has("version") && !params.has("revisionId")) return null;
  return { version: params.get("version"), id: params.get("revisionId") };
}

export function selectRevision<T extends Revision>(
  revisions: T[], request: ReturnType<typeof requestedRevision>, fallback: T | undefined,
): T | undefined {
  if (request === null) return fallback;
  return revisions.find(({ version, id }) =>
    String(version) === request.version && (request.id === null || id === request.id));
}

export function revisionQuery(version: number, id: string) {
  return `?version=${version}&revisionId=${encodeURIComponent(id)}`;
}
