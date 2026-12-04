/**
 * Purpose: Node 22 unit test suite for `bookRoutes`, `repoCodeLinksPlugin`, `lineTransclusionPlugin`, `sourceLineMapPlugin`, and `buildTextbookSidebar`.
 * Usage: Run with `node --test book/.vitepress/plugins/plugins.test.mts`.
 * Invariants: Uses dependency-free markdown-it harnesses (avoiding npm hoisting assumptions) and temp directories for file/YAML fixtures.
 */
import assert from 'node:assert/strict'
import fs from 'node:fs'
import os from 'node:os'
import path from 'node:path'
import test from 'node:test'
import { fileURLToPath } from 'node:url'
import {
  BOOK_REWRITES,
  GITHUB_REPO_URL,
  SERIF_CLASS_NAME,
  SERIF_STORAGE_KEY,
  mapRepoPathToBookRoute,
} from '../bookRoutes.mts'
import { buildTextbookSidebar } from '../roadmapSidebar.mts'
import { lineTransclusionPlugin, resolveTranscludedLines } from './lineTransclusion.mts'
import { repoCodeLinksPlugin } from './repoCodeLinks.mts'
import { sourceLineMapPlugin } from './sourceLineMap.mts'

const __dirname = path.dirname(fileURLToPath(import.meta.url))
const REPO_ROOT = path.resolve(__dirname, '../../..')

/** Minimal markdown-it token mock implementing attribute and source-map fields. */
interface HarnessToken {
  type: string
  tag: string
  nesting: number
  info: string
  content: string
  map: [number, number] | null
  src?: [string, string]
  attrs: [string, string][]
  children: HarnessToken[] | null
  attrIndex: (name: string) => number
  attrGet: (name: string) => string | null
  attrSet: (name: string, val: string) => void
  attrJoin: (name: string, val: string) => void
}

/** Construct a minimal markdown-it token mock for isolated plugin rule execution. */
function makeHarnessToken(initial: {
  type?: string
  tag?: string
  nesting?: number
  info?: string
  content?: string
  map?: [number, number] | null
  src?: [string, string]
  attrs?: Record<string, string>
  children?: HarnessToken[] | null
} = {}): HarnessToken {
  const attrs: [string, string][] = Object.entries(initial.attrs ?? {})
  return {
    type: initial.type ?? '',
    tag: initial.tag ?? '',
    nesting: initial.nesting ?? 0,
    info: initial.info ?? '',
    content: initial.content ?? '',
    map: initial.map ?? null,
    src: initial.src,
    attrs,
    children: initial.children ?? null,
    attrIndex: (name: string) => attrs.findIndex(([k]) => k === name),
    attrGet: (name: string) => attrs.find(([k]) => k === name)?.[1] ?? null,
    attrSet: (name: string, val: string) => {
      const idx = attrs.findIndex(([k]) => k === name)
      if (idx >= 0) attrs[idx][1] = val
      else attrs.push([name, val])
    },
    attrJoin: (name: string, val: string) => {
      const idx = attrs.findIndex(([k]) => k === name)
      if (idx >= 0) attrs[idx][1] = `${attrs[idx][1]} ${val}`
      else attrs.push([name, val])
    },
  }
}

/** Create a lightweight markdown-it core + renderer stub to test VitePress markdown plugins deterministically. */
function createMarkdownHarness() {
  const coreRules: ((state: { tokens: HarnessToken[]; Token: unknown }) => void)[] = []
  const rules: Record<string, (...args: unknown[]) => string> = {
    link_open: (tokens: unknown, idx: unknown) => {
      const list = tokens as HarnessToken[]
      const tok = list[idx as number]
      return `<a href="${tok.attrGet('href') ?? ''}">`
    },
    fence: (tokens: unknown, idx: unknown) => {
      const list = tokens as HarnessToken[]
      const tok = list[idx as number]
      return `<pre data-info="${tok.info}"><code>${tok.content}</code></pre>`
    },
    math_block: (tokens: unknown, idx: unknown) => {
      const list = tokens as HarnessToken[]
      return `<div class="math">${list[idx as number].content}</div>`
    },
  }
  const md = {
    options: {},
    core: {
      ruler: {
        push: (_name: string, fn: (state: { tokens: HarnessToken[]; Token: unknown }) => void) => {
          coreRules.push(fn)
        },
      },
    },
    renderer: {
      rules,
      renderToken: (tokens: HarnessToken[], idx: number) => rules.link_open(tokens, idx),
    },
  }
  return { md: md as never, coreRules, rules, options: {} }
}

