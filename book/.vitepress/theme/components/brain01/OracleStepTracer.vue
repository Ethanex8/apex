<!--
  Purpose: Single-step Oracle execution tracer contrasting normal retirement, synchronous traps, external interrupts, and Xapex MAC steps.
  Usage:   Embedded as <OracleStepTracer /> in Chapter 1 Section 5.
  Outputs: Scenario selector, step transport controls, 5-stage pipeline SVG, register/CSR state tables, and commit receipt strip.
-->
<script setup lang="ts">
import { computed, ref } from 'vue'
import { ORACLE_TRACE_SCENARIOS as scenarios, TRACE_STEP_KIND } from '../../lib/oracleTraceScenarios.ts'
import HwSvgDefs from '../symbols/HwSvgDefs.vue'

const selectedId = ref<string>('loop_call')
const frameIdx = ref<number>(1)

const currentScenario = computed(
  () => scenarios.find((s) => s.id === selectedId.value) ?? scenarios[0],
)
const currentFrame = computed(() => currentScenario.value.frames[frameIdx.value])

/** Switch active trace scenario and position playback at step 1 (post-setup) when frames exist. */
function pickScenario(id: string) {
  selectedId.value = id
  frameIdx.value = currentScenario.value.frames.length > 1 ? 1 : 0
}

const flowState = computed(() => {
  const kind = currentFrame.value.stepKind
  return {
    isIdle: kind === TRACE_STEP_KIND.IDLE,
    isIrq: kind === TRACE_STEP_KIND.IRQ,
    isTrap: kind === TRACE_STEP_KIND.TRAP,
    isNormal: kind === TRACE_STEP_KIND.NORMAL,
  }
})
</script>

