<!--
  Purpose: Structural Half Adder and Full Adder gate schematic built from distinctive-shape IEEE/ANSI symbols.
  Usage:   Embedded as <HalfFullAdderDiagram /> in Chapter 2 Section 2.
  Outputs: Interactive input toggles and live 2-gate Half Adder vs. 5-gate Full Adder wire schematic.
-->
<script setup lang="ts">
import { computed, ref } from 'vue'
import LogicGateSymbol from '../symbols/LogicGateSymbol.vue'

const aBit = ref<0 | 1>(1)
const bBit = ref<0 | 1>(1)
const cIn = ref<0 | 1>(1)

const halfXor = computed(() => (aBit.value ^ bBit.value ? 1 : 0))
const halfAnd = computed(() => (aBit.value & bBit.value ? 1 : 0))
const fullAnd2 = computed(() => (halfXor.value & cIn.value ? 1 : 0))
const fullSum = computed(() => (halfXor.value ^ cIn.value ? 1 : 0))
const fullCout = computed(() => (halfAnd.value | fullAnd2.value ? 1 : 0))
</script>

<template>
  <div class="hw-widget">
    <div class="hw-widget-header">
      <div class="hw-widget-title">Gate-Level Construction: Half Adder vs. Full Adder</div>
    </div>
    <div class="hw-widget-subtitle">
      Toggle inputs aᵢ, bᵢ, and cᵢ to trace how two Half Adders plus one OR gate form a 3-input Full Adder
    </div>

    <div style="display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 8px">
      <button type="button" class="hw-btn hw-mono" :class="{ active: aBit === 1 }" @click="aBit = aBit === 0 ? 1 : 0">
        aᵢ = {{ aBit }}
      </button>
      <button type="button" class="hw-btn hw-mono" :class="{ active: bBit === 1 }" @click="bBit = bBit === 0 ? 1 : 0">
        bᵢ = {{ bBit }}
      </button>
      <button type="button" class="hw-btn hw-mono" :class="{ active: cIn === 1 }" @click="cIn = cIn === 0 ? 1 : 0">
        cᵢ = {{ cIn }}
      </button>
    </div>

    <div class="hw-result-strip hw-mono">
      <span style="color: var(--vp-c-text-2)">Half Adder: s₀ = {{ halfXor }}, c₁ = {{ halfAnd }}</span>
      <span style="color: var(--hw-sig-active); font-weight: 700">Full Adder: sᵢ = {{ fullSum }}, cᵢ₊₁ = {{ fullCout }}</span>
    </div>

    <div class="hw-mobile-scroll-hint">Swipe horizontally to inspect Half Adder and Full Adder gate networks</div>
    <div style="overflow-x: auto; padding-bottom: 4px">
      <svg
        viewBox="0 0 680 218"
        class="hw-svg-diagram"
        style="min-width: 560px"
        role="img"
        aria-label="Gate schematics comparing a two-gate Half Adder with a five-gate Full Adder using distinctive-shape XOR, AND, and OR symbols"
      >
        <!-- Left Panel: Half Adder -->
        <rect x="10" y="10" width="236" height="196" rx="8" fill="var(--vp-c-bg)" stroke="var(--vp-c-divider)" />
        <text x="128" y="30" text-anchor="middle" font-size="10.5" font-weight="700" fill="var(--hw-sig-active)">
          Half Adder (Column 0)
        </text>

        <text x="24" y="68" font-size="10" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-a)">
          a₀={{ aBit }}
        </text>
        <text x="24" y="150" font-size="10" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-b)">
          b₀={{ bBit }}
        </text>

        <!-- Half Adder wires -->
        <line x1="56" y1="64" x2="113" y2="64" :stroke="aBit ? 'var(--hw-sig-a)' : 'var(--vp-c-text-3)'" stroke-width="1.6" />
        <circle cx="72" cy="64" r="2.6" fill="var(--hw-sig-a)" />
        <path d="M 72 64 L 72 134 L 108 134" fill="none" :stroke="aBit ? 'var(--hw-sig-a)' : 'var(--vp-c-text-3)'" stroke-width="1.6" />

        <line x1="56" y1="148" x2="108" y2="148" :stroke="bBit ? 'var(--hw-sig-b)' : 'var(--vp-c-text-3)'" stroke-width="1.6" />
        <circle cx="86" cy="148" r="2.6" fill="var(--hw-sig-b)" />
        <path d="M 86 148 L 86 80 L 112 80" fill="none" :stroke="bBit ? 'var(--hw-sig-b)' : 'var(--vp-c-text-3)'" stroke-width="1.6" />

        <LogicGateSymbol
          type="XOR"
          :x="108"
          :y="54"
          :width="50"
          :height="34"
          :stroke="halfXor ? 'var(--hw-sig-a)' : 'var(--vp-c-text-2)'"
        />
        <LogicGateSymbol
          type="AND"
          :x="108"
          :y="124"
          :width="48"
          :height="34"
          :stroke="halfAnd ? 'var(--hw-sig-carry)' : 'var(--vp-c-text-2)'"
        />

        <line x1="158" y1="71" x2="188" y2="71" :stroke="halfXor ? 'var(--hw-sig-active)' : 'var(--vp-c-text-3)'" stroke-width="1.8" />
        <text x="194" y="75" font-size="10" font-weight="700" font-family="var(--vp-font-family-mono)" :fill="halfXor ? 'var(--hw-sig-active)' : 'var(--vp-c-text-2)'">
          s₀ = {{ halfXor }}
        </text>

        <line x1="156" y1="141" x2="188" y2="141" :stroke="halfAnd ? 'var(--hw-sig-carry)' : 'var(--vp-c-text-3)'" stroke-width="1.8" />
        <text x="194" y="145" font-size="10" font-weight="700" font-family="var(--vp-font-family-mono)" :fill="halfAnd ? 'var(--hw-sig-carry)' : 'var(--vp-c-text-2)'">
          c₁ = {{ halfAnd }}
        </text>

        <!-- Right Panel: Full Adder -->
        <rect x="258" y="10" width="412" height="196" rx="8" fill="var(--vp-c-bg)" stroke="var(--hw-sig-active)" stroke-width="1.3" />
        <text x="464" y="30" text-anchor="middle" font-size="10.5" font-weight="700" fill="var(--hw-sig-active)">
          Full Adder (Bit Column i: Two XOR + Two AND + OR)
        </text>

        <text x="272" y="62" font-size="10" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-a)">
          aᵢ={{ aBit }}
        </text>
        <text x="272" y="96" font-size="10" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-b)">
          bᵢ={{ bBit }}
        </text>
        <text x="272" y="138" font-size="10" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-carry)">
          cᵢ={{ cIn }}
        </text>

        <!-- Primary input fanout wires inside FA -->
        <line x1="316" y1="58" x2="366" y2="58" :stroke="aBit ? 'var(--hw-sig-a)' : 'var(--vp-c-text-3)'" stroke-width="1.5" />
        <circle cx="332" cy="58" r="2.5" fill="var(--hw-sig-a)" />
        <path d="M 332 58 L 332 162 L 362 162" fill="none" :stroke="aBit ? 'var(--hw-sig-a)' : 'var(--vp-c-text-3)'" stroke-width="1.5" />

        <line x1="316" y1="92" x2="344" y2="92" :stroke="bBit ? 'var(--hw-sig-b)' : 'var(--vp-c-text-3)'" stroke-width="1.5" />
        <circle cx="344" cy="92" r="2.5" fill="var(--hw-sig-b)" />
        <path d="M 344 92 L 344 74 L 366 74" fill="none" :stroke="bBit ? 'var(--hw-sig-b)' : 'var(--vp-c-text-3)'" stroke-width="1.5" />
        <path d="M 344 92 L 344 178 L 362 178" fill="none" :stroke="bBit ? 'var(--hw-sig-b)' : 'var(--vp-c-text-3)'" stroke-width="1.5" />

        <!-- Stage 1 FA Gates -->
        <LogicGateSymbol
          type="XOR"
          :x="362"
          :y="50"
          :width="48"
          :height="32"
          :stroke="halfXor ? 'var(--hw-sig-active)' : 'var(--vp-c-text-2)'"
        />
        <LogicGateSymbol
          type="AND"
          :x="362"
          :y="154"
          :width="46"
          :height="32"
          :stroke="halfAnd ? 'var(--hw-sig-carry)' : 'var(--vp-c-text-2)'"
        />

        <!-- c_i routing to XOR2 and AND2 -->
        <line x1="322" y1="134" x2="458" y2="134" :stroke="cIn ? 'var(--hw-sig-carry)' : 'var(--vp-c-text-3)'" stroke-width="1.5" />
        <circle cx="436" cy="134" r="2.5" fill="var(--hw-sig-carry)" />
        <path d="M 436 134 L 436 82 L 462 82" fill="none" :stroke="cIn ? 'var(--hw-sig-carry)' : 'var(--vp-c-text-3)'" stroke-width="1.5" />

        <!-- halfXor wire to XOR2 and AND2 -->
        <line x1="410" y1="66" x2="462" y2="66" :stroke="halfXor ? 'var(--hw-sig-active)' : 'var(--vp-c-text-3)'" stroke-width="1.5" />
        <circle cx="426" cy="66" r="2.5" :fill="halfXor ? 'var(--hw-sig-active)' : 'var(--vp-c-text-3)'" />
        <path d="M 426 66 L 426 118 L 458 118" fill="none" :stroke="halfXor ? 'var(--hw-sig-active)' : 'var(--vp-c-text-3)'" stroke-width="1.5" />

        <!-- Stage 2 FA Gates -->
        <LogicGateSymbol
          type="XOR"
          :x="458"
          :y="58"
          :width="48"
          :height="32"
          :stroke="fullSum ? 'var(--hw-sig-active)' : 'var(--vp-c-text-2)'"
        />
        <LogicGateSymbol
          type="AND"
          :x="458"
          :y="110"
          :width="46"
          :height="32"
          :stroke="fullAnd2 ? 'var(--hw-sig-carry)' : 'var(--vp-c-text-2)'"
        />

        <!-- s_i Output -->
        <line x1="506" y1="74" x2="596" y2="74" :stroke="fullSum ? 'var(--hw-sig-active)' : 'var(--vp-c-text-3)'" stroke-width="2" />
        <text x="602" y="78" font-size="10.5" font-weight="700" font-family="var(--vp-font-family-mono)" :fill="fullSum ? 'var(--hw-sig-active)' : 'var(--vp-c-text-2)'">
          sᵢ = {{ fullSum }}
        </text>

        <!-- Wires into final OR gate -->
        <path d="M 504 126 L 526 126 L 526 142 L 548 142" fill="none" :stroke="fullAnd2 ? 'var(--hw-sig-carry)' : 'var(--vp-c-text-3)'" stroke-width="1.6" />
        <path d="M 408 170 L 526 170 L 526 158 L 548 158" fill="none" :stroke="halfAnd ? 'var(--hw-sig-carry)' : 'var(--vp-c-text-3)'" stroke-width="1.6" />

        <LogicGateSymbol
          type="OR"
          :x="542"
          :y="133"
          :width="50"
          :height="34"
          :stroke="fullCout ? 'var(--hw-sig-carry)' : 'var(--vp-c-text-2)'"
        />

        <line x1="592" y1="150" x2="600" y2="150" :stroke="fullCout ? 'var(--hw-sig-carry)' : 'var(--vp-c-text-3)'" stroke-width="2" />
        <text x="602" y="154" font-size="10.5" font-weight="700" font-family="var(--vp-font-family-mono)" :fill="fullCout ? 'var(--hw-sig-carry)' : 'var(--vp-c-text-2)'">
          cᵢ₊₁ = {{ fullCout }}
        </text>
      </svg>
    </div>

    <div class="hw-widget-caption">
      Standard distinctive-shape gate symbols encode XOR, AND, and OR directly; a Full Adder cascades two Half Adders and merges both carries in one OR gate.
    </div>
  </div>
</template>