test('bookRoutes maps textbook pages accurately and returns null for excluded/non-book files', () => {
  assert.equal(GITHUB_REPO_URL, 'https://github.com/Ethanex8/apex')
  assert.equal(SERIF_STORAGE_KEY, 'apex-book-serif')
  assert.equal(SERIF_CLASS_NAME, 'book-serif-mode')
  assert.equal(BOOK_REWRITES['book/notation.md'], 'notation.md')

  assert.equal(mapRepoPathToBookRoute('book/index.md'), '/')
  assert.equal(mapRepoPathToBookRoute('book/notation.md'), '/notation')
  assert.equal(mapRepoPathToBookRoute('VISION.md'), '/vision')
  assert.equal(mapRepoPathToBookRoute('systems/brain/chapters/01_oracle.md'), '/brain/01_oracle')
  assert.equal(mapRepoPathToBookRoute('systems/brain/reference/memory_map.md'), '/brain/reference/memory_map')
  assert.equal(mapRepoPathToBookRoute('systems/brain/README.md'), null)
  assert.equal(mapRepoPathToBookRoute('systems/brain/fpga/tang_primer_20k/README.md'), null)
  assert.equal(mapRepoPathToBookRoute('systems/brain/rtl/alu.sv'), null)
})

test('repoCodeLinksPlugin resolves chapter links locally and maps excluded/code files to GitHub blob URLs', () => {
  const { md, rules, options } = createMarkdownHarness()
  repoCodeLinksPlugin(md, REPO_ROOT)

  const env = { realPath: path.join(REPO_ROOT, 'systems/brain/chapters/01_isa_and_oracle.md') }
  const runHref = (href: string): string => {
    const tok = makeHarnessToken({ attrs: { href } })
    rules.link_open([tok], 0, options, env, (md as { renderer: unknown }).renderer)
    return tok.attrGet('href') ?? ''
  }

  assert.equal(runHref('./02_alu_and_gates.md'), '/brain/02_alu_and_gates')
  assert.match(
    runHref('../README.md#L10'),
    /^https:\/\/github\.com\/Ethanex8\/apex\/blob\/[^/]+\/systems\/brain\/README\.md#L10$/,
  )
  assert.match(
    runHref('../fpga/tang_primer_20k/README.md'),
    /^https:\/\/github\.com\/Ethanex8\/apex\/blob\/[^/]+\/systems\/brain\/fpga\/tang_primer_20k\/README\.md$/,
  )
  assert.match(
    runHref('../sim/oracle.py'),
    /^https:\/\/github\.com\/Ethanex8\/apex\/blob\/[^/]+\/systems\/brain\/sim\/oracle\.py$/,
  )
  assert.equal(runHref('https://example.com'), 'https://example.com')
})

test('resolveTranscludedLines enforces 1-indexed bounds, CRLF normalization, and fails fast on malformed ranges', () => {
  const tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), 'apex-transclude-'))
  try {
    const sampleFile = path.join(tmpDir, 'sample.py')
    fs.writeFileSync(sampleFile, 'line1\r\nline2\r\nline3\r\n', 'utf-8')

    const multi = resolveTranscludedLines(sampleFile, 'L2-L3')
    assert.deepEqual(multi, { startLine: 2, endLine: 3, content: 'line2\nline3\n' })

    const single = resolveTranscludedLines(sampleFile, 'L1')
    assert.deepEqual(single, { startLine: 1, endLine: 1, content: 'line1\n' })

    // Non-line region names or empty source paths return null.
    assert.equal(resolveTranscludedLines(sampleFile, 'Loop'), null)
    assert.equal(resolveTranscludedLines('', 'L1'), null)

    assert.throws(() => resolveTranscludedLines(sampleFile, 'L'), /Malformed line transclusion selector/)
    assert.throws(() => resolveTranscludedLines(sampleFile, 'L1-abc'), /Malformed line transclusion selector/)
    assert.throws(() => resolveTranscludedLines(path.join(tmpDir, 'missing.py'), 'L1'), /not found/)
    assert.throws(() => resolveTranscludedLines(sampleFile, 'L0-L2'), /Invalid transclusion range/)
    assert.throws(() => resolveTranscludedLines(sampleFile, 'L3-L1'), /Invalid transclusion range/)
    assert.throws(() => resolveTranscludedLines(sampleFile, 'L2-L4'), /Invalid transclusion range/)
  } finally {
    fs.rmSync(tmpDir, { recursive: true, force: true })
  }
})