<template>
  <div class="hw-widget">
    <div class="hw-widget-header">
      <div class="hw-widget-title">Oracle.step() Single-Step Execution Tracer</div>
      <div style="display: flex; gap: 6px">
        <button
          type="button"
          class="hw-btn"
          :disabled="frameIdx === 0"
          @click="frameIdx = 0"
        >
          Reset
        </button>
        <button
          type="button"
          class="hw-btn"
          :disabled="frameIdx === 0"
          @click="frameIdx--"
        >
          ← Prev
        </button>
        <button
          type="button"
          class="hw-btn active"
          :disabled="frameIdx >= currentScenario.frames.length - 1"
          @click="frameIdx++"
        >
          step() →
        </button>
      </div>
    </div>

    <div class="hw-result-strip hw-mono">
      <span style="color: var(--hw-sig-active); font-weight: 700">Step {{ currentFrame.stepNum }}: {{ currentFrame.asm }}</span>
      <span style="color: var(--hw-sig-ctrl)">PC: {{ currentFrame.pc }} → {{ currentFrame.nextPc }}</span>
      <span>{{ currentFrame.traceReceipt }}</span>
    </div>

    <!-- Scenario Picker -->
    <select
      aria-label="Scenario selector"
      class="hw-preset-select"
      :value="selectedId"
      @change="pickScenario(($event.target as HTMLSelectElement).value)"
    >
      <option v-for="sc in scenarios" :key="sc.id" :value="sc.id">
        {{ sc.title }}
      </option>
    </select>
    <div class="hw-preset-pills is-collapsible" style="margin-bottom: 10px">
      <button
        v-for="sc in scenarios"
        :key="sc.id"
        type="button"
        class="hw-btn"
        :class="{ active: selectedId === sc.id }"
        @click="pickScenario(sc.id)"
      >
        {{ sc.title }}
      </button>
    </div>

    <p style="margin: 0 0 10px 0; font-size: 13px; color: var(--vp-c-text-2)">
      {{ currentScenario.summary }}
    </p>

    <!-- Live Interactive SVG Single-Step Flow Schematic -->
    <div class="hw-mobile-scroll-hint">↔ Swipe horizontally to inspect all 5 execution stages</div>
    <div style="overflow-x: auto; padding-bottom: 4px; margin-bottom: 10px">
    <svg
      viewBox="0 0 680 96"
      class="hw-svg-diagram"
      style="min-width: 550px"
      role="img"
      aria-label="Single-step execution flow diagram highlighting clock advance, interrupt preemption check, fetch and decode, execute, and commit or trap"
    >
      <HwSvgDefs prefix="tr" />

      <!-- Stage 1: Clock Tick -->
      <rect
        x="8"
        y="12"
        width="108"
        height="42"
        rx="6"
        :fill="flowState.isIdle ? 'var(--vp-c-bg)' : 'var(--vp-c-brand-soft)'"
        :stroke="flowState.isIdle ? 'var(--vp-c-divider)' : 'var(--vp-c-brand-1)'"
        stroke-width="1.4"
      />
      <text x="62" y="29" text-anchor="middle" font-size="9.5" font-weight="700" fill="var(--vp-c-text-1)">1. Clock Tick</text>
      <text x="62" y="44" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">mcycle, mtime +1</text>

      <line x1="116" y1="33" x2="140" y2="33" :stroke="flowState.isIdle ? 'var(--vp-c-text-3)' : 'var(--vp-c-brand-1)'" stroke-width="1.8" :marker-end="flowState.isIdle ? 'url(#tr-arrow-muted)' : 'url(#tr-arrow-active)'" />

      <!-- Stage 2: IRQ Check -->
      <rect
        x="144"
        y="12"
        width="112"
        height="42"
        rx="6"
        :fill="flowState.isIrq ? 'rgba(220, 38, 38, 0.12)' : flowState.isIdle ? 'var(--vp-c-bg)' : 'var(--vp-c-brand-soft)'"
        :stroke="flowState.isIrq ? 'var(--hw-red)' : flowState.isIdle ? 'var(--vp-c-divider)' : 'var(--vp-c-brand-1)'"
        stroke-width="1.4"
      />
      <text x="200" y="29" text-anchor="middle" font-size="9.5" font-weight="700" :fill="flowState.isIrq ? 'var(--hw-red)' : 'var(--vp-c-text-1)'">2. Interrupt</text>
      <text x="200" y="44" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">{{ flowState.isIrq ? 'PREEMPT!' : 'mip & mie' }}</text>

      <!-- Arrow 2 -> 3 (Normal / Sync path) -->
      <line x1="256" y1="33" x2="280" y2="33" :stroke="flowState.isNormal || flowState.isTrap ? 'var(--vp-c-brand-1)' : 'var(--vp-c-text-3)'" stroke-width="1.8" :marker-end="flowState.isNormal || flowState.isTrap ? 'url(#tr-arrow-active)' : 'url(#tr-arrow-muted)'" />

      <!-- Stage 3: Fetch & Decode -->
      <rect
        x="284"
        y="12"
        width="114"
        height="42"
        rx="6"
        :fill="flowState.isNormal || flowState.isTrap ? 'var(--vp-c-brand-soft)' : 'var(--vp-c-bg)'"
        :stroke="flowState.isNormal || flowState.isTrap ? 'var(--vp-c-brand-1)' : 'var(--vp-c-divider)'"
        stroke-width="1.4"
        :opacity="flowState.isIrq ? 0.4 : 1"
      />
      <text x="341" y="29" text-anchor="middle" font-size="9.5" font-weight="700" fill="var(--vp-c-text-1)">3. Fetch/Decode</text>
      <text x="341" y="44" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">{{ flowState.isIrq ? 'Skipped' : currentFrame.insnHex }}</text>

      <line x1="398" y1="33" x2="422" y2="33" :stroke="flowState.isNormal || flowState.isTrap ? 'var(--vp-c-brand-1)' : 'var(--vp-c-text-3)'" stroke-width="1.8" :marker-end="flowState.isNormal || flowState.isTrap ? 'url(#tr-arrow-active)' : 'url(#tr-arrow-muted)'" />

      <!-- Stage 4: Execute -->
      <rect
        x="426"
        y="12"
        width="104"
        height="42"
        rx="6"
        :fill="flowState.isTrap ? 'rgba(220, 38, 38, 0.12)' : flowState.isNormal ? 'var(--vp-c-brand-soft)' : 'var(--vp-c-bg)'"
        :stroke="flowState.isTrap ? 'var(--hw-red)' : flowState.isNormal ? 'var(--vp-c-brand-1)' : 'var(--vp-c-divider)'"
        stroke-width="1.4"
        :opacity="flowState.isIrq ? 0.4 : 1"
      />
      <text x="478" y="29" text-anchor="middle" font-size="9.5" font-weight="700" fill="var(--vp-c-text-1)">4. Execute</text>
      <text x="478" y="44" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">{{ flowState.isTrap ? 'Trap Abort' : 'Int/Mem/CSR' }}</text>

      <line x1="530" y1="33" x2="554" y2="33" :stroke="flowState.isNormal ? 'var(--vp-c-brand-1)' : flowState.isTrap ? 'var(--hw-red)' : 'var(--vp-c-text-3)'" stroke-width="1.8" :marker-end="flowState.isNormal ? 'url(#tr-arrow-active)' : flowState.isTrap ? 'url(#tr-arrow-critical)' : 'url(#tr-arrow-muted)'" />

      <!-- Stage 5: Commit / Trap -->
      <rect
        x="558"
        y="12"
        width="114"
        height="42"
        rx="6"
        :fill="flowState.isIrq || flowState.isTrap ? 'rgba(220, 38, 38, 0.12)' : flowState.isNormal ? 'rgba(5, 150, 105, 0.12)' : 'var(--vp-c-bg)'"
        :stroke="flowState.isIrq || flowState.isTrap ? 'var(--hw-red)' : flowState.isNormal ? 'var(--hw-green)' : 'var(--vp-c-divider)'"
        stroke-width="1.5"
      />
      <text
        x="615"
        y="29"
        text-anchor="middle"
        font-size="9.5"
        font-weight="700"
        :fill="flowState.isIrq || flowState.isTrap ? 'var(--hw-red)' : flowState.isNormal ? 'var(--hw-green)' : 'var(--vp-c-text-1)'"
      >
        {{ flowState.isIrq ? '5. Interrupt' : flowState.isTrap ? '5. Sync Trap' : flowState.isNormal ? '5. Retire' : '5. Commit' }}
      </text>
      <text x="615" y="44" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">
        {{ flowState.isIdle ? 'Reset State' : `→ ${currentFrame.nextPc}` }}
      </text>

      <!-- Pre-fetch interrupt bypass arc from Stage 2 straight to Stage 5 -->
      <path
        v-if="flowState.isIrq"
        d="M 200 54 L 200 72 L 615 72 L 615 58"
        fill="none"
        stroke="var(--hw-red)"
        stroke-width="2"
        stroke-dasharray="4 2"
        marker-end="url(#tr-arrow-critical)"
      />
      <text x="340" y="88" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">
        {{ flowState.isIrq ? 'Pre-fetch interrupt skips fetch & writeback → jumps directly to mtvec' : `PC: ${currentFrame.pc} → Next PC: ${currentFrame.nextPc} · Step ${currentFrame.stepNum} / ${currentScenario.frames.length - 1}` }}
      </text>
    </svg>
    </div>

    <!-- Active Instruction Banner -->
    <div class="hw-card" style="margin-bottom: 12px; border-color: var(--vp-c-brand-1)">
      <div class="hw-mono" style="font-size: 14px; font-weight: 700; color: var(--vp-c-brand-1); margin-bottom: 4px">
        {{ currentFrame.asm }}
      </div>
      <div style="font-size: 13px">{{ currentFrame.stageNote }}</div>
    </div>

    <!-- Registers, CSRs, and Optional Byte Lanes -->
    <div class="hw-grid-2">
      <div class="hw-card">
        <div class="hw-label">Architectural Registers</div>
        <div
          v-for="(val, reg) in currentFrame.regs"
          :key="reg"
          class="hw-mono"
          style="
            display: flex;
            justify-content: space-between;
            align-items: baseline;
            gap: 6px;
            padding: 3px 4px;
            border-radius: 4px;
            font-size: 11px;
          "
          :style="{
            background: currentFrame.changedKey === reg ? 'var(--vp-c-brand-soft)' : 'transparent',
            fontWeight: currentFrame.changedKey === reg ? '700' : '400',
          }"
        >
          <span style="white-space: nowrap; flex-shrink: 0">{{ reg }}</span>
          <span style="text-align: right; min-width: 0; overflow-wrap: anywhere">{{ val }}</span>
        </div>
      </div>

      <div class="hw-card">
        <div class="hw-label">Control / Accumulator State</div>
        <div
          v-for="(val, csr) in currentFrame.csrs"
          :key="csr"
          class="hw-mono"
          style="
            display: flex;
            justify-content: space-between;
            align-items: baseline;
            gap: 10px;
            padding: 3px 6px;
            border-radius: 4px;
            font-size: 12px;
          "
          :style="{
            background:
              frameIdx > 0 && currentScenario.frames[frameIdx - 1]?.csrs[csr] !== val
                ? 'var(--vp-c-brand-soft)'
                : 'transparent',
          }"
        >
          <span style="white-space: nowrap; flex-shrink: 0">{{ csr }}</span>
          <strong style="text-align: right; min-width: 0; overflow-wrap: anywhere">{{ val }}</strong>
        </div>

        <div v-if="currentFrame.memBytes" style="margin-top: 8px; padding-top: 8px; border-top: 1px solid var(--vp-c-divider)">
          <div class="hw-label">BRAM Byte Lanes @ <code>0x1000_0000</code> (Little-Endian)</div>
          <div style="display: grid; grid-template-columns: repeat(4, 1fr); gap: 4px; text-align: center">
            <div
              v-for="cell in currentFrame.memBytes"
              :key="cell.addr"
              class="hw-mono"
              style="padding: 4px; border-radius: 4px; border: 1px solid var(--vp-c-divider); font-size: 11.5px"
            >
              <div style="font-size: 10px; opacity: 0.7">{{ cell.addr }}</div>
              <strong>{{ cell.byteHex }}</strong>
            </div>
          </div>
        </div>
      </div>
    </div>

    <div
      class="hw-mono"
      style="
        margin-top: 10px;
        padding: 7px 10px;
        border-radius: 6px;
        background: var(--vp-c-bg);
        border: 1px dashed var(--vp-c-divider);
        font-size: 12px;
        color: var(--vp-c-text-2);
      "
    >
      <strong>Commit Receipt:</strong> {{ currentFrame.traceReceipt }}
    </div>
  </div>
</template>
