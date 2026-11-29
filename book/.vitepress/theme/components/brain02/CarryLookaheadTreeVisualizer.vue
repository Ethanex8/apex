<!--
  Purpose: Interactive 16-bit 2-level hierarchical Carry-Lookahead Adder Tree visualizer showing
           group Generate (G*) and Propagate (P*) flowing up to a Level-2 lookahead block and
           parallel group carries c4, c8, c12, c16 feeding back down, plus 4-bit block detail.
  Usage:   Embedded as <CarryLookaheadTreeVisualizer /> in Chapter 2 Section 2.3.
  Outputs: Presets (0xFFFF + 1, 0x0FFF + 1, etc.), clickable 4-bit block selector, and spatial
           2-level tree SVG with zero opaque black boxes.
-->
<script setup lang="ts">
import { computed, ref } from 'vue'

interface TreePreset {
  label: string
  a: number
  b: number
}

const presets: TreePreset[] = [
  { label: 'Full Tree Carry (0xFFFF + 1)', a: 0xffff, b: 0x0001 },
  { label: '12-Bit Jump (0x0FFF + 1)', a: 0x0fff, b: 0x0001 },
  { label: 'Single Block (0x000F + 1)', a: 0x000f, b: 0x0001 },
  { label: 'Mixed G/P (0x1A2F + 0x05D1)', a: 0x1a2f, b: 0x05d1 },
]

const selectedPresetIdx = ref<number>(0)
const selectedBlock = ref<number>(0) // 0..3

const activePreset = computed<TreePreset>(() => presets[selectedPresetIdx.value])

function hex4(val: number): string {
  return `0x${(val & 0xffff).toString(16).toUpperCase().padStart(4, '0')}`
}

const tree = computed(() => {
  const a = activePreset.value.a & 0xffff
  const b = activePreset.value.b & 0xffff
  const blocks = []

  for (let blk = 0; blk < 4; blk++) {
    const a4 = (a >> (blk * 4)) & 0x0f
    const b4 = (b >> (blk * 4)) & 0x0f
    const bits = []
    let pGroup = 1
    for (let i = 0; i < 4; i++) {
      const ai = (a4 >> i) & 1
      const bi = (b4 >> i) & 1
      const gi = ai & bi
      const pi = ai ^ bi
      pGroup &= pi
      bits.push({ bit: i, ai, bi, gi, pi })
    }
    const gGroup =
      bits[3].gi |
      (bits[3].pi & bits[2].gi) |
      (bits[3].pi & bits[2].pi & bits[1].gi) |
      (bits[3].pi & bits[2].pi & bits[1].pi & bits[0].gi)

    blocks.push({
      blk,
      range: `Bits ${blk * 4 + 3}..${blk * 4}`,
      a4,
      b4,
      bits: bits.slice().reverse(),
      bitsAsc: bits,
      gGroup,
      pGroup,
    })
  }

  // Level-2 Lookahead Unit evaluates block carries c0=0, c4, c8, c12, c16 in parallel!
  const blockCarries = [0]
  for (let blk = 0; blk < 4; blk++) {
    const prevC = blockCarries[blk]
    blockCarries.push(blocks[blk].gGroup | (blocks[blk].pGroup & prevC))
  }

  const enrichedBlocks = blocks
    .map((blkObj, idx) => {
      const cIn = blockCarries[idx]
      const carries = [cIn]
      for (let i = 0; i < 4; i++) {
        const bitObj = blkObj.bitsAsc[i]
        carries.push(bitObj.gi | (bitObj.pi & carries[i]))
      }
      const sum4 = (blkObj.a4 + blkObj.b4 + cIn) & 0x0f
      return {
        ...blkObj,
        cIn,
        cOut: blockCarries[idx + 1],
        bitCarries: carries,
        sum4,
        x: [555, 385, 215, 45][idx], // B3 left -> B0 right
      }
    })
    .reverse()

  const detail = enrichedBlocks.find((b) => b.blk === selectedBlock.value) ?? enrichedBlocks[0]
  const sum16 = (a + b) & 0xffff
  return {
    a,
    b,
    sum16,
    c16: blockCarries[4],
    blocks: enrichedBlocks,
    detail,
  }
})
</script>

