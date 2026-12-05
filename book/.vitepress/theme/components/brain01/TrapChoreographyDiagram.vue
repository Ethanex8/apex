<!--
  Purpose: Interactive 4-stage trap choreography schematic showing Before -> Entry -> Handler -> After mret
           across Direct vs. Vectored mtvec modes and Async IRQ vs. Sync ecall triggers.
  Usage:   Embedded as <TrapChoreographyDiagram /> in Chapter 1 Section 6.3.
  Outputs: Mobile-first trap summary strip, Direct/Vectored and IRQ/ecall toggles, and 4-column state flow.
-->
<script setup lang="ts">
import { computed, ref } from 'vue'
import HwSvgDefs from '../symbols/HwSvgDefs.vue'
import LogicGateSymbol from '../symbols/LogicGateSymbol.vue'

const isVectored = ref<boolean>(true)
const isInterrupt = ref<boolean>(true)

const sim = computed(() => {
  const modeVal = isVectored.value ? 1 : 0
  const mtvecHex = isVectored.value ? '0x1000_0101' : '0x1000_0100'
  const mcauseHex = isInterrupt.value ? '0x8000_0007' : '0x0000_000B'
  const triggerLabel = isInterrupt.value ? 'Timer IRQ 7 (Interrupt = 1)' : 'Sync ecall (Interrupt = 0)'
  const entryPc = isInterrupt.value && isVectored.value ? '0x1000_011C' : '0x1000_0100'
  const entryReason =
    isInterrupt.value && isVectored.value
      ? 'base + 4 × 7 (vectored IRQ slot)'
      : isVectored.value
        ? 'base (exceptions always use base)'
        : 'base (Direct mode)'
  const handlerAction = isInterrupt.value
    ? 'Clears mtimecmp alarm; keeps mepc unchanged'
    : 'Advances mepc = mepc + 4 (0x0000_0024) past ecall'
  const resumePc = isInterrupt.value ? '0x0000_0020' : '0x0000_0024'

  return {
    modeVal,
    mtvecHex,
    mcauseHex,
    triggerLabel,
    entryPc,
    entryReason,
    handlerAction,
    resumePc,
  }
})
</script>

