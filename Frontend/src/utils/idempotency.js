export const generateIdempotencyKey = () => {
  if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
    return crypto.randomUUID();
  }
  return `idem-${Date.now()}-${Math.random().toString(36).slice(2, 12)}`;
};

/**
 * Reuse the exact same Idempotency-Key when retrying or double-submitting an unchanged form payload,
 * and automatically mint a fresh key when the user changes any form input.
 */
export const getOrCreateAttemptIdempotencyKey = (attemptRef, fingerprint) => {
  if (attemptRef.current && attemptRef.current.fingerprint === fingerprint) {
    return attemptRef.current.key;
  }
  const key = generateIdempotencyKey();
  attemptRef.current = { fingerprint, key };
  return key;
};
