/**
 * Purpose: VitePress site, markdown plugin, code transclusion, and PR preview configuration for the Apex textbook.
 * Usage: Evaluated automatically by VitePress (`npm --prefix book run build|dev`); reads `BOOK_BASE` and `APEX_PR_META_FILE`.
 * Invariants: Treats `..` (repo root) as `srcDir`, rewrites chapters cleanly to `:<sys>/<chapter>`, and fails fast on invalid line transclusions or malformed explicit PR metadata.
 */
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { defineConfig } from 'vitepress'
import {
  BOOK_REWRITES,
  GITHUB_REPO_URL,
  SERIF_CLASS_NAME,
  SERIF_STORAGE_KEY,
} from './bookRoutes.mts'
import { lineTransclusionPlugin } from './plugins/lineTransclusion.mts'
import { repoCodeLinksPlugin } from './plugins/repoCodeLinks.mts'
import { sourceLineMapPlugin } from './plugins/sourceLineMap.mts'
import { buildTextbookSidebar } from './roadmapSidebar.mts'
import type { PrReviewMeta } from './theme/review/types.ts'

const __dirname = path.dirname(fileURLToPath(import.meta.url))
const REPO_ROOT = path.resolve(__dirname, '../..')

/** Bundle chunk-size warning threshold (KB); MathJax SVG + KaTeX vendor bundle sits just above Vite's default 500 KB. */
const MAX_CHUNK_WARNING_KB = 1600
const VIRTUAL_PR_META_ID = 'virtual:apex-pr-review'
const RESOLVED_VIRTUAL_PR_META_ID = `\0${VIRTUAL_PR_META_ID}`

/**
 * Load PR preview review metadata from `APEX_PR_META_FILE` when explicitly configured.
 * Returns disabled metadata when `APEX_PR_META_FILE` is unset or explicitly `{ enabled: false }`;
 * throws on missing files, malformed JSON, or enabled metadata missing `repo` or a positive integer `prNumber`.
 */
function loadPrReviewMeta(): PrReviewMeta {
  const empty: PrReviewMeta = {
    enabled: false,
    repo: '',
    prNumber: 0,
    baseSha: '',
    headSha: '',
    prUrl: '',
    files: {},
  }
  const metaPath = process.env.APEX_PR_META_FILE?.trim()
  if (!metaPath) return empty
  if (!fs.existsSync(metaPath)) {
    throw new Error(`APEX_PR_META_FILE points to a missing file: ${metaPath}`)
  }
  const rawParsed: unknown = JSON.parse(fs.readFileSync(metaPath, 'utf-8'))
  if (typeof rawParsed !== 'object' || rawParsed === null || Array.isArray(rawParsed)) {
    throw new Error(`Invalid PR review metadata in ${metaPath}: expected JSON object`)
  }
  const parsed = rawParsed as Record<string, unknown>
  if (typeof parsed.enabled !== 'boolean') {
    throw new Error(`Invalid PR review metadata in ${metaPath}: boolean enabled field required`)
  }
  if (!parsed.enabled) return empty
  const repo = typeof parsed.repo === 'string' ? parsed.repo.trim() : ''
  const prNumber = typeof parsed.prNumber === 'number' ? parsed.prNumber : Number.NaN
  const headSha = typeof parsed.headSha === 'string' ? parsed.headSha.trim() : ''
  if (!repo || !Number.isInteger(prNumber) || prNumber <= 0 || !headSha) {
    throw new Error(
      `Enabled PR review metadata in ${metaPath} requires non-empty repo, headSha, and positive integer prNumber`,
    )
  }
  if (typeof parsed.files !== 'object' || parsed.files === null || Array.isArray(parsed.files)) {
    throw new Error(`Invalid PR review metadata in ${metaPath}: files must be an object map`)
  }
  return {
    enabled: true,
    repo,
    prNumber,
    baseSha: typeof parsed.baseSha === 'string' ? parsed.baseSha : '',
    headSha,
    prUrl: typeof parsed.prUrl === 'string' ? parsed.prUrl : `https://github.com/${repo}/pull/${prNumber}`,
    files: parsed.files as PrReviewMeta['files'],
  }
}