test('lineTransclusionPlugin formats #L fences, preserves existing :line-numbers, passes named #region, and emits Mermaid', () => {
  const tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), 'apex-fence-'))
  try {
    const srcPath = path.join(tmpDir, 'demo.sv')
    fs.writeFileSync(srcPath, 'module a;\nwire x;\nendmodule\n', 'utf-8')

    const { md, rules, options } = createMarkdownHarness()
    lineTransclusionPlugin(md)

    const token = makeHarnessToken({ info: 'sv [demo.sv]', content: '', src: [srcPath, 'L2-L3'] })
    const env: { includes: string[] } = { includes: [] }
    const rendered = rules.fence([token], 0, options, env, (md as { renderer: unknown }).renderer)
    assert.equal(token.src, undefined)
    assert.deepEqual(env.includes, [srcPath])
    assert.match(token.info, /\[demo\.sv \(L2–L3\)\] :line-numbers=2/)
    assert.match(rendered, /wire x;/)

    const explicitLnTok = makeHarnessToken({
      info: 'sv [demo.sv] :line-numbers=99',
      content: '',
      src: [srcPath, 'L1'],
    })
    rules.fence([explicitLnTok], 0, options, env, (md as { renderer: unknown }).renderer)
    assert.match(explicitLnTok.info, /\[demo\.sv \(L1\)\] :line-numbers=1/)

    const namedRegionTok = makeHarnessToken({
      info: 'sv [demo.sv]',
      content: 'original',
      src: [srcPath, 'Loop'],
    })
    rules.fence([namedRegionTok], 0, options, {}, (md as { renderer: unknown }).renderer)
    assert.deepEqual(namedRegionTok.src, [srcPath, 'Loop'])

    const mermaidToken = makeHarnessToken({ info: 'mermaid', content: 'graph LR; A-->B;' })
    const mermaidOut = rules.fence([mermaidToken], 0, options, {}, (md as { renderer: unknown }).renderer)
    assert.equal(mermaidOut, `<MermaidDiagram code="${encodeURIComponent('graph LR; A-->B;')}" />\n`)
  } finally {
    fs.rmSync(tmpDir, { recursive: true, force: true })
  }
})

