/**
 * Purpose: Encode and decode hidden HTML preview markers, Antigravity attributions, and Markdown fallback review bundles.
 * Usage: Imported by `threadFetcher.ts`, `reviewSubmitter.ts`, `githubClient.ts`, and `githubClient.test.mts`.
 * Invariants: All regexes and formatters round-trip `apex-preview-loc`, `apex-preview-reply-to`, `apex-preview-resolved`, and `apex-preview-state` markers without mangling human prose; invalid paths or line bounds fail fast.
 */

import type {
  DraftComment,
  DraftReplyTarget,
  DraftResolveTarget,
  PrReviewMeta,
} from './types.ts'

export const PREVIEW_BOT_MARKER = '<!-- apex-book-preview -->'
export const PREVIEW_RESOLVED_MARKER = '<!-- apex-preview-resolved: 1 -->'
export const PREVIEW_LOC_RE =
  /<!--\s*apex-preview-loc:\s*path=([^\s>]+?)(?:\s+line=(\d+)(?:-(\d+))?)?\s*-->/
export const PREVIEW_RESOLVED_RE = /<!--\s*apex-preview-resolved:\s*1\s*-->/
export const PREVIEW_REPLY_RE = /<!--\s*apex-preview-reply-to:\s*(\d+)\s*-->/
export const PREVIEW_STATE_RE =
  /<!--\s*apex-preview-state:\s*root=(\d+)\s+resolved=(0|1)\s*-->/
const AGENT_ATTRIBUTION_RE =
  /^\s*(?:🤖\s*)?(?:\*\*\s*)?\[Antigravity\]\s*(?:\*\*)?(?:[:\-—]\s*|\s*\n+)?/i

/** Format the hidden HTML marker pinning a fallback comment to a repo file and line range. */
export function buildPreviewLocMarker(path: string, lineSpec: string): string {
  return `<!-- apex-preview-loc: path=${path} line=${lineSpec} -->`
}

/** Format the hidden HTML marker linking a conversation reply back to its parent root comment ID. */
export function buildPreviewReplyMarker(rootCommentId: number): string {
  return `<!-- apex-preview-reply-to: ${rootCommentId} -->`
}

/** Format the hidden HTML state-override marker recording resolve/reopen actions on unowned threads. */
export function buildPreviewStateMarker(rootCommentId: number, resolved: boolean): string {
  return `<!-- apex-preview-state: root=${rootCommentId} resolved=${resolved ? 1 : 0} -->`
}

/** Prefix every line of a multi-line excerpt so Markdown blockquotes never break onto plain text lines. */
export function formatMarkdownBlockquote(text: string, prefix = '> '): string {
  return text
    .split(/\r?\n/)
    .map((line) => `${prefix}${line}`)
    .join('\n')
}

/** Strip any prior resolved markers and append `PREVIEW_RESOLVED_MARKER` iff `resolved` is true. */
export function toggleResolvedMarker(rawBody: string, resolved: boolean): string {
  const stripped = rawBody
    .replace(new RegExp(PREVIEW_RESOLVED_RE.source, 'g'), '')
    .trimEnd()
  return resolved ? `${stripped}\n\n${PREVIEW_RESOLVED_MARKER}` : stripped
}

/**
 * Parse and strip hidden `apex-preview-*` HTML location, reply-target, and resolved markers
 * from a GitHub comment or review body.
 */
export function parsePreviewLocationMarker(body: string): {
  path: string | null
  startLine: number | null
  line: number | null
  isResolved: boolean
  replyToId: number | null
  cleanedBody: string
} {
  const locMatch = PREVIEW_LOC_RE.exec(body)
  const replyMatch = PREVIEW_REPLY_RE.exec(body)
  const isResolved = PREVIEW_RESOLVED_RE.test(body)
  const rangeStart = locMatch?.[2] ? Number.parseInt(locMatch[2], 10) : null
  const rangeEnd = locMatch?.[3] ? Number.parseInt(locMatch[3], 10) : null
  // Single-line markers (`line=N`) encode `startLine=null, line=N`; ranges (`line=A-B`) populate both endpoints.
  const startLine = rangeEnd !== null ? rangeStart : null
  const line = rangeEnd ?? rangeStart
  const replyToId = replyMatch?.[1] ? Number.parseInt(replyMatch[1], 10) : null
  const cleanedBody = body
    .replace(new RegExp(PREVIEW_LOC_RE.source, 'g'), '')
    .replace(new RegExp(PREVIEW_RESOLVED_RE.source, 'g'), '')
    .replace(new RegExp(PREVIEW_REPLY_RE.source, 'g'), '')
    .trim()
  return {
    path: locMatch?.[1] ?? null,
    startLine,
    line,
    isResolved,
    replyToId,
    cleanedBody,
  }
}

