/**
 * Purpose: Markdown-it fence plugin for exact 1-indexed `#Lstart-Lend` source transclusions and `<MermaidDiagram>` rendering.
 * Usage: Registered inside `book/.vitepress/config.mts` via `lineTransclusionPlugin(md)`.
 * Invariants: Fails fast on missing files, malformed `#L...` selectors, or out-of-range line numbers; preserves non-line named `#region` selectors for VitePress.
 */
import fs from 'node:fs'
import path from 'node:path'
import type MarkdownIt from 'markdown-it'

/** Minimal markdown-it fenced code token fields inspected by line transclusion. */
interface FenceToken {
  info: string
  content: string
  src?: [string, string]
}

/** Markdown-it render environment carrying VitePress HMR `includes` paths. */
interface FenceEnv {
  includes?: unknown[]
}

/** Validated line-range slice resolved from an `@/...#L...` transclusion directive. */
export interface TranscludedSlice {
  startLine: number
  endLine: number
  content: string
}

const LINE_SELECTOR_RE = /^L(\d+)(?:-L?(\d+))?$/
const MALFORMED_LINE_SELECTOR_RE = /^L(?:\d|[^a-zA-Z]|$)/

/** Read `srcPath` and slice 1-indexed `[startLine, endLine]`, or return `null` when `regionName` is a non-line named region. */
export function resolveTranscludedLines(srcPath: string, regionName: string): TranscludedSlice | null {
  const lineMatch = regionName?.match(LINE_SELECTOR_RE)
  if (!lineMatch) {
    // Reject malformed `#L...` line selectors (e.g. `#L`, `#L10-abc`) without blocking named `#L...` regions such as `#Loop`.
    if (srcPath && regionName && MALFORMED_LINE_SELECTOR_RE.test(regionName)) {
      throw new Error(`Malformed line transclusion selector #${regionName} for ${srcPath}`)
    }
    return null
  }
  if (!srcPath) {
    return null
  }
  if (!fs.existsSync(srcPath)) {
    throw new Error(`Transclusion source file not found: ${srcPath}#${regionName}`)
  }

  const startLine = Number.parseInt(lineMatch[1], 10)
  const endLine = lineMatch[2] ? Number.parseInt(lineMatch[2], 10) : startLine
  const rawText = fs.readFileSync(srcPath, 'utf-8').replace(/\r\n/g, '\n')
  const rawLines = rawText.split('\n')
  const allLines = rawText.endsWith('\n') ? rawLines.slice(0, -1) : rawLines

  if (startLine < 1 || endLine < startLine || endLine > allLines.length) {
    throw new Error(
      `Invalid transclusion range #${regionName} for ${srcPath} (${allLines.length} lines)`,
    )
  }

  return {
    startLine,
    endLine,
    content: allLines.slice(startLine - 1, endLine).join('\n') + '\n',
  }
}

/** Mutate a fenced token in place when its `src` specifies an exact `#L...` line range. */
function applyLineTransclusion(token: FenceToken, env: FenceEnv | undefined): void {
  if (!token.src) {
    return
  }
  const [srcPath, regionName] = token.src
  const slice = resolveTranscludedLines(srcPath, regionName)
  if (!slice) {
    return
  }

  // Register the source file with VitePress HMR so edits trigger live rebuilds.
  if (env?.includes && Array.isArray(env.includes)) {
    env.includes.push(srcPath)
  }

  token.content = slice.content
  const baseName = path.basename(srcPath)
  const rangeLabel =
    slice.startLine === slice.endLine ? `L${slice.startLine}` : `L${slice.startLine}–L${slice.endLine}`
  token.info = token.info.replace(/\[([^\]]+)\]/, `[${baseName} (${rangeLabel})]`)
  if (/:line-numbers\b/.test(token.info)) {
    token.info = token.info.replace(/:line-numbers(?:=\d+)?/, `:line-numbers=${slice.startLine}`)
  } else {
    token.info = `${token.info.trim()} :line-numbers=${slice.startLine}`
  }
  // Clear `token.src` so VitePress's downstream snippet processor does not overwrite our slice.
  delete token.src
}

/** Register exact line-range transclusion and `<MermaidDiagram>` fence rendering on `md`. */
export function lineTransclusionPlugin(md: MarkdownIt): void {
  const defaultFence =
    md.renderer.rules.fence ??
    ((tokens, idx, options, _env, self) => self.renderToken(tokens, idx, options))

  md.renderer.rules.fence = (tokens, idx, options, env, self) => {
    const token = tokens[idx] as FenceToken
    applyLineTransclusion(token, env as FenceEnv | undefined)

    if (token.info.trim() === 'mermaid') {
      return `<MermaidDiagram code="${encodeURIComponent(token.content)}" />\n`
    }
    return defaultFence(tokens, idx, options, env, self)
  }
}