<template>
  <div class="hw-widget">
    <div class="hw-widget-header">
      <div class="hw-widget-title"><span>Atomic Trap Entry, Vectored Dispatch &amp; <code class="hw-mono">mret</code> Return</span></div>
    </div>
    <p class="hw-widget-subtitle">
      Toggle between Timer IRQ vs. Sync <code class="hw-mono">ecall</code> and Direct vs. Vectored <code class="hw-mono">mtvec</code> dispatch to trace every CSR transition and the 2-to-1 vector selector.
    </p>

    <div class="hw-result-strip">
      <span class="hw-mono" style="font-weight: 700; color: var(--hw-sig-active)">
        mtvec = {{ sim.mtvecHex }} (mode {{ sim.modeVal }})
      </span>
      <span class="hw-mono" style="font-weight: 700; color: var(--hw-sig-critical)">
        Entry: mcause = {{ sim.mcauseHex }} → pc = {{ sim.entryPc }}
      </span>
      <span class="hw-mono" style="font-weight: 700; color: var(--hw-sig-a)">
        After mret: pc = {{ sim.resumePc }}, MIE = 1
      </span>
    </div>

    <div style="display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 10px">
      <button type="button" class="hw-btn" :class="{ active: isInterrupt }" @click="isInterrupt = true">
        Timer IRQ 7 (Async)
      </button>
      <button type="button" class="hw-btn" :class="{ active: !isInterrupt }" @click="isInterrupt = false">
        ecall (Sync Exception)
      </button>
      <span style="width: 10px" />
      <button type="button" class="hw-btn" :class="{ active: !isVectored }" @click="isVectored = false">
        mtvec Direct (mode = 0)
      </button>
      <button type="button" class="hw-btn" :class="{ active: isVectored }" @click="isVectored = true">
        mtvec Vectored (mode = 1)
      </button>
    </div>

    <div class="hw-mobile-scroll-hint">↔ Swipe horizontally to trace all four columns from pre-trap state to mret</div>
    <div style="overflow-x: auto; padding-bottom: 4px">
      <svg
        viewBox="0 0 708 226"
        class="hw-svg-diagram"
        style="min-width: 560px"
        role="img"
        aria-label="Four-column RISC-V trap transition from before trap through atomic CSR entry, handler, and mret return"
      >
        <HwSvgDefs prefix="ch1-trap" />

        <!-- COLUMN 1: BEFORE TRAP -->
        <rect x="8" y="10" width="144" height="176" rx="8" fill="var(--vp-c-bg)" stroke="var(--vp-c-divider)" stroke-width="1.3" />
        <text x="80" y="30" text-anchor="middle" font-size="11" font-weight="700" fill="var(--vp-c-text-1)">1. Before Trap</text>
        <text x="80" y="54" text-anchor="middle" font-size="10" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">pc = 0x0000_0020</text>
        <text x="80" y="74" text-anchor="middle" font-size="10" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-a)">MIE = 1, MPIE = 0</text>
        <text x="80" y="96" text-anchor="middle" font-size="9.5" fill="var(--vp-c-text-2)">x1..x31 untouched</text>
        <rect x="18" y="114" width="124" height="58" rx="6" fill="var(--vp-c-bg-soft)" stroke="var(--hw-sig-critical)" stroke-width="1.2" />
        <text x="80" y="135" text-anchor="middle" font-size="9.5" font-weight="700" fill="var(--hw-sig-critical)">Active Trigger:</text>
        <text x="80" y="154" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">{{ isInterrupt ? 'MTIP & MTIE' : 'ecall insn' }}</text>

        <path d="M 152 98 L 172 98" fill="none" stroke="var(--hw-sig-critical)" stroke-width="2" marker-end="url(#ch1-trap-arrow-critical)" />

        <!-- COLUMN 2: ATOMIC ENTRY + MTVEC 2-TO-1 SELECTOR -->
        <rect x="176" y="10" width="186" height="176" rx="8" fill="var(--vp-c-bg)" stroke="var(--hw-sig-critical)" stroke-width="1.5" />
        <text x="269" y="30" text-anchor="middle" font-size="11" font-weight="700" fill="var(--hw-sig-critical)">2. Atomic Entry</text>
        <text x="269" y="50" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">mepc = 0x0000_0020</text>
        <text x="269" y="68" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-critical)">mcause = {{ sim.mcauseHex }}</text>
        <text x="269" y="86" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-ctrl)">MPIE = 1, MIE = 0</text>

        <!-- Explicit 2-to-1 vector selector (base vs base+4×code) -->
        <line
          x1="212"
          y1="120"
          x2="242"
          y2="120"
          :stroke="isInterrupt && isVectored ? 'var(--vp-c-text-2)' : 'var(--hw-sig-active)'"
          :stroke-width="isInterrupt && isVectored ? 1.3 : 2"
        />
        <line
          x1="212"
          y1="138"
          x2="242"
          y2="138"
          :stroke="isInterrupt && isVectored ? 'var(--hw-sig-active)' : 'var(--vp-c-text-2)'"
          :stroke-width="isInterrupt && isVectored ? 2 : 1.3"
        />
        <text
          x="208"
          y="114"
          font-size="9.5"
          text-anchor="end"
          font-family="var(--vp-font-family-mono)"
          :font-weight="isInterrupt && isVectored ? '400' : '700'"
          :fill="isInterrupt && isVectored ? 'var(--vp-c-text-2)' : 'var(--hw-sig-active)'"
        >
          base
        </text>
        <text
          x="236"
          y="156"
          font-size="9.5"
          text-anchor="end"
          font-family="var(--vp-font-family-mono)"
          :font-weight="isInterrupt && isVectored ? '700' : '400'"
          :fill="isInterrupt && isVectored ? 'var(--hw-sig-active)' : 'var(--vp-c-text-2)'"
        >
          base+4c
        </text>
        <LogicGateSymbol
          type="MUX2"
          :x="242"
          :y="108"
          :width="44"
          :height="40"
          label="pc"
          :in-labels="['0', '1']"
          :select-label="isInterrupt && isVectored ? 'vec=1' : 'vec=0'"
          :select-wire="true"
        />
        <text x="324" y="132" text-anchor="middle" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-active)">
          {{ sim.entryPc }}
        </text>

        <path d="M 362 98 L 382 98" fill="none" stroke="var(--hw-sig-active)" stroke-width="2" marker-end="url(#ch1-trap-arrow-active)" />

        <!-- COLUMN 3: TRAP HANDLER -->
        <rect x="386" y="10" width="154" height="176" rx="8" fill="var(--vp-c-bg)" stroke="var(--hw-sig-active)" stroke-width="1.4" />
        <text x="463" y="30" text-anchor="middle" font-size="11" font-weight="700" fill="var(--hw-sig-active)">3. Trap Handler</text>
        <text x="463" y="54" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">pc = {{ sim.entryPc }}</text>
        <text x="463" y="74" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">mscratch stack swap</text>
        <rect x="396" y="92" width="134" height="58" rx="6" fill="var(--vp-c-brand-soft)" stroke="var(--hw-sig-active)" stroke-width="1.2" />
        <text x="463" y="112" text-anchor="middle" font-size="9.5" font-weight="700" fill="var(--vp-c-text-1)">
          {{ isInterrupt ? 'Clear mtimecmp IRQ' : 'Skip ecall word' }}
        </text>
        <text x="463" y="132" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-a)">
          mepc = {{ sim.resumePc }}
        </text>
        <text x="463" y="168" text-anchor="middle" font-size="9.5" fill="var(--vp-c-text-2)">Restore x1..x31 via mscratch</text>

        <path d="M 540 98 L 560 98" fill="none" stroke="var(--hw-sig-a)" stroke-width="2" marker-end="url(#ch1-trap-arrow-a)" />

        <!-- COLUMN 4: MRET RETURN -->
        <rect x="564" y="10" width="136" height="176" rx="8" fill="var(--vp-c-bg)" stroke="var(--hw-sig-a)" stroke-width="1.5" />
        <text x="632" y="30" text-anchor="middle" font-size="11" font-weight="700" fill="var(--hw-sig-a)">4. After mret</text>
        <text x="632" y="60" text-anchor="middle" font-size="10" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-a)">
          pc = {{ sim.resumePc }}
        </text>
        <text x="632" y="84" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-a)">
          MIE ← MPIE (1)
        </text>
        <text x="632" y="106" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">
          MPIE ← 1
        </text>
        <rect x="574" y="122" width="116" height="46" rx="6" fill="var(--vp-c-bg-soft)" stroke="var(--hw-sig-a)" stroke-width="1.1" />
        <text x="632" y="142" text-anchor="middle" font-size="9.5" font-weight="700" fill="var(--hw-sig-a)">Program Resumes</text>
        <text x="632" y="158" text-anchor="middle" font-size="9.5" fill="var(--vp-c-text-2)">Traps re-enabled</text>

        <text x="354" y="212" text-anchor="middle" font-size="10" fill="var(--vp-c-text-2)">
          {{ sim.triggerLabel }} → {{ sim.entryReason }} · {{ sim.handlerAction }}
        </text>
      </svg>
    </div>
    <p class="hw-widget-caption">
      Vectored dispatch picks <code class="hw-mono">base + 4 × code</code> (<code class="hw-mono">base+4c</code>) only when an interrupt preempts under <code class="hw-mono">mtvec Bits 1..0 = 1</code>; synchronous exceptions such as <code class="hw-mono">ecall</code> always enter <code class="hw-mono">base</code>.
    </p>
  </div>
</template>
