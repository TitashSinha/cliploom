type Snapshot = { id: string; revision?: number };

/** Ignore responses for closed studios and earlier server revisions. */
export function acceptProject<T extends Snapshot>(current: T | null, incoming: T, route: string): T | null {
  if (route !== `studio/${incoming.id}`) return current;
  if (current?.id === incoming.id && (current.revision ?? 0) > (incoming.revision ?? 0)) return current;
  return incoming;
}
