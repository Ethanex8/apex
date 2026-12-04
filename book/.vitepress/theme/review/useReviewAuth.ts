/**
 * Purpose: Reactive GitHub PAT authentication composable handling local/session storage, verification, and monotonic cancellation.
 * Usage: Instantiated once inside `PrReviewOverlay.vue` and tested directly under `node --test` via injected storage/verifier stubs.
 * Invariants: Stale async verifications never overwrite newer logins or logouts; 401/403 or `bad credentials` evict saved PATs while transient errors preserve them for retry.
 */

import { ref, type Ref } from 'vue'
import { verifyGitHubToken } from './githubClient.ts'
import type { AuthState } from './types.ts'

const REVOKED_TOKEN_RE = /\b(401|403)\b|bad credentials/i

/** Minimal Web Storage interface for SSR-safe and Node-testable credential persistence. */
export interface ReviewStorageLike {
  getItem(key: string): string | null
  setItem(key: string, value: string): void
  removeItem(key: string): void
}

/** Storage pair separating persistent cross-tab tokens from session-scoped tokens. */
export interface AuthStoragePair {
  local: ReviewStorageLike
  session: ReviewStorageLike
}

/** Dependency injection hooks for `createReviewAuth`. */
export interface ReviewAuthOptions {
  /** Target repository slug (`"owner/name"`), scoping browser storage keys. */
  repo: string
  /** Optional custom storage backend; defaults to browser `localStorage`/`sessionStorage`. */
  storage?: AuthStoragePair | null
  /** Optional token verification entrypoint; defaults to `verifyGitHubToken`. */
  verifyToken?: typeof verifyGitHubToken
  /** Hook invoked after an interactive `connectToken` verification succeeds. */
  onConnected?: () => Promise<void> | void
  /** Hook invoked after `forgetToken` clears credentials. */
  onDisconnected?: () => Promise<void> | void
}

/** Public reactive state and actions exposed by `createReviewAuth`. */
export interface ReviewAuthController {
  auth: Ref<AuthState>
  tokenInput: Ref<string>
  persistLocalToggle: Ref<boolean>
  authBusy: Ref<boolean>
  authError: Ref<string>
  restoreAuth(): Promise<void>
  connectToken(): Promise<void>
  forgetToken(): void
  markUnmounted(): void
}

/** Monotonic sequence and unmount gate preventing stale async responses from mutating auth state. */
interface AuthSeqGuard {
  bump(): number
  isStale(seq: number): boolean
}

/** Resolve browser `localStorage`/`sessionStorage` safely, returning `null` during SSR. */
function defaultAuthStorage(): AuthStoragePair | null {
  if (typeof window === 'undefined') return null
  try {
    return { local: window.localStorage, session: window.sessionStorage }
  } catch {
    return null
  }
}

/** Write or erase serialized PAT credentials in the chosen storage scope, clearing stale copies in the sibling scope. */
function writeStoredToken(
  storage: AuthStoragePair | null,
  storageKey: string,
  token: string,
  persistLocal: boolean,
): void {
  if (!storage) return
  try {
    storage.local.removeItem(storageKey)
    storage.session.removeItem(storageKey)
    if (!token) return
    const payload = JSON.stringify({ token, persistLocal })
    if (persistLocal) {
      storage.local.setItem(storageKey, payload)
    } else {
      storage.session.setItem(storageKey, payload)
    }
  } catch {
    // Ignore browser quota/privacy storage errors.
  }
}

/** Read and parse any stored PAT tuple (`{ token, persistLocal }`), flagging corrupt JSON entries cleanly. */
function readStoredToken(
  storage: AuthStoragePair | null,
  storageKey: string,
): { token: string; persistLocal: boolean; corrupt: boolean } {
  if (!storage) return { token: '', persistLocal: true, corrupt: false }
  let savedRaw: string | null = null
  let savedLocal = true
  try {
    savedRaw = storage.local.getItem(storageKey)
    if (!savedRaw) {
      savedRaw = storage.session.getItem(storageKey)
      savedLocal = false
    }
  } catch {
    return { token: '', persistLocal: true, corrupt: false }
  }
  if (!savedRaw) return { token: '', persistLocal: true, corrupt: false }
  try {
    const parsed = JSON.parse(savedRaw) as { token?: string; persistLocal?: boolean }
    return {
      token: (parsed.token ?? '').trim(),
      persistLocal: parsed.persistLocal ?? savedLocal,
      corrupt: false,
    }
  } catch {
    return { token: '', persistLocal: true, corrupt: true }
  }
}