const PR_REVIEW_META = loadPrReviewMeta()

export default defineConfig({
  title: 'Apex Systems Engineering',
  description:
    'Digital Silicon, Circuit Boards, Compilers, Real-Time Operating Systems, and Quadruped Robotics',
  base: process.env.BOOK_BASE ?? '/',
  srcDir: '..',
  cleanUrls: true,
  ignoreDeadLinks: false,
  lastUpdated: false,
  head: [
    [
      'script',
      {},
      // Apply serif typography synchronously before Vue hydration to prevent flash of unstyled/sans text; unset defaults to serif.
      `try{const s=localStorage.getItem('${SERIF_STORAGE_KEY}');if(s===null||s==='1')document.documentElement.classList.add('${SERIF_CLASS_NAME}')}catch{}`,
    ],
  ],

  /** Attach repository-relative `repoSourcePath` (forward slashes) to every page for PR review routing. */
  transformPageData(pageData) {
    return {
      repoSourcePath: (pageData.filePath || pageData.relativePath).replace(/\\/g, '/'),
    }
  },

  srcExclude: [
    'README.md',
    'ROADMAP.md',
    'GEMINI.md',
    'docs/**',
    '.agents/**',
    '.github/**',
    '.tools/**',
    '.venv/**',
    '.pytest_cache/**',
    'scripts/**',
    'book/node_modules/**',
    'book/.vitepress/**',
    'systems/**/README.md',
    '**/BOM.md',
    '**/REVIEW_CHECKLIST.md',
    '**/node_modules/**',
  ],

  rewrites: BOOK_REWRITES,

  markdown: {
    math: true,
    lineNumbers: true,
    languageAlias: {
      sv: 'system-verilog',
    },
    anchor: {
      /** Match textbook heading anchors by folding en/em dashes into `-` and keeping Latin-Extended accents. */
      slugify: (str) =>
        str
          .trim()
          .toLowerCase()
          .replace(/[\u2013\u2014]/g, '-')
          .replace(/[^\w\u00C0-\u024f\s-]/g, '')
          .replace(/[\s_-]+/g, '-')
          .replace(/^-+|-+$/g, ''),
    },
    /** Register repository source links, strict `#L` line-slice fences, Mermaid containers, and PR line-map attrs. */
    config: (md) => {
      repoCodeLinksPlugin(md, REPO_ROOT)
      lineTransclusionPlugin(md)

      if (PR_REVIEW_META.enabled) {
        sourceLineMapPlugin(md)
      }
    },
  },

  vite: {
    plugins: [
      {
        // Expose CI-generated PR metadata via `virtual:apex-pr-review` so client components stay runtime-config-free.
        name: 'apex-pr-review-virtual-meta',
        /** Resolve the synthetic `virtual:apex-pr-review` module specifier for Rollup/Vite. */
        resolveId(id: string) {
          if (id === VIRTUAL_PR_META_ID) return RESOLVED_VIRTUAL_PR_META_ID
          return null
        },
        /** Emit the validated build-time `PR_REVIEW_META` object as a static ES module export. */
        load(id: string) {
          if (id === RESOLVED_VIRTUAL_PR_META_ID) {
            return `export default ${JSON.stringify(PR_REVIEW_META)};`
          }
          return null
        },
      },
    ],
    resolve: {
      alias: {
        vue: path.resolve(__dirname, '../node_modules/vue'),
      },
    },
    build: {
      chunkSizeWarningLimit: MAX_CHUNK_WARNING_KB,
    },
    server: {
      // Allow VM preview tunnels and local port-forwarded hosts during `vitepress dev` / `preview`.
      allowedHosts: true,
      fs: {
        allow: [REPO_ROOT],
      },
    },
  },

  themeConfig: {
    nav: [],

    sidebar: buildTextbookSidebar(REPO_ROOT),

    aside: false,

    search: {
      provider: 'local',
    },

    socialLinks: [
      { icon: 'github', link: GITHUB_REPO_URL },
    ],

    docFooter: {
      prev: 'Previous Chapter',
      next: 'Next Chapter',
    },
  },
})
