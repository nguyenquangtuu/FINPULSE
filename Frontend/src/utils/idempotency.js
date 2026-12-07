export function getIdempotencyKey(attemptRef, payload) {
  const fingerprint = JSON.stringify(payload);
  if (!attemptRef.current || attemptRef.current.fingerprint !== fingerprint) {
    const key = globalThis.crypto?.randomUUID?.()
      || `${Date.now()}-${Math.random().toString(36).slice(2)}-${Math.random().toString(36).slice(2)}`;
    attemptRef.current = {
      fingerprint,
      key,
    };
  }
  return attemptRef.current.key;
}

export const getOrCreateAttemptIdempotencyKey = getIdempotencyKey;