<template>
  <div class="hw-widget">
    <div class="hw-widget-header">
      <div class="hw-widget-title">2-Level Hierarchical Carry-Lookahead Tree (16-Bit View)</div>
    </div>

    <div style="display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 10px">
      <button
        v-for="(p, idx) in presets"
        :key="p.label"
        type="button"
        class="hw-btn hw-mono"
        :class="{ active: selectedPresetIdx === idx }"
        @click="selectedPresetIdx = idx"
      >
        {{ p.label }}
      </button>
    </div>

    <div style="display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 10px; align-items: center">
      <span class="hw-label" style="margin: 0">Inspect 4-Bit Leaf Block:</span>
      <button
        v-for="b in [3, 2, 1, 0]"
        :key="`sel-blk-${b}`"
        type="button"
        class="hw-btn hw-mono"
        :class="{ active: selectedBlock === b }"
        @click="selectedBlock = b"
      >
        Block {{ b }} (Bits {{ b * 4 + 3 }}..{{ b * 4 }})
      </button>
      <span class="hw-mono" style="font-size: 12px; color: var(--vp-c-text-2); margin-left: 6px">
        {{ hex4(tree.a) }} + {{ hex4(tree.b) }} = {{ hex4(tree.sum16) }} (c16={{ tree.c16 }})
      </span>
    </div>

    <div class="hw-mobile-scroll-hint">Swipe horizontally to trace group signals G* / P* up and block carries down</div>
    <div style="overflow-x: auto; padding-bottom: 4px">
      <svg
        viewBox="0 0 700 318"
        class="hw-svg-diagram"
        style="min-width: 560px"
        role="img"
        aria-label="2-level carry-lookahead adder tree connecting four 4-bit blocks to a Level-2 group lookahead block"
      >
        <defs>
          <marker id="cla-up" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="5" markerHeight="5" orient="auto">
            <path d="M 0 1 L 10 5 L 0 9 z" fill="var(--hw-green)" />
          </marker>
          <marker id="cla-dn" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="5" markerHeight="5" orient="auto">
            <path d="M 0 1 L 10 5 L 0 9 z" fill="var(--hw-amber)" />
          </marker>
        </defs>

        <!-- Level 2: Group Lookahead Node (Top) -->
        <rect x="35" y="14" width="630" height="58" rx="8" fill="var(--vp-c-bg)" stroke="var(--vp-c-brand-1)" stroke-width="1.8" />
        <text x="350" y="34" text-anchor="middle" font-size="11.5" font-weight="700" fill="var(--vp-c-brand-1)">
          Level-2 Group Lookahead Unit (Parallel Block Carries in Constant Fan-In &lt;= 5)
        </text>
        <text x="350" y="54" text-anchor="middle" font-size="10" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">
          c4 = G0* | P0*·c0 = {{ tree.blocks[3].cOut }};  c8 = {{ tree.blocks[2].cOut }};  c12 = {{ tree.blocks[1].cOut }};  c16 = {{ tree.c16 }}
        </text>

        <!-- Four Level-1 4-Bit Blocks (Middle Row) -->
        <g v-for="blk in tree.blocks" :key="`tree-blk-${blk.blk}`">
          <!-- Upward wire: G* / P* into Level-2 -->
          <line
            :x1="blk.x + 34"
            y1="128"
            :x2="blk.x + 34"
            y2="76"
            :stroke="blk.gGroup || blk.pGroup ? 'var(--hw-green)' : 'var(--vp-c-text-3)'"
            :stroke-width="blk.gGroup || blk.pGroup ? 1.8 : 1.1"
            marker-end="url(#cla-up)"
          />
          <text
            :x="blk.x + 40"
            y="102"
            font-size="9"
            font-weight="700"
            font-family="var(--vp-font-family-mono)"
            :fill="blk.gGroup ? 'var(--hw-green)' : blk.pGroup ? 'var(--vp-c-brand-1)' : 'var(--vp-c-text-3)'"
          >
            G*={{ blk.gGroup }} P*={{ blk.pGroup }}
          </text>

          <!-- Downward wire: c_in from Level-2 -->
          <line
            :x1="blk.x + 104"
            y1="72"
            :x2="blk.x + 104"
            y2="124"
            :stroke="blk.cIn ? 'var(--hw-amber)' : 'var(--vp-c-text-3)'"
            :stroke-width="blk.cIn ? 1.9 : 1.1"
            marker-end="url(#cla-dn)"
          />
          <text
            :x="blk.x + 110"
            y="114"
            font-size="9"
            font-weight="700"
            font-family="var(--vp-font-family-mono)"
            :fill="blk.cIn ? 'var(--hw-amber)' : 'var(--vp-c-text-3)'"
          >
            c{{ blk.blk * 4 }}={{ blk.cIn }}
          </text>

          <!-- 4-bit Leaf Block Rect -->
          <rect
            :x="blk.x"
            y="128"
            width="136"
            height="72"
            rx="7"
            :fill="selectedBlock === blk.blk ? 'var(--vp-c-brand-soft)' : 'var(--vp-c-bg)'"
            :stroke="selectedBlock === blk.blk ? 'var(--vp-c-brand-1)' : 'var(--vp-c-divider)'"
            :stroke-width="selectedBlock === blk.blk ? 2 : 1.2"
          />
          <text :x="blk.x + 68" y="147" text-anchor="middle" font-size="10.5" font-weight="700" fill="var(--vp-c-text-1)">
            Block {{ blk.blk }} ({{ blk.range }})
          </text>
          <text :x="blk.x + 68" y="165" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">
            a={{ blk.a4.toString(16).toUpperCase() }} + b={{ blk.b4.toString(16).toUpperCase() }} + c={{ blk.cIn }}
          </text>
          <text :x="blk.x + 68" y="185" text-anchor="middle" font-size="10.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-brand-1)">
            sum[{{ blk.blk * 4 + 3 }}:{{ blk.blk * 4 }}] = 0x{{ blk.sum4.toString(16).toUpperCase() }}
          </text>
        </g>

        <!-- Bottom Detail Inset for Selected 4-Bit Leaf Block -->
        <rect x="35" y="216" width="630" height="88" rx="8" fill="var(--vp-c-bg-soft)" stroke="var(--vp-c-divider)" />
        <text x="50" y="236" font-size="10.5" font-weight="700" fill="var(--vp-c-brand-1)">
          Inside Block {{ tree.detail.blk }} ({{ tree.detail.range }}): Incoming c{{ tree.detail.blk * 4 }}={{ tree.detail.cIn }} resolves internal carries in parallel
        </text>
        <g v-for="(bitObj, idx) in tree.detail.bits" :key="`det-bit-${bitObj.bit}`">
          <rect
            :x="56 + idx * 150"
            y="246"
            width="136"
            height="46"
            rx="6"
            fill="var(--vp-c-bg)"
            :stroke="bitObj.gi ? 'var(--hw-green)' : bitObj.pi ? 'var(--vp-c-brand-1)' : 'var(--vp-c-divider)'"
            stroke-width="1.2"
          />
          <text :x="124 + idx * 150" y="264" text-anchor="middle" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">
            Bit {{ tree.detail.blk * 4 + bitObj.bit }}: G={{ bitObj.gi }} P={{ bitObj.pi }}
          </text>
          <text :x="124 + idx * 150" y="282" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--hw-amber)">
            c{{ tree.detail.blk * 4 + bitObj.bit + 1 }} = {{ tree.detail.bitCarries[bitObj.bit + 1] }}
          </text>
        </g>
      </svg>
    </div>
  </div>
</template>