test('sourceLineMapPlugin annotates block tokens, multi-line inline sentences, widgets, and details elements', () => {
  const { md, coreRules, rules, options } = createMarkdownHarness()
  sourceLineMapPlugin(md)

  /** Minimal markdown-it Token constructor stub used by `sourceLineMap` core rule tests. */
  class TokenStub {
    type: string
    tag: string
    nesting: number
    content = ''
    map: [number, number] | null = null
    /** Initialize token metadata matching markdown-it's `(type, tag, nesting)` signature. */
    constructor(type: string, tag: string, nesting: number) {
      this.type = type
      this.tag = tag
      this.nesting = nesting
    }
    /** Stub attribute setter (no-op for `<wbr>` inline marker tokens). */
    attrSet() {}
    /** Stub attribute getter returning null so line attributes are populated freshly. */
    attrGet() {
      return null
    }
  }

  const pOpen = makeHarnessToken({ type: 'paragraph_open', map: [4, 7] })
  const inlineTok = makeHarnessToken({
    type: 'inline',
    map: [4, 7],
    children: [
      makeHarnessToken({ type: 'text', content: 'line five' }),
      makeHarnessToken({ type: 'softbreak' }),
      makeHarnessToken({ type: 'code_inline', content: 'a\nb' }),
      makeHarnessToken({ type: 'text', content: 'line seven' }),
    ],
  })
  coreRules[0]({ tokens: [pOpen, inlineTok], Token: TokenStub })

  assert.equal(pOpen.attrGet('data-src-line'), '5')
  assert.equal(pOpen.attrGet('data-src-end'), '7')
  const wbrLines = inlineTok.children?.filter((c) => c.type === 'html_inline').map((c) => c.content) ?? []
  assert.deepEqual(wbrLines, ['<wbr data-apex-line="5">', '<wbr data-apex-line="6">'])

  const widgetTok = makeHarnessToken({
    type: 'html_block',
    content: '<OracleStepTracer />\n',
    map: [10, 11],
  })
  const widgetHtml = rules.html_block([widgetTok], 0, options, {}, (md as { renderer: unknown }).renderer)
  assert.match(widgetHtml, /apex-review-block apex-review-widget/)
  assert.match(widgetHtml, /data-src-line="11"/)

  const detailsTok = makeHarnessToken({
    type: 'html_block',
    content: '<details>\n<summary>More</summary>\n</details>',
    map: [14, 17],
  })
  const detailsHtml = rules.html_block([detailsTok], 0, options, {}, (md as { renderer: unknown }).renderer)
  assert.match(detailsHtml, /<details data-src-line="15" data-src-end="17">/)

  const inlineWidgetTok = makeHarnessToken({
    type: 'html_inline',
    content: '<BitToggleRow />',
    map: [20, 21],
  })
  const inlineWidgetHtml = rules.html_inline([inlineWidgetTok], 0, options, {}, (md as { renderer: unknown }).renderer)
  assert.match(inlineWidgetHtml, /apex-review-widget/)

  const plainHtmlTok = makeHarnessToken({ type: 'html_block', content: '<div>note</div>', map: [22, 23] })
  assert.equal(rules.html_block([plainHtmlTok], 0, options, {}, (md as { renderer: unknown }).renderer), '<div>note</div>')
  const plainInlineTok = makeHarnessToken({ type: 'html_inline', content: '<span>x</span>', map: [23, 24] })
  assert.equal(rules.html_inline([plainInlineTok], 0, options, {}, (md as { renderer: unknown }).renderer), '<span>x</span>')

  const fenceHtml = rules.fence([makeHarnessToken({ content: 'x', map: [25, 26] })], 0, options, {}, (md as { renderer: unknown }).renderer)
  assert.match(fenceHtml, /apex-review-block/)
  const mathHtml = rules.math_block([makeHarnessToken({ content: 'y', map: [28, 29] })], 0, options, {}, (md as { renderer: unknown }).renderer)
  assert.match(mathHtml, /apex-review-block apex-review-math/)
})

test('buildTextbookSidebar compiles valid roadmap trees and rejects malformed parts, chapters, or appendices', () => {
  const sidebar = buildTextbookSidebar(REPO_ROOT)
  assert.ok(sidebar.length >= 2)
  assert.equal(sidebar[0].text, 'Front Matter')
  assert.ok(sidebar[0].items?.some((item) => item.link === '/notation'))
  assert.equal(sidebar[1].collapsed, false)

  assert.throws(() => buildTextbookSidebar('   '), /non-empty repoRoot/)

  const tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), 'apex-roadmap-'))
  try {
    fs.writeFileSync(path.join(tmpDir, 'roadmap.yaml'), 'book:\n  parts: "bad"\n', 'utf-8')
    assert.throws(() => buildTextbookSidebar(tmpDir), /missing book\.parts/)

    fs.writeFileSync(
      path.join(tmpDir, 'roadmap.yaml'),
      'book:\n  parts:\n    - { number: "", title: "Bad", system: "brain", chapters: [] }\n',
      'utf-8',
    )
    assert.throws(() => buildTextbookSidebar(tmpDir), /Invalid part entry/)

    fs.writeFileSync(
      path.join(tmpDir, 'roadmap.yaml'),
      'book:\n  parts:\n    - { number: "I", title: "Brain", system: "brain", chapters: [{ number: 0, slug: "", title: "X" }] }\n',
      'utf-8',
    )
    assert.throws(() => buildTextbookSidebar(tmpDir), /Invalid chapter entry/)

    fs.writeFileSync(
      path.join(tmpDir, 'roadmap.yaml'),
      'book:\n  parts: []\n  appendices: "bad"\n',
      'utf-8',
    )
    assert.throws(() => buildTextbookSidebar(tmpDir), /Invalid appendices list/)

    fs.writeFileSync(
      path.join(tmpDir, 'roadmap.yaml'),
      'book:\n  parts: []\n  appendices:\n    - { title: "Bad Route", path: "systems/brain/README.md" }\n',
      'utf-8',
    )
    assert.throws(() => buildTextbookSidebar(tmpDir), /Invalid appendix entry/)
  } finally {
    fs.rmSync(tmpDir, { recursive: true, force: true })
  }
})
