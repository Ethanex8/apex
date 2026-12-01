<!--
  Purpose: Physical timeline diagram showing a 32-bit timer rollover across time axis t and why
           the hi1/lo/hi2 retry loop captures a consistent 64-bit timestamp in at most two passes.
  Usage:   Embedded as <TimerRolloverTearDiagram /> in Chapter 1 Section 5.5.
  Outputs: Mobile summary strip, clipped-free time axis, and Torn 2-Read vs. Pass 1/Pass 2 timelines.
-->
<script setup lang="ts">
import { computed, ref } from 'vue'
import HwSvgDefs from '../symbols/HwSvgDefs.vue'

const mode = ref<'tear' | 'retry'>('retry')
const summary = computed(() =>
  mode.value === 'retry'
    ? 'Pass 1 detects hi1 (0) ≠ hi2 (1) across the carry tick and retries; Pass 2 captures consistent (1, 0x0000_0000).'
    : 'A naive 2-read sequence samples LO before the carry tick (0xFFFF_FFFF) and HI after it (1), overshooting by +85.9 s!',
)
</script>

<template>
  <div class="hw-widget">
    <div class="hw-widget-header">
      <div class="hw-widget-title"><span>64-Bit Timer Rollover Timeline &amp; Tear-Free <code class="hw-mono">hi1, lo, hi2</code> Retry</span></div>
    </div>
    <p class="hw-widget-subtitle">
      Compare a torn 2-read sequence against both passes of the <code class="hw-mono">hi1 → lo → hi2</code> retry loop along physical time <code class="hw-mono">t</code>.
    </p>

    <div class="hw-result-strip">
      <span class="hw-mono" style="font-weight: 700" :style="{ color: mode === 'retry' ? 'var(--hw-sig-a)' : 'var(--hw-sig-critical)' }">
        {{ mode === 'retry' ? '3-Read Retry → 0x0000_0001_0000_0000 (Exact)' : '2-Read Tear → 0x0000_0001_FFFF_FFFF (+85.9 s bug!)' }}
      </span>
      <span class="hw-mono" style="color: var(--vp-c-text-2)">
        50 MHz carry spacing = 2³² ticks (≈ 85.9 s)
      </span>
    </div>

    <div class="hw-preset-pills" style="margin-bottom: 10px">
      <button type="button" class="hw-btn" :class="{ active: mode === 'retry' }" @click="mode = 'retry'">
        Tear-Free 3-Read Retry (Pass 1 + Pass 2)
      </button>
      <button type="button" class="hw-btn" :class="{ active: mode === 'tear' }" @click="mode = 'tear'">
        Buggy 2-Read Sequence
      </button>
    </div>

    <div class="hw-mobile-scroll-hint">↔ Swipe horizontally to follow the physical time axis across Pass 1 and Pass 2</div>
    <div style="overflow-x: auto; padding-bottom: 4px">
      <svg
        viewBox="0 0 700 264"
        class="hw-svg-diagram"
        style="min-width: 560px"
        role="img"
        aria-label="Physical time-axis diagram contrasting torn 2-read timer sampling against Pass 1 retry detection and Pass 2 consistent read across a 32-bit rollover tick"
      >
        <HwSvgDefs prefix="ch1-timer" />

        <!-- PHYSICAL TIME AXIS (with clear right margin so 'time t' fits inside viewBox) -->
        <line x1="20" y1="26" x2="642" y2="26" stroke="var(--vp-c-text-2)" stroke-width="1.8" marker-end="url(#ch1-timer-arrow-muted)" />
        <text x="650" y="30" font-size="10" font-weight="700" fill="var(--vp-c-text-2)">time t</text>

        <!-- Vertical 32-bit Carry Tick Boundary broken cleanly around lane header bars so zero line cuts text -->
        <line x1="270" y1="26" x2="270" y2="84" stroke="var(--hw-sig-critical)" stroke-width="2" stroke-dasharray="5 3" />
        <line x1="270" y1="106" x2="270" y2="142" stroke="var(--hw-sig-critical)" stroke-width="2" stroke-dasharray="5 3" />
        <line x1="270" y1="176" x2="270" y2="232" stroke="var(--hw-sig-critical)" stroke-width="2" stroke-dasharray="5 3" />

        <rect x="192" y="6" width="156" height="20" rx="4" fill="var(--vp-c-bg)" stroke="var(--hw-sig-critical)" stroke-width="1.2" />
        <text x="270" y="20" text-anchor="middle" font-size="9.5" font-weight="700" fill="var(--hw-sig-critical)">
          Carry Tick (+1 at 2³²)
        </text>

        <!-- Before vs After Hardware State Strip -->
        <rect x="20" y="38" width="242" height="36" rx="6" fill="var(--vp-c-bg)" stroke="var(--vp-c-divider)" stroke-width="1.2" />
        <text x="141" y="52" text-anchor="middle" font-size="9.5" font-weight="700" fill="var(--vp-c-text-2)">Before Tick (t &lt; t_carry)</text>
        <text x="141" y="67" text-anchor="middle" font-size="10.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">
          HI = 0x0 | LO = 0xFFFF_FFFF
        </text>

        <rect x="278" y="38" width="408" height="36" rx="6" fill="var(--vp-c-bg)" stroke="var(--vp-c-divider)" stroke-width="1.2" />
        <text x="482" y="52" text-anchor="middle" font-size="9.5" font-weight="700" fill="var(--vp-c-text-2)">After Tick (t ≥ t_carry)</text>
        <text x="482" y="67" text-anchor="middle" font-size="10.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">
          HI = 0x1 | LO = 0x0000_0000, 0x0000_0001, ...
        </text>

        <!-- LANE 1: BUGGY 2-READ TIMELINE -->
        <g :opacity="mode === 'tear' ? 1 : 0.38">
          <rect x="20" y="84" width="666" height="58" rx="7" fill="var(--vp-c-bg)" stroke="var(--hw-sig-critical)" stroke-width="1.4" />
          <text x="32" y="101" font-size="10" font-weight="700" fill="var(--hw-sig-critical)">
            Buggy 2-Read Sequence: Straddles Carry Tick → Torn Value
          </text>
          <rect x="116" y="109" width="144" height="24" rx="5" fill="var(--vp-c-bg-soft)" stroke="var(--hw-sig-critical)" stroke-width="1.2" />
          <text x="188" y="125" text-anchor="middle" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">
            1. LO → 0xFFFF_FFFF
          </text>
          <path d="M 260 121 L 284 121" fill="none" stroke="var(--hw-sig-critical)" stroke-width="1.8" marker-end="url(#ch1-timer-arrow-critical)" />
          <rect x="288" y="109" width="114" height="24" rx="5" fill="var(--vp-c-bg-soft)" stroke="var(--hw-sig-critical)" stroke-width="1.2" />
          <text x="345" y="125" text-anchor="middle" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">
            2. HI → 0x0001
          </text>
          <text x="546" y="119" text-anchor="middle" font-size="10" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-critical)">
            0x0000_0001_FFFF_FFFF
          </text>
          <text x="546" y="134" text-anchor="middle" font-size="9.5" font-weight="700" fill="var(--hw-sig-critical)">
            (+85.9 s false jump!)
          </text>
        </g>

        <!-- LANE 2: TEAR-FREE 3-READ RETRY LOOP (PASS 1 RETRY -> PASS 2 CLEAN) -->
        <g :opacity="mode === 'retry' ? 1 : 0.38">
          <rect x="20" y="152" width="666" height="80" rx="7" fill="var(--vp-c-bg)" stroke="var(--hw-sig-a)" stroke-width="1.5" />
          <text x="32" y="169" font-size="10" font-weight="700" fill="var(--hw-sig-a)">
            3-Read Retry Loop (while hi1 != hi2): Pass 1 Detects Rollover, Pass 2 Captures Clean Read
          </text>

          <!-- Pass 1 (Straddles carry at x=270) -->
          <rect x="32" y="180" width="84" height="24" rx="4" fill="var(--vp-c-bg-soft)" stroke="var(--hw-sig-ctrl)" stroke-width="1.2" />
          <text x="74" y="196" text-anchor="middle" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">hi1 = 0</text>
          <rect x="124" y="180" width="128" height="24" rx="4" fill="var(--vp-c-bg-soft)" stroke="var(--hw-sig-ctrl)" stroke-width="1.2" />
          <text x="188" y="196" text-anchor="middle" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">lo = 0xFFFF_FFFF</text>
          <rect x="280" y="180" width="84" height="24" rx="4" fill="var(--vp-c-bg-soft)" stroke="var(--hw-sig-ctrl)" stroke-width="1.2" />
          <text x="322" y="196" text-anchor="middle" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">hi2 = 1</text>
          <text x="198" y="220" text-anchor="middle" font-size="9.5" font-weight="700" fill="var(--hw-sig-ctrl)">
            Pass 1: hi1 (0) ≠ hi2 (1) → Retry!
          </text>

          <!-- Retry Arrow into Pass 2 -->
          <path d="M 364 192 L 392 192" fill="none" stroke="var(--hw-sig-a)" stroke-width="2" marker-end="url(#ch1-timer-arrow-a)" />

          <!-- Pass 2 (Clean window after carry, exact 0x0000_0000 match) -->
          <rect x="398" y="180" width="76" height="24" rx="4" fill="var(--vp-c-brand-soft)" stroke="var(--hw-sig-a)" stroke-width="1.3" />
          <text x="436" y="196" text-anchor="middle" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">hi1 = 1</text>
          <rect x="482" y="180" width="110" height="24" rx="4" fill="var(--vp-c-brand-soft)" stroke="var(--hw-sig-a)" stroke-width="1.3" />
          <text x="537" y="196" text-anchor="middle" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">lo = 0x0000_0000</text>
          <rect x="600" y="180" width="76" height="24" rx="4" fill="var(--vp-c-brand-soft)" stroke="var(--hw-sig-a)" stroke-width="1.3" />
          <text x="638" y="196" text-anchor="middle" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">hi2 = 1</text>
          <text x="537" y="220" text-anchor="middle" font-size="9.5" font-weight="700" fill="var(--hw-sig-a)">
            Pass 2: hi1 == hi2 (1) → Exact timestamp!
          </text>
        </g>

        <text x="350" y="253" text-anchor="middle" font-size="10" fill="var(--vp-c-text-2)">
          Another 32-bit carry cannot occur for another ~85.9 s at 50 MHz, guaranteeing Pass 2 always succeeds.
        </text>
      </svg>
    </div>
    <p class="hw-widget-caption">{{ summary }}</p>
  </div>
</template>
