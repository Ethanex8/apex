<!--
  Purpose: Four-gate 2-to-1 MUX schematic highlighting permanent 3-stage structural critical path alongside active data selection.
  Usage:   Embedded as <MuxCriticalPathDiagram /> in Chapter 2 Section 1.
  Outputs: Interactive sel/a/b toggles with active-branch vs. structural critical-path SVG overlay.
-->
<script setup lang="ts">
import { computed, ref } from 'vue'
import HwSvgDefs from '../symbols/HwSvgDefs.vue'
import LogicGateSymbol from '../symbols/LogicGateSymbol.vue'

const selVal = ref<0 | 1>(0)
const aVal = ref<0 | 1>(1)
const bVal = ref<0 | 1>(0)

const notSel = computed(() => (selVal.value === 0 ? 1 : 0))
const topAnd = computed(() => (notSel.value & aVal.value ? 1 : 0))
const botAnd = computed(() => (selVal.value & bVal.value ? 1 : 0))
const yVal = computed(() => (topAnd.value | botAnd.value ? 1 : 0))

const isBranchA = computed(() => selVal.value === 0)
</script>

<template>
  <div class="hw-widget">
    <div class="hw-widget-header">
      <div class="hw-widget-title">Four-Gate 2-to-1 MUX Critical Path (~sel Traversal = 3 Gate Stages)</div>
    </div>
    <div class="hw-widget-subtitle">
      Toggle sel, a, and b to separate the selected data path from the fixed 3-gate (~sel &amp; a) critical path (dashed red)
    </div>

    <div style="display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 8px">
      <button type="button" class="hw-btn hw-mono" :class="{ active: selVal === 0 }" @click="selVal = 0">sel = 0</button>
      <button type="button" class="hw-btn hw-mono" :class="{ active: selVal === 1 }" @click="selVal = 1">sel = 1</button>
      <button type="button" class="hw-btn hw-mono" @click="aVal = aVal === 0 ? 1 : 0">a = {{ aVal }}</button>
      <button type="button" class="hw-btn hw-mono" @click="bVal = bVal === 0 ? 1 : 0">b = {{ bVal }}</button>
    </div>

    <div class="hw-result-strip hw-mono">
      <span style="color: var(--hw-sig-active); font-weight: 700">y = {{ yVal }}</span>
      <span style="color: var(--vp-c-text-2)">selected branch: {{ isBranchA ? '~sel & a (3 stages)' : 'sel & b (2 stages)' }}</span>
      <span style="color: var(--hw-sig-critical)">structural critical path: ~sel &amp; a (3 stages, t_pd)</span>
    </div>

    <div class="hw-mobile-scroll-hint">Swipe horizontally to trace the 2-to-1 MUX gate stages</div>
    <div style="overflow-x: auto; padding-bottom: 4px">
      <svg
        viewBox="0 0 680 192"
        class="hw-svg-diagram"
        style="min-width: 520px"
        role="img"
        aria-label="Discrete four-gate 2-to-1 MUX schematic showing permanent three-gate critical path overlay and active data branch"
      >
        <HwSvgDefs prefix="muxcp" />

        <!-- Primary Inputs -->
        <text x="20" y="34" font-size="11" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-a)">
          a = {{ aVal }}
        </text>
        <text x="20" y="70" font-size="11" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-ctrl)">
          sel = {{ selVal }}
        </text>
        <text x="20" y="148" font-size="11" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-b)">
          b = {{ bVal }}
        </text>

        <!-- Permanent structural 3-gate critical-path dashed halo -->
        <g stroke="var(--hw-sig-critical)" stroke-width="4.2" stroke-opacity="0.26" stroke-dasharray="6,3" fill="none">
          <line x1="78" y1="66" x2="140" y2="66" />
          <path d="M 184 66 L 236 66 L 236 52 L 298 52" />
          <path d="M 352 41 L 414 41 L 414 78 L 478 78" />
          <line x1="528" y1="87" x2="582" y2="87" />
        </g>

        <!-- Input wires -->
        <line
          x1="68"
          y1="30"
          x2="294"
          y2="30"
          :stroke="isBranchA && aVal ? 'var(--hw-sig-a)' : 'var(--vp-c-text-3)'"
          stroke-width="1.8"
          :marker-end="isBranchA && aVal ? 'url(#muxcp-arrow-a)' : 'url(#muxcp-arrow-muted)'"
        />

        <!-- sel fanout to NOT and down to AND2 -->
        <line
          x1="78"
          y1="66"
          x2="136"
          y2="66"
          :stroke="isBranchA ? 'var(--hw-sig-active)' : 'var(--vp-c-text-2)'"
          stroke-width="1.8"
          :marker-end="isBranchA ? 'url(#muxcp-arrow-active)' : 'url(#muxcp-arrow-muted)'"
        />
        <circle cx="104" cy="66" r="3" fill="var(--hw-sig-ctrl)" />
        <path
          d="M 104 66 L 104 124 L 294 124"
          fill="none"
          :stroke="!isBranchA ? 'var(--hw-sig-active)' : 'var(--vp-c-text-3)'"
          stroke-width="1.8"
          :marker-end="!isBranchA ? 'url(#muxcp-arrow-active)' : 'url(#muxcp-arrow-muted)'"
        />

        <!-- b wire to AND2 bottom pin -->
        <line
          x1="68"
          y1="144"
          x2="294"
          y2="144"
          :stroke="!isBranchA && bVal ? 'var(--hw-sig-b)' : 'var(--vp-c-text-3)'"
          stroke-width="1.8"
          :marker-end="!isBranchA && bVal ? 'url(#muxcp-arrow-b)' : 'url(#muxcp-arrow-muted)'"
        />

        <!-- Stage 1: NOT (~sel) -->
        <LogicGateSymbol
          type="NOT"
          :x="140"
          :y="50"
          :width="44"
          :height="32"
          :stroke="isBranchA ? 'var(--hw-sig-active)' : 'var(--hw-sig-critical)'"
          label="1"
        />
        <text x="162" y="97" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">
          ~sel = {{ notSel }}
        </text>

        <!-- Wire from NOT output to AND1 bottom pin -->
        <path
          d="M 184 66 L 236 66 L 236 52 L 294 52"
          fill="none"
          :stroke="isBranchA ? 'var(--hw-sig-active)' : 'var(--vp-c-text-3)'"
          stroke-width="1.8"
          :marker-end="isBranchA ? 'url(#muxcp-arrow-active)' : 'url(#muxcp-arrow-muted)'"
        />

        <!-- Stage 2a: AND1 (~sel & a) -->
        <LogicGateSymbol
          type="AND"
          :x="298"
          :y="22"
          :width="54"
          :height="38"
          :stroke="isBranchA ? 'var(--hw-sig-active)' : 'var(--hw-sig-critical)'"
          label="2"
        />
        <text x="325" y="75" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">
          ~sel &amp; a = {{ topAnd }}
        </text>

        <!-- Stage 2b: AND2 (sel & b) -->
        <LogicGateSymbol
          type="AND"
          :x="298"
          :y="115"
          :width="54"
          :height="38"
          :stroke="!isBranchA ? 'var(--hw-sig-active)' : 'var(--vp-c-text-3)'"
          label="1"
        />
        <text x="325" y="168" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">
          sel &amp; b = {{ botAnd }}
        </text>

        <!-- Wires to Stage 3 OR gate -->
        <path
          d="M 352 41 L 414 41 L 414 78 L 478 78"
          fill="none"
          :stroke="isBranchA ? 'var(--hw-sig-active)' : 'var(--vp-c-text-3)'"
          stroke-width="1.9"
          :marker-end="isBranchA ? 'url(#muxcp-arrow-active)' : 'url(#muxcp-arrow-muted)'"
        />
        <path
          d="M 352 134 L 414 134 L 414 96 L 478 96"
          fill="none"
          :stroke="!isBranchA ? 'var(--hw-sig-active)' : 'var(--vp-c-text-3)'"
          stroke-width="1.9"
          :marker-end="!isBranchA ? 'url(#muxcp-arrow-active)' : 'url(#muxcp-arrow-muted)'"
        />

        <!-- Stage 3: OR gate -->
        <LogicGateSymbol
          type="OR"
          :x="470"
          :y="66"
          :width="58"
          :height="42"
          stroke="var(--hw-sig-active)"
          :label="isBranchA ? '3' : '2'"
        />

        <!-- Output y wire -->
        <line
          x1="528"
          y1="87"
          x2="582"
          y2="87"
          stroke="var(--hw-sig-active)"
          stroke-width="2"
          marker-end="url(#muxcp-arrow-active)"
        />
        <rect x="586" y="62" width="82" height="50" rx="7" fill="var(--vp-c-bg)" stroke="var(--hw-sig-active)" stroke-width="1.6" />
        <text x="627" y="83" text-anchor="middle" font-size="11" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-active)">
          y = {{ yVal }}
        </text>
        <text x="627" y="101" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-critical)">
          t_pd = 3 stg
        </text>
      </svg>
    </div>

    <div class="hw-widget-caption">
      Dashed red trace marks the fixed 3-gate critical path (~sel &amp; a: 5 CMOS inverting stages vs. 2-gate / 4-inverting-stage sel &amp; b); blue highlights the active branch.
    </div>
  </div>
</template>
