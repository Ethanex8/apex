<!--
  Purpose: End-to-end 16-bit 2-level hierarchical Carry-Lookahead Adder Tree visualizer showing
           Phase 1 (Leaf G_i/P_i + Upward G*/P* tree), Phase 2 (Level-2 parallel block carries c4..c16
           + downward intra-block carries c_i), Phase 3 (Final XOR sum ladder s_i = P_i ^ c_i), and
           explicit gate-delay comparison against naive ripple carry.
  Usage:   Embedded as <CarryLookaheadTreeVisualizer /> in Chapter 2 Section 2.3.
  Outputs: Presets (0xFFFF + 1, 0x0FFF + 1, etc.), clickable 4-bit block selector, full 3-phase
           connected schematic with explicit s_i = P_i ^ c_i readout and ripple-vs-CLA timing bar.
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
      bitsAsc: bits,
      gGroup,
      pGroup,
    })
  }

  // Phase 2: Level-2 Lookahead Unit evaluates block carries c0=0, c4, c8, c12, c16 in parallel.
  const blockCarries = [0]
  for (let blk = 0; blk < 4; blk++) {
    const prevC = blockCarries[blk]
    blockCarries.push(blocks[blk].gGroup | (blocks[blk].pGroup & prevC))
  }

  const enrichedBlocks = blocks
    .map((blkObj, idx) => {
      const cIn = blockCarries[idx]
      const carries = [cIn]
      const sums = []
      for (let i = 0; i < 4; i++) {
        const bitObj = blkObj.bitsAsc[i]
        // Phase 3: Final sum bit s_i = P_i ^ c_i
        sums.push(bitObj.pi ^ carries[i])
        carries.push(bitObj.gi | (bitObj.pi & carries[i]))
      }
      const bitsWithSum = blkObj.bitsAsc
        .map((bitObj, i) => ({
          ...bitObj,
          cHere: carries[i],
          cNext: carries[i + 1],
          si: sums[i],
        }))
        .reverse()
      const sum4 = sums[0] | (sums[1] << 1) | (sums[2] << 2) | (sums[3] << 3)
      return {
        ...blkObj,
        cIn,
        cOut: blockCarries[idx + 1],
        bitCarries: carries,
        bits: bitsWithSum,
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
      <div class="hw-widget-title">Complete 3-Phase Carry-Lookahead Adder Tree &amp; Sum Ladder (16-Bit View)</div>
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

    <div class="hw-mobile-scroll-hint">Swipe horizontally to trace Phase 1 up-tree, Phase 2 carries down, and Phase 3 XOR sum ladder</div>
    <div style="overflow-x: auto; padding-bottom: 4px">
      <svg
        viewBox="0 0 740 386"
        class="hw-svg-diagram"
        style="min-width: 580px"
        role="img"
        aria-label="3-phase carry-lookahead adder showing upward group G*/P* reduction, Level-2 parallel carries, final XOR sum ladder s_i = P_i ^ c_i, and gate-delay speedup over ripple carry"
      >
        <defs>
          <marker id="cla-up" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="5" markerHeight="5" orient="auto">
            <path d="M 0 1 L 10 5 L 0 9 z" fill="var(--hw-green)" />
          </marker>
          <marker id="cla-dn" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="5" markerHeight="5" orient="auto">
            <path d="M 0 1 L 10 5 L 0 9 z" fill="var(--hw-amber)" />
          </marker>
        </defs>

        <!-- Phase Labels along Left Margin -->
        <text x="16" y="42" font-size="8.5" font-weight="700" fill="var(--hw-amber)">P2</text>
        <text x="16" y="158" font-size="8.5" font-weight="700" fill="var(--hw-green)">P1</text>
        <text x="16" y="254" font-size="8.5" font-weight="700" fill="var(--vp-c-brand-1)">P3</text>

        <!-- Phase 2 Top: Level 2 Group Lookahead Unit -->
        <rect x="38" y="12" width="666" height="58" rx="8" fill="var(--vp-c-bg)" stroke="var(--vp-c-brand-1)" stroke-width="1.8" />
        <text x="371" y="32" text-anchor="middle" font-size="11" font-weight="700" fill="var(--vp-c-brand-1)">
          Phase 2 (Top): Level-2 Super-Lookahead Unit (c0 = 0 Boundary -&gt; Parallel Block Carries)
        </text>
        <text x="371" y="52" text-anchor="middle" font-size="10" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">
          c4 = G0* | P0*·c0 = {{ tree.blocks[3].cOut }};  c8 = {{ tree.blocks[2].cOut }};  c12 = {{ tree.blocks[1].cOut }};  c16 = {{ tree.c16 }}
        </text>

        <!-- Four Level-1 4-Bit Blocks (Phase 1 Up & Phase 3 Sum Out) -->
        <g v-for="blk in tree.blocks" :key="`tree-blk-${blk.blk}`">
          <!-- Upward wire: G* / P* into Level-2 -->
          <line
            :x1="blk.x + 34"
            y1="122"
            :x2="blk.x + 34"
            y2="74"
            :stroke="blk.gGroup || blk.pGroup ? 'var(--hw-green)' : 'var(--vp-c-text-3)'"
            :stroke-width="blk.gGroup || blk.pGroup ? 1.8 : 1.1"
            marker-end="url(#cla-up)"
          />
          <text
            :x="blk.x + 40"
            y="96"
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
            y1="70"
            :x2="blk.x + 104"
            y2="118"
            :stroke="blk.cIn ? 'var(--hw-amber)' : 'var(--vp-c-text-3)'"
            :stroke-width="blk.cIn ? 1.9 : 1.1"
            marker-end="url(#cla-dn)"
          />
          <text
            :x="blk.x + 110"
            y="108"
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
            y="122"
            width="136"
            height="68"
            rx="7"
            :fill="selectedBlock === blk.blk ? 'var(--vp-c-brand-soft)' : 'var(--vp-c-bg)'"
            :stroke="selectedBlock === blk.blk ? 'var(--vp-c-brand-1)' : 'var(--vp-c-divider)'"
            :stroke-width="selectedBlock === blk.blk ? 2 : 1.2"
          />
          <text :x="blk.x + 68" y="140" text-anchor="middle" font-size="10.5" font-weight="700" fill="var(--vp-c-text-1)">
            Block {{ blk.blk }} ({{ blk.range }})
          </text>
          <text :x="blk.x + 68" y="157" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">
            a={{ blk.a4.toString(16).toUpperCase() }}, b={{ blk.b4.toString(16).toUpperCase() }}, c_in={{ blk.cIn }}
          </text>
          <text :x="blk.x + 68" y="177" text-anchor="middle" font-size="10" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-brand-1)">
            sum Bits {{ blk.blk * 4 + 3 }}..{{ blk.blk * 4 }} = 0x{{ blk.sum4.toString(16).toUpperCase() }}
          </text>
        </g>

        <!-- Phase 2/3 Detail Inset for Selected 4-Bit Block: Local Carries + Final Sum Ladder s_i = P_i ^ c_i -->
        <rect x="38" y="204" width="666" height="106" rx="8" fill="var(--vp-c-bg-soft)" stroke="var(--vp-c-divider)" />
        <text x="52" y="224" font-size="10.5" font-weight="700" fill="var(--vp-c-brand-1)">
          Phase 2 + 3 Inside Block {{ tree.detail.blk }} ({{ tree.detail.range }}): Local c_i Feeds Final Parallel XOR Sum Ladder (s_i = P_i ^ c_i)
        </text>
        <g v-for="(bitObj, idx) in tree.detail.bits" :key="`det-bit-${bitObj.bit}`">
          <rect
            :x="56 + idx * 160"
            y="234"
            width="146"
            height="64"
            rx="6"
            fill="var(--vp-c-bg)"
            :stroke="bitObj.gi ? 'var(--hw-green)' : bitObj.pi ? 'var(--vp-c-brand-1)' : 'var(--vp-c-divider)'"
            stroke-width="1.2"
          />
          <text :x="129 + idx * 160" y="250" text-anchor="middle" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">
            Bit {{ tree.detail.blk * 4 + bitObj.bit }}: G={{ bitObj.gi }} P={{ bitObj.pi }}
          </text>
          <text :x="129 + idx * 160" y="268" text-anchor="middle" font-size="9" font-family="var(--vp-font-family-mono)" fill="var(--hw-amber)">
            c{{ tree.detail.blk * 4 + bitObj.bit }}={{ bitObj.cHere }} -&gt; c{{ tree.detail.blk * 4 + bitObj.bit + 1 }}={{ bitObj.cNext }}
          </text>
          <text :x="129 + idx * 160" y="286" text-anchor="middle" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-brand-1)">
            s{{ tree.detail.blk * 4 + bitObj.bit }} = {{ bitObj.pi }} ^ {{ bitObj.cHere }} = {{ bitObj.si }}
          </text>
        </g>

        <!-- Gate-Delay Comparison Readout Strip -->
        <rect x="38" y="320" width="666" height="56" rx="7" fill="var(--vp-c-bg)" stroke="var(--vp-c-divider)" />
        <text x="54" y="338" font-size="9.5" font-weight="700" fill="var(--vp-c-text-1)">
          Timing Comparison (Bounded Fan-In &lt;= 5 Gate Stages vs. 2N Ripple):
        </text>
        <text x="54" y="353" font-size="9" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-green)">
          16-Bit (L=2): T_CLA = 8 delays (1 leaf + 6 tree + 1 XOR) vs. T_ripple = 32 (4.0x faster)
        </text>
        <text x="54" y="368" font-size="9" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">
          32-Bit (L=3): T_CLA = 4*ceil(log4(32)) = 12 vs. T_ripple = 64 (5.3x faster; O(N) area)
        </text>
      </svg>
    </div>
  </div>
</template>
