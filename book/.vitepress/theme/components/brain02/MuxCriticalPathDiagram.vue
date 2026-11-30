<!-- Four-gate 2-to-1 MUX structural schematic using standard IEEE/ANSI logic-gate symbols and highlighting the 3-stage ~sel critical path. -->
<script setup lang="ts">
import { computed, ref } from 'vue'
import LogicGateSymbol from '../symbols/LogicGateSymbol.vue'

const selVal = ref<0 | 1>(0)
const aVal = ref<0 | 1>(1)
const bVal = ref<0 | 1>(0)

const notSel = computed(() => (selVal.value === 0 ? 1 : 0))
const topAnd = computed(() => (notSel.value & aVal.value ? 1 : 0))
const botAnd = computed(() => (selVal.value & bVal.value ? 1 : 0))
const yVal = computed(() => (topAnd.value | botAnd.value ? 1 : 0))

const isCritActive = computed(() => selVal.value === 0)
</script>

<template>
  <div class="hw-widget">
    <div class="hw-widget-header">
      <div class="hw-widget-title">Four-Gate 2-to-1 MUX Critical Path (~sel Traversal = 3 Gate Stages)</div>
    </div>
    <div style="margin-bottom: 10px; font-size: 12.5px; color: var(--vp-c-text-2)">
      Toggle sel, a, and b to compare the 3-gate (~sel &amp; a) critical path against the 2-gate (sel &amp; b) branch
    </div>

    <div style="display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 10px">
      <button type="button" class="hw-btn hw-mono" :class="{ active: selVal === 0 }" @click="selVal = 0">sel = 0 (Critical 3-Stage)</button>
      <button type="button" class="hw-btn hw-mono" :class="{ active: selVal === 1 }" @click="selVal = 1">sel = 1 (Fast 2-Stage)</button>
      <button type="button" class="hw-btn hw-mono" @click="aVal = aVal === 0 ? 1 : 0">a = {{ aVal }}</button>
      <button type="button" class="hw-btn hw-mono" @click="bVal = bVal === 0 ? 1 : 0">b = {{ bVal }}</button>
    </div>

    <div class="hw-mobile-scroll-hint">Swipe horizontally to trace the 2-to-1 MUX gate stages</div>
    <div style="overflow-x: auto; padding-bottom: 4px">
      <svg
        viewBox="0 0 680 186"
        class="hw-svg-diagram"
        style="min-width: 520px"
        role="img"
        aria-label="Discrete four-gate 2-to-1 MUX schematic showing NOT, two AND, and OR symbols"
      >
        <defs>
          <marker id="muxcp-arr-brand" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="5" markerHeight="5" orient="auto">
            <path d="M 0 1 L 10 5 L 0 9 z" fill="var(--vp-c-brand-1)" />
          </marker>
          <marker id="muxcp-arr-green" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="5" markerHeight="5" orient="auto">
            <path d="M 0 1 L 10 5 L 0 9 z" fill="var(--hw-green)" />
          </marker>
          <marker id="muxcp-arr-purple" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="5" markerHeight="5" orient="auto">
            <path d="M 0 1 L 10 5 L 0 9 z" fill="var(--hw-purple)" />
          </marker>
          <marker id="muxcp-arr-amber" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="5" markerHeight="5" orient="auto">
            <path d="M 0 1 L 10 5 L 0 9 z" fill="var(--hw-amber)" />
          </marker>
          <marker id="muxcp-arr-muted" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="5" markerHeight="5" orient="auto">
            <path d="M 0 1 L 10 5 L 0 9 z" fill="var(--vp-c-text-3)" />
          </marker>
        </defs>

        <!-- Primary Inputs -->
        <text x="20" y="34" font-size="11" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-green)">
          a = {{ aVal }}
        </text>
        <text x="20" y="70" font-size="11" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-amber)">
          sel = {{ selVal }}
        </text>
        <text x="20" y="148" font-size="11" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-purple)">
          b = {{ bVal }}
        </text>

        <!-- Input wires -->
        <!-- a wire to AND1 top pin (y=30) -->
        <line
          x1="68"
          y1="30"
          x2="294"
          y2="30"
          :stroke="aVal ? 'var(--hw-green)' : 'var(--vp-c-text-3)'"
          stroke-width="1.8"
          :marker-end="aVal ? 'url(#muxcp-arr-green)' : 'url(#muxcp-arr-muted)'"
        />

        <!-- sel fanout to NOT and down to AND2 -->
        <line
          x1="78"
          y1="66"
          x2="136"
          y2="66"
          :stroke="isCritActive ? 'var(--hw-amber)' : 'var(--vp-c-text-2)'"
          stroke-width="1.8"
          :marker-end="isCritActive ? 'url(#muxcp-arr-amber)' : 'url(#muxcp-arr-muted)'"
        />
        <circle cx="104" cy="66" r="3" fill="var(--hw-amber)" />
        <path
          d="M 104 66 L 104 124 L 294 124"
          fill="none"
          :stroke="!isCritActive ? 'var(--hw-amber)' : 'var(--vp-c-text-3)'"
          stroke-width="1.8"
          :marker-end="!isCritActive ? 'url(#muxcp-arr-amber)' : 'url(#muxcp-arr-muted)'"
        />

        <!-- b wire to AND2 bottom pin (y=144) -->
        <line
          x1="68"
          y1="144"
          x2="294"
          y2="144"
          :stroke="bVal ? 'var(--hw-purple)' : 'var(--vp-c-text-3)'"
          stroke-width="1.8"
          :marker-end="bVal ? 'url(#muxcp-arr-purple)' : 'url(#muxcp-arr-muted)'"
        />

        <!-- Stage 1: NOT (~sel) at x=140, y=50 (w=44, h=32) -->
        <LogicGateSymbol
          type="NOT"
          :x="140"
          :y="50"
          :width="44"
          :height="32"
          :stroke="isCritActive ? 'var(--hw-amber)' : 'var(--vp-c-text-3)'"
          label="1"
        />
        <text x="162" y="96" text-anchor="middle" font-size="9" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">
          ~sel = {{ notSel }}
        </text>

        <!-- Wire from NOT output (x=184, y=66) to AND1 bottom pin (x=298, y=52) -->
        <path
          d="M 184 66 L 236 66 L 236 52 L 294 52"
          fill="none"
          :stroke="isCritActive ? 'var(--hw-amber)' : 'var(--vp-c-text-3)'"
          stroke-width="1.8"
          :marker-end="isCritActive ? 'url(#muxcp-arr-amber)' : 'url(#muxcp-arr-muted)'"
        />

        <!-- Stage 2a: AND1 (~sel & a) at x=298, y=22 (w=54, h=38) -->
        <LogicGateSymbol
          type="AND"
          :x="298"
          :y="22"
          :width="54"
          :height="38"
          :stroke="isCritActive ? 'var(--hw-amber)' : 'var(--vp-c-text-3)'"
          label="2"
        />
        <text x="325" y="74" text-anchor="middle" font-size="9" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">
          ~sel &amp; a = {{ topAnd }}
        </text>

        <!-- Stage 2b: AND2 (sel & b) at x=298, y=115 (w=54, h=38) -->
        <LogicGateSymbol
          type="AND"
          :x="298"
          :y="115"
          :width="54"
          :height="38"
          :stroke="!isCritActive ? 'var(--vp-c-brand-1)' : 'var(--vp-c-text-3)'"
          label="1"
        />
        <text x="325" y="167" text-anchor="middle" font-size="9" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">
          sel &amp; b = {{ botAnd }}
        </text>

        <!-- Wires to Stage 3 OR gate (x=470, y=66, w=58, h=42) -->
        <path
          d="M 352 41 L 414 41 L 414 78 L 478 78"
          fill="none"
          :stroke="isCritActive ? 'var(--hw-amber)' : 'var(--vp-c-text-3)'"
          stroke-width="1.9"
          :marker-end="isCritActive ? 'url(#muxcp-arr-amber)' : 'url(#muxcp-arr-muted)'"
        />
        <path
          d="M 352 134 L 414 134 L 414 96 L 478 96"
          fill="none"
          :stroke="!isCritActive ? 'var(--vp-c-brand-1)' : 'var(--vp-c-text-3)'"
          stroke-width="1.9"
          :marker-end="!isCritActive ? 'url(#muxcp-arr-brand)' : 'url(#muxcp-arr-muted)'"
        />

        <!-- Stage 3: OR gate -->
        <LogicGateSymbol
          type="OR"
          :x="470"
          :y="66"
          :width="58"
          :height="42"
          :stroke="isCritActive ? 'var(--hw-amber)' : 'var(--vp-c-brand-1)'"
          :label="isCritActive ? '3' : '2'"
        />

        <!-- Output y wire -->
        <line
          x1="528"
          y1="87"
          x2="582"
          y2="87"
          :stroke="isCritActive ? 'var(--hw-amber)' : 'var(--vp-c-brand-1)'"
          stroke-width="2"
          :marker-end="isCritActive ? 'url(#muxcp-arr-amber)' : 'url(#muxcp-arr-brand)'"
        />
        <rect x="586" y="64" width="80" height="46" rx="7" fill="var(--vp-c-bg)" stroke="var(--vp-c-brand-1)" stroke-width="1.6" />
        <text x="626" y="83" text-anchor="middle" font-size="11" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-brand-1)">
          y = {{ yVal }}
        </text>
        <text x="626" y="100" text-anchor="middle" font-size="8.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">
          {{ isCritActive ? '3 gates (t_pd)' : '2 gates' }}
        </text>
      </svg>
    </div>
  </div>
</template>