/** Detect and strip a leading Antigravity agent attribution marker so preview cards distinguish agent replies. */
export function parseAgentAttribution(body: string): {
  isAgent: boolean
  cleanedBody: string
} {
  const match = AGENT_ATTRIBUTION_RE.exec(body)
  if (!match) {
    return { isAgent: false, cleanedBody: body }
  }
  const stripped = body.slice(match[0].length).trim()
  return {
    isAgent: true,
    cleanedBody: stripped || body,
  }
}

/** Build a fallback comment body quoting the target passage and embedding a parseable location marker. */
export function formatPreviewLocationBody(
  body: string,
  path: string,
  startLine: number,
  endLine: number,
  quote?: string,
  sectionTitle?: string,
): string {
  const trimmedPath = path.trim()
  if (!trimmedPath || /[\s>]/.test(trimmedPath)) {
    throw new Error(`Invalid preview location path "${path}".`)
  }
  if (
    !Number.isInteger(startLine) ||
    startLine < 1 ||
    !Number.isInteger(endLine) ||
    endLine < startLine
  ) {
    throw new Error(
      `Invalid preview location line range ${String(startLine)}-${String(endLine)} for "${trimmedPath}".`,
    )
  }
  const trimmed = body.trim()
  const rangeLabel = endLine > startLine ? `${startLine}-${endLine}` : `${startLine}`
  const marker = buildPreviewLocMarker(trimmedPath, rangeLabel)
  if (!quote) {
    return `${trimmed}\n\n${marker}`
  }
  const ctx = sectionTitle ? ` (${sectionTitle})` : ''
  return `> **\`${trimmedPath}:${rangeLabel}\`**${ctx}\n${formatMarkdownBlockquote(quote)}\n\n${trimmed}\n\n${marker}`
}

/** Render a single queued draft item as Markdown bullet lines for clipboard fallback export. */
function formatBundleDraftLines(item: DraftComment): string[] {
  if (item.kind === 'reply') {
    const target = (item as { replyTarget?: DraftReplyTarget }).replyTarget
    if (!target) throw new Error(`Reply draft "${item.id}" is missing replyTarget metadata.`)
    const loc = target.line ? `L${target.line}, ` : ''
    return [`- **Reply to @${target.author}** (${loc}#${target.rootCommentId}): ${item.body.trim()}`]
  }
  if (item.kind === 'resolve') {
    const target = (item as { resolveTarget?: DraftResolveTarget }).resolveTarget
    if (!target) throw new Error(`Resolve draft "${item.id}" is missing resolveTarget metadata.`)
    const loc = target.line ? `L${target.line}, ` : ''
    const verb = target.resolved ? 'Resolve' : 'Reopen'
    return [`- **${verb} thread** (${loc}#${target.rootCommentId})`]
  }
  if (!item.path) {
    return [`- **Top-level PR comment**: ${item.body.trim()}`]
  }
  const span =
    item.endLine > item.startLine
      ? `L${item.startLine}-L${item.endLine}`
      : `L${item.startLine}`
  const ctx = item.sectionTitle ? ` — ${item.sectionTitle}` : ''
  const out = [`- **${span}** (${item.blockKind}${ctx}): ${item.body.trim()}`]
  if (item.quote) {
    out.push(formatMarkdownBlockquote(item.quote, '  > '))
  }
  return out
}

/**
 * Formats queued drafts into a portable Markdown review checklist for zero-token fallback.
 */
export function formatMarkdownBundle(
  meta: PrReviewMeta,
  drafts: DraftComment[],
  summaryBody: string,
): string {
  const lines: string[] = [`## Inline Preview Review — PR #${meta.prNumber}`]
  if (summaryBody.trim()) {
    lines.push('', summaryBody.trim())
  }
  const byFile = new Map<string, DraftComment[]>()
  for (const d of drafts) {
    const bucket = byFile.get(d.path) ?? []
    bucket.push(d)
    byFile.set(d.path, bucket)
  }
  for (const [filePath, items] of byFile.entries()) {
    lines.push('', `### \`${filePath || `PR #${meta.prNumber}`}\``)
    for (const item of items) {
      lines.push(...formatBundleDraftLines(item))
    }
  }
  return lines.join('\n')
}
