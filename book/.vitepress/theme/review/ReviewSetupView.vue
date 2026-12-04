<!--
  Purpose: GitHub Fine-Grained PAT setup card and overlay display preferences inside the review drawer.
  Usage: Mounted inside `ReviewDrawerPanel.vue` when `view === 'setup'`.
  Invariants: Preserves exact token storage scope instructions, Forget Token reset, and left-gutter toggle.
-->
<script setup lang="ts">
import type { AuthState } from './types'

defineProps<{
  repo: string
  auth: AuthState
  tokenInput: string
  persistLocalToggle: boolean
  authBusy: boolean
  authError: string
  showGutter: boolean
}>()

const emit = defineEmits<{
  'update:tokenInput': [value: string]
  'update:persistLocalToggle': [value: boolean]
  'update:showGutter': [value: boolean]
  connect: []
  forget: []
}>()

/** Forward token input updates upward cleanly without mutating props. */
function onTokenInput(event: Event): void {
  const el = event.target as HTMLInputElement
  emit('update:tokenInput', el.value)
}

/** Forward persistence checkbox toggles upward cleanly without mutating props. */
function onPersistChange(event: Event): void {
  const el = event.target as HTMLInputElement
  emit('update:persistLocalToggle', el.checked)
}

/** Forward left-gutter checkbox toggles upward cleanly without mutating props. */
function onShowGutterChange(event: Event): void {
  const el = event.target as HTMLInputElement
  emit('update:showGutter', el.checked)
}
</script>

<template>
  <div class="apex-drawer-body">
    <div class="apex-card">
      <strong>One-Time GitHub Setup per Browser</strong>
      <div style="font-size: 13px; color: var(--vp-c-text-2); line-height: 1.5">
        Save a <strong>Fine-Grained PAT</strong> scoped strictly to <code>{{ repo }}</code> with:
        <strong>Pull requests: Read and write</strong>,
        <strong>Contents: Read and write</strong> (required by GitHub to resolve/reopen inline threads via GraphQL),
        and <strong>Issues: Read and write</strong>.
        It is reused automatically across all future Apex PR previews until expiration.
      </div>
      <div style="display: flex; flex-wrap: wrap; gap: 6px">
        <a
          href="https://github.com/settings/personal-access-tokens/new"
          target="_blank"
          rel="noreferrer"
          class="apex-rev-btn"
          style="text-decoration: none"
        >
          Create Scoped Token ↗
        </a>
        <a
          href="https://github.com/settings/personal-access-tokens"
          target="_blank"
          rel="noreferrer"
          class="apex-rev-btn"
          style="text-decoration: none"
        >
          Manage Existing Tokens ↗
        </a>
      </div>
    </div>

    <div v-if="auth.token" class="apex-card">
      <div class="apex-meta-row">
        <span v-if="auth.login">Connected as <strong>@{{ auth.login }}</strong></span>
        <span v-else>Saved GitHub token (verification pending)</span>
        <span class="apex-mode-badge is-ok">
          {{ auth.persistLocal ? 'Saved across all PRs' : 'This tab only' }}
        </span>
      </div>
      <div v-if="authError" class="apex-error-banner">{{ authError }}</div>
      <button type="button" class="apex-rev-btn" @click="emit('forget')">
        Forget Token
      </button>
    </div>

    <div v-else class="apex-card">
      <input
        :value="tokenInput"
        type="password"
        class="apex-input"
        placeholder="github_pat_..."
        autocomplete="off"
        @input="onTokenInput"
      />
      <label style="font-size: 12.5px; display: flex; align-items: center; gap: 6px; cursor: pointer">
        <input :checked="persistLocalToggle" type="checkbox" @change="onPersistChange" />
        Remember across all PR previews in this browser
      </label>
      <div v-if="authError" class="apex-error-banner">{{ authError }}</div>
      <button
        type="button"
        class="apex-rev-btn is-primary"
        :disabled="authBusy"
        @click="emit('connect')"
      >
        {{ authBusy ? 'Verifying…' : 'Verify & Connect' }}
      </button>
    </div>

    <div class="apex-card">
      <strong>Display Options</strong>
      <label style="font-size: 13px; display: flex; align-items: center; gap: 6px; cursor: pointer">
        <input :checked="showGutter" type="checkbox" @change="onShowGutterChange" />
        Highlight added PR lines in left gutter
      </label>
    </div>
  </div>
</template>
