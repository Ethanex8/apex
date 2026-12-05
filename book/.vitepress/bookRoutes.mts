/**
 * Purpose: Single source of truth for Apex textbook routes, VitePress path rewrites, repository URL, and serif theme constants.
 * Usage: Imported by VitePress config, markdown plugins, sidebar generation, Layout.vue, and the PR review overlay.
 * Invariants: Only pure constants and deterministic path helpers belong here (zero Node built-ins) so browser and Node 22 `--test` share identical routing.
 */

/** Canonical GitHub repository base URL shared across VitePress theme links and code plugins. */
export const GITHUB_REPO_URL = 'https://github.com/Ethanex8/apex'
/** `localStorage` key persisting user serif vs. sans-serif reading typography preference. */
export const SERIF_STORAGE_KEY = 'apex-book-serif'
/** CSS root class toggled on `<html>` when serif reading mode is active. */
export const SERIF_CLASS_NAME = 'book-serif-mode'

/** VitePress `rewrites` table mapping repository source paths to published textbook output paths. */
export const BOOK_REWRITES: Record<string, string> = {
  'book/index.md': 'index.md',
  'book/notation.md': 'notation.md',
  'book/reading-list.md': 'reading-list.md',
  'VISION.md': 'vision.md',
  'systems/:sys/chapters/:chapter.md': ':sys/:chapter.md',
  'systems/:sys/reference/:doc.md': ':sys/reference/:doc.md',
}

/** Map a repository-relative markdown path to its published VitePress route, or `null` for non-textbook/excluded pages (such as `systems/<sys>/README.md`). */
export function mapRepoPathToBookRoute(repoPath: string): string | null {
  if (repoPath === 'book/index.md') return '/'
  if (repoPath === 'book/notation.md') return '/notation'
  if (repoPath === 'book/reading-list.md') return '/reading-list'
  if (repoPath === 'VISION.md') return '/vision'

  const sysChapter = repoPath.match(/^systems\/([a-z0-9_-]+)\/chapters\/([^/]+)\.md$/)
  if (sysChapter) return `/${sysChapter[1]}/${sysChapter[2]}`

  const sysRef = repoPath.match(/^systems\/([a-z0-9_-]+)\/reference\/([^/]+)\.md$/)
  if (sysRef) return `/${sysRef[1]}/reference/${sysRef[2]}`

  return null
}
