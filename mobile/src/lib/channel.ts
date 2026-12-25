/**
 * The pilot channel a family came from (a /j/<tag> join link, e.g. a housing society's). Remembered until the
 * account is created, then sent with it so the pilot report can count families by channel. Only the tag: no
 * personal data. On the web it survives a reload; in the native app it lasts for the session.
 */
const KEY = 'fhg.via';
let pending: string | null = null;

export function setPendingChannel(tag: string): void {
  if (!/^[a-z0-9][a-z0-9-]{1,39}$/.test(tag)) return;
  pending = tag;
  try { globalThis.localStorage?.setItem(KEY, tag); } catch { /* native or private mode */ }
}

export function pendingChannel(): string | null {
  if (pending) return pending;
  try { return globalThis.localStorage?.getItem(KEY) ?? null; } catch { return null; }
}

export function clearPendingChannel(): void {
  pending = null;
  try { globalThis.localStorage?.removeItem(KEY); } catch { /* ignore */ }
}