/** Restore and validate a previously stored PAT, evicting revoked 401/403 tokens while keeping transient errors retryable. */
async function restoreSavedAuth(
  storage: AuthStoragePair | null,
  storageKey: string,
  verifyToken: typeof verifyGitHubToken,
  guard: AuthSeqGuard,
  auth: Ref<AuthState>,
  persistLocalToggle: Ref<boolean>,
  authError: Ref<string>,
): Promise<void> {
  const seq = guard.bump()
  const stored = readStoredToken(storage, storageKey)
  if (stored.corrupt) {
    writeStoredToken(storage, storageKey, '', true)
    return
  }
  if (!stored.token) return
  persistLocalToggle.value = stored.persistLocal
  try {
    const user = await verifyToken(stored.token)
    if (guard.isStale(seq)) return
    auth.value = {
      token: stored.token,
      login: user.login,
      avatarUrl: user.avatarUrl,
      persistLocal: stored.persistLocal,
    }
  } catch (err) {
    if (guard.isStale(seq)) return
    const msg = err instanceof Error ? err.message : String(err)
    if (REVOKED_TOKEN_RE.test(msg)) {
      writeStoredToken(storage, storageKey, '', true)
    } else {
      auth.value = {
        token: stored.token,
        login: '',
        avatarUrl: '',
        persistLocal: stored.persistLocal,
      }
      authError.value = `Could not verify saved GitHub token yet: ${msg}`
    }
  }
}

/** Verify an entered PAT interactively, persist storage scope preference, and notify `onConnected`. */
async function executeConnectToken(
  storage: AuthStoragePair | null,
  storageKey: string,
  verifyToken: typeof verifyGitHubToken,
  guard: AuthSeqGuard,
  refs: {
    auth: Ref<AuthState>
    tokenInput: Ref<string>
    persistLocalToggle: Ref<boolean>
    authBusy: Ref<boolean>
    authError: Ref<string>
  },
  onConnected?: () => Promise<void> | void,
): Promise<void> {
  const cleaned = refs.tokenInput.value.trim()
  if (!cleaned) {
    refs.authError.value = 'Paste a fine-grained GitHub PAT first.'
    return
  }
  const seq = guard.bump()
  refs.authBusy.value = true
  refs.authError.value = ''
  try {
    const user = await verifyToken(cleaned)
    if (guard.isStale(seq)) return
    refs.auth.value = {
      token: cleaned,
      login: user.login,
      avatarUrl: user.avatarUrl,
      persistLocal: refs.persistLocalToggle.value,
    }
    writeStoredToken(storage, storageKey, cleaned, refs.persistLocalToggle.value)
    refs.tokenInput.value = ''
    // Release `authBusy` once token verification finishes so subsequent thread fetches report `threadsLoading`.
    refs.authBusy.value = false
    await onConnected?.()
  } catch (err) {
    if (guard.isStale(seq)) return
    refs.authError.value = err instanceof Error ? err.message : 'Failed to verify GitHub token'
  } finally {
    if (!guard.isStale(seq)) {
      refs.authBusy.value = false
    }
  }
}

/** Create reactive GitHub PAT auth state and async verification actions cleanly decoupled from the Vue overlay. */
export function createReviewAuth(options: ReviewAuthOptions): ReviewAuthController {
  const storageKey = `apex-pr-review-auth:${options.repo}`
  const storage = options.storage !== undefined ? options.storage : defaultAuthStorage()
  const verifyToken = options.verifyToken ?? verifyGitHubToken

  const auth = ref<AuthState>({
    token: '',
    login: '',
    avatarUrl: '',
    persistLocal: true,
  })
  const tokenInput = ref('')
  const persistLocalToggle = ref(true)
  const authBusy = ref(false)
  const authError = ref('')

  let authSeq = 0
  let unmounted = false
  const guard: AuthSeqGuard = {
    bump: () => ++authSeq,
    isStale: (seq) => seq !== authSeq || unmounted,
  }

  return {
    auth,
    tokenInput,
    persistLocalToggle,
    authBusy,
    authError,
    restoreAuth: () =>
      restoreSavedAuth(storage, storageKey, verifyToken, guard, auth, persistLocalToggle, authError),
    connectToken: () =>
      executeConnectToken(
        storage,
        storageKey,
        verifyToken,
        guard,
        { auth, tokenInput, persistLocalToggle, authBusy, authError },
        options.onConnected,
      ),
    forgetToken: () => {
      authSeq += 1
      authBusy.value = false
      authError.value = ''
      auth.value = { token: '', login: '', avatarUrl: '', persistLocal: true }
      writeStoredToken(storage, storageKey, '', true)
      void options.onDisconnected?.()
    },
    markUnmounted: () => {
      unmounted = true
    },
  }
}
