<!--
  Purpose: Interactive Xapex dual-lane multiply-accumulate hardware datapath schematic with dedicated
           mac_acc feedback register, base MUX2 selector, MULT/ADDER symbols, crossover hop, and clean
           wire clearance for extreme 32-bit operands.
  Usage:   Embedded as <XapexMacDatapath /> in Chapter 1 Section 7.1.
  Outputs: Mobile-visible MAC readout strip, preset selector, and color-coded dual-lane SVG datapath.
-->
<script setup lang="ts">
import { computed, ref } from 'vue'
import { fmtHex32Underscore as fmtHex32, fmtHexDigits } from '../../lib/bitFormat.ts'
import { XAPEX_FUNCT3, type XapexFunct3 } from '../../lib/rv32Isa.ts'
import HwSvgDefs from '../symbols/HwSvgDefs.vue'
import LogicGateSymbol from '../symbols/LogicGateSymbol.vue'

/** Sample dual-int16 MAC preset exercising accumulation, clear, bias set, readback, and saturation. */
interface MacPreset {
  label: string
  insn: string
  funct3: XapexFunct3
  rd: number
  priorAcc: number
  rs1Scalar?: number
  a0: number
  a1: number
  b0: number
  b1: number
  explain: string
}

const INT32_MIN = -2147483648
const INT32_MAX = 2147483647

const presets: MacPreset[] = [
  {
    label: '1. Neuron Dot (mac)',
    insn: 'mac x11, x2, x3',
    funct3: XAPEX_FUNCT3.MAC,
    rd: 11,
    priorAcc: 1000,
    a0: 10,
    a1: -20,
    b0: 5,
    b1: 6,
    explain: 'Dual 16-bit multiplier lanes compute (10×5) + (−20×6) = −70 in one step and add onto prior mac_acc (+1,000) → +930.',
  },
  {
    label: '2. Discard x0 (mac.clr)',
    insn: 'mac.clr x0, x3, x4',
    funct3: XAPEX_FUNCT3.CLR,
    rd: 0,
    priorAcc: 2147483647,
    a0: 3,
    a1: 4,
    b0: 10,
    b1: 20,
    explain: 'mac.clr drives clr = 1 so MUX2 selects 0 (ignoring prior mac_acc), computes 3×10 + 4×20 = 110, updates mac_acc = 110, while x0 discards writeback.',
  },
  {
    label: '3. Preload Bias (mac.set)',
    insn: 'mac.set x10, x1',
    funct3: XAPEX_FUNCT3.SET,
    rd: 10,
    priorAcc: 999,
    rs1Scalar: -1024,
    a0: -1024,
    a1: -1,
    b0: 0,
    b1: 0,
    explain: 'mac.set bypasses both multipliers, loads s32(rs1) = −1,024 straight into mac_acc, and writes the copy to x10.',
  },
  {
    label: '4. Read Back (mac.get)',
    insn: 'mac.get x12',
    funct3: XAPEX_FUNCT3.GET,
    rd: 12,
    priorAcc: 930,
    a0: 0,
    a1: 0,
    b0: 0,
    b1: 0,
    explain: 'mac.get routes stored mac_acc (+930) directly to rd (x12) without altering mac_acc or reading rs1/rs2.',
  },
  {
    label: '5. +Sat Clamp: (−32768)²',
    insn: 'mac.clr x10, x1, x1',
    funct3: XAPEX_FUNCT3.CLR,
    rd: 10,
    priorAcc: 0,
    a0: -32768,
    a1: -32768,
    b0: -32768,
    b1: -32768,
    explain: 'Exact sum +2,147,483,648 (+2³¹) exceeds INT32_MAX by 1; sat32 clamps to +2,147,483,647 instead of wrapping negative.',
  },
  {
    label: '6. −Sat Clamp (INT32_MIN)',
    insn: 'mac x11, x5, x1',
    funct3: XAPEX_FUNCT3.MAC,
    rd: 11,
    priorAcc: -2147418112,
    a0: 32767,
    a1: 32767,
    b0: -32768,
    b1: -32768,
    explain: 'Adding −2.147B onto −2.147B reaches −4,294,836,224; sat32 clamps to INT32_MIN (−2,147,483,648).',
  },
]

const selectedIdx = ref(0)
const cur = computed(() => presets[selectedIdx.value])

/** Pack lower and upper signed 16-bit lane values into `0xHHHH_LLLL`. */
function fmtPacked(lo: number, hi: number): string {
  return `0x${fmtHexDigits(hi & 0xffff, 4)}_${fmtHexDigits(lo & 0xffff, 4)}`
}

/** Format an integer with locale thousands separators. */
function fmtNum(n: number): string {
  return n.toLocaleString('en-US')
}

const trace = computed(() => {
  const c = cur.value
  const isMac = c.funct3 === XAPEX_FUNCT3.MAC || c.funct3 === XAPEX_FUNCT3.CLR
  const isClr = c.funct3 === XAPEX_FUNCT3.CLR
  const isSet = c.funct3 === XAPEX_FUNCT3.SET
  const isGet = c.funct3 === XAPEX_FUNCT3.GET
  const p0 = isMac ? c.a0 * c.b0 : 0
  const p1 = isMac ? c.a1 * c.b1 : 0
  const baseAcc = isClr ? 0 : c.priorAcc
  const rawSum = isSet ? (c.rs1Scalar ?? 0) : isGet ? c.priorAcc : baseAcc + p0 + p1
  const satPos = isMac && rawSum > INT32_MAX
  const satNeg = isMac && rawSum < INT32_MIN
  const clamped = satPos ? INT32_MAX : satNeg ? INT32_MIN : rawSum
  return {
    isMac,
    isClr,
    isSet,
    isGet,
    rs1Hex: isSet ? fmtHex32(c.rs1Scalar ?? 0) : fmtPacked(c.a0, c.a1),
    rs2Hex: fmtPacked(c.b0, c.b1),
    p0,
    p1,
    baseAcc,
    rawSum,
    clamped,
    didClamp: satPos || satNeg,
    clampStatus: isSet
      ? 'Bypass (rs1)'
      : isGet
        ? 'Hold State'
        : satPos
          ? 'Clamped +MAX'
          : satNeg
            ? 'Clamped −MIN'
            : 'In Range',
  }
})
</script>

<template>
  <div class="hw-widget">
    <div class="hw-widget-header">
      <div class="hw-widget-title">Xapex Dual-Lane Multiply-Accumulate Datapath</div>
    </div>
    <p class="hw-widget-subtitle">
      Switch between <code class="hw-mono">mac</code>, <code class="hw-mono">mac.clr</code>, <code class="hw-mono">mac.set</code>, <code class="hw-mono">mac.get</code>, and clamping boundaries to trace the dedicated <code class="hw-mono">mac_acc</code> feedback register and base <code class="hw-mono">MUX2</code>.
    </p>

    <div class="hw-result-strip">
      <span class="hw-mono" style="font-weight: 700; color: var(--hw-sig-active)">
        {{ cur.insn }} (funct3={{ cur.funct3 }})
      </span>
      <span class="hw-mono" style="font-weight: 700; color: var(--hw-sig-state)">
        mac_acc' = {{ fmtNum(trace.clamped) }}
      </span>
      <span class="hw-mono" style="font-weight: 700" :style="{ color: cur.rd === 0 ? 'var(--hw-sig-ctrl)' : 'var(--hw-sig-a)' }">
        {{ cur.rd === 0 ? 'x0 ← discarded (0)' : `x${cur.rd} ← ${fmtNum(trace.clamped)}` }}
      </span>
    </div>

    <div style="margin-bottom: 10px">
      <select v-model.number="selectedIdx" class="hw-preset-select" aria-label="Select Xapex instruction preset">
        <option v-for="(p, idx) in presets" :key="p.label" :value="idx">{{ p.label }}</option>
      </select>
      <div class="hw-preset-pills is-collapsible">
        <button
          v-for="(p, idx) in presets"
          :key="p.label"
          type="button"
          class="hw-btn"
          :class="{ active: selectedIdx === idx }"
          @click="selectedIdx = idx"
        >
          {{ p.label }}
        </button>
      </div>
    </div>

    <div class="hw-mobile-scroll-hint">↔ Swipe horizontally to inspect both lanes, MUX2 feedback, sat32, and mac_acc</div>
    <div style="overflow-x: auto; padding-bottom: 4px">
      <svg
        viewBox="0 0 760 310"
        class="hw-svg-diagram"
        style="min-width: 580px"
        role="img"
        aria-label="Xapex dual-lane multiply-accumulate hardware datapath showing Lane 1 and Lane 0 multipliers, base MUX2 selecting mac_acc or 0, ADDER, sat32 clamp, and mac_acc register feedback loop"
      >
        <HwSvgDefs prefix="ch1-mac" />

        <!-- Top Status Bar -->
        <rect x="8" y="6" width="744" height="24" rx="5" fill="var(--vp-c-bg)" stroke="var(--vp-c-divider)" stroke-width="1" />
        <text x="18" y="22" font-size="11" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-active)">
          {{ cur.insn }}
        </text>
        <text x="740" y="22" text-anchor="end" font-size="10" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">
          funct3 = {{ cur.funct3 }} · prior mac_acc = {{ fmtNum(cur.priorAcc) }}
        </text>

        <!-- INPUT REGISTERS: rs1 & rs2 -->
        <g :opacity="trace.isGet ? 0.35 : 1">
          <rect x="8" y="42" width="166" height="62" rx="7" fill="var(--vp-c-bg)" :stroke="trace.isGet ? 'var(--vp-c-divider)' : 'var(--hw-sig-active)'" stroke-width="1.5" />
          <text x="91" y="57" text-anchor="middle" font-size="10" font-weight="700" fill="var(--hw-sig-active)">
            rs1 ({{ trace.rs1Hex }})
          </text>
          <line x1="16" y1="63" x2="166" y2="63" stroke="var(--vp-c-divider)" stroke-width="1" />
          <template v-if="trace.isSet">
            <text x="91" y="86" text-anchor="middle" font-size="10.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">
              s32 = {{ fmtNum(cur.rs1Scalar ?? 0) }}
            </text>
          </template>
          <template v-else>
            <text x="16" y="79" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-b)">31..16 (a1):</text>
            <text x="166" y="79" text-anchor="end" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-b)">{{ cur.a1 }}</text>
            <text x="16" y="96" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-a)">15..0 (a0):</text>
            <text x="166" y="96" text-anchor="end" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-a)">{{ cur.a0 }}</text>
          </template>
        </g>

        <g :opacity="trace.isMac ? 1 : 0.35">
          <rect x="8" y="114" width="166" height="62" rx="7" fill="var(--vp-c-bg)" :stroke="trace.isMac ? 'var(--hw-sig-active)' : 'var(--vp-c-divider)'" stroke-width="1.5" />
          <text x="91" y="129" text-anchor="middle" font-size="10" font-weight="700" fill="var(--hw-sig-active)">
            rs2 ({{ trace.rs2Hex }})
          </text>
          <line x1="16" y1="135" x2="166" y2="135" stroke="var(--vp-c-divider)" stroke-width="1" />
          <text x="16" y="151" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-b)">31..16 (b1):</text>
          <text x="166" y="151" text-anchor="end" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-b)">{{ cur.b1 }}</text>
          <text x="16" y="168" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-a)">15..0 (b0):</text>
          <text x="166" y="168" text-anchor="end" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-a)">{{ cur.b0 }}</text>
        </g>

        <!-- DISTINCT LANE WIRING WITH HOP ARC -->
        <g :opacity="trace.isMac ? 1 : 0.25">
          <path d="M 174 75 L 259 75" fill="none" stroke="var(--hw-sig-b)" stroke-width="1.9" marker-end="url(#ch1-mac-arrow-b)" />
          <path
            d="M 174 147 L 182 147 A 6 6 0 0 1 194 147 L 208 147 L 208 93 L 259 93"
            fill="none"
            stroke="var(--hw-sig-b)"
            stroke-width="1.9"
            marker-end="url(#ch1-mac-arrow-b)"
          />
          <path d="M 174 94 L 188 94 L 188 152 L 259 152" fill="none" stroke="var(--hw-sig-a)" stroke-width="1.9" marker-end="url(#ch1-mac-arrow-a)" />
          <path d="M 174 166 L 259 166" fill="none" stroke="var(--hw-sig-a)" stroke-width="1.9" marker-end="url(#ch1-mac-arrow-a)" />
        </g>

        <!-- TWIN MULTIPLIER SYMBOLS -->
        <g :opacity="trace.isMac ? 1 : 0.25">
          <LogicGateSymbol type="MULT" :x="258" :y="61" :width="46" :height="46" label="×1" stroke="var(--hw-sig-b)" />
          <text x="281" y="120" text-anchor="middle" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-b)">
            p1={{ fmtNum(trace.p1) }}
          </text>

          <LogicGateSymbol type="MULT" :x="258" :y="136" :width="46" :height="46" label="×0" stroke="var(--hw-sig-a)" />
          <text x="281" y="195" text-anchor="middle" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-a)">
            p0={{ fmtNum(trace.p0) }}
          </text>

          <path d="M 304 84 L 382 84 L 382 112 L 410 112" fill="none" stroke="var(--hw-sig-b)" stroke-width="1.9" marker-end="url(#ch1-mac-arrow-b)" />
          <path d="M 304 159 L 382 159 L 382 124 L 410 124" fill="none" stroke="var(--hw-sig-a)" stroke-width="1.9" marker-end="url(#ch1-mac-arrow-a)" />
        </g>

        <!-- BASE ACCUMULATOR MUX2 (Dimmed when mac.set or mac.get bypasses ADDER) -->
        <g :opacity="trace.isMac ? 1 : 0.25">
          <line x1="172" y1="210" x2="210" y2="210" stroke="var(--hw-sig-ctrl)" stroke-width="1.8" />
          <text x="166" y="213" text-anchor="end" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-ctrl)">0</text>
          <LogicGateSymbol
            type="MUX2"
            :x="210"
            :y="198"
            :width="52"
            :height="46"
            label="Base"
            :in-labels="['1:0', '0:acc']"
            :select-label="trace.isClr ? 'clr=1' : 'clr=0'"
            :select-wire="true"
          />
          <!-- Centered value with ample horizontal clearance before vertical wire at x=394 -->
          <text x="328" y="213" text-anchor="middle" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-ctrl)">
            {{ fmtNum(trace.baseAcc) }}
          </text>
          <path d="M 262 221 L 394 221 L 394 158 L 410 158" fill="none" stroke="var(--hw-sig-ctrl)" stroke-width="1.9" marker-end="url(#ch1-mac-arrow-ctrl)" />
        </g>

        <!-- ADDER SYMBOL -->
        <g :opacity="trace.isMac ? 1 : 0.25">
          <LogicGateSymbol type="ADDER" :x="414" :y="104" :width="68" :height="68" label="Σ" stroke="var(--hw-sig-active)" />
          <text x="448" y="186" text-anchor="middle" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" :fill="trace.didClamp ? 'var(--hw-sig-critical)' : 'var(--vp-c-text-1)'">
            {{ trace.isMac ? fmtNum(trace.rawSum) : 'Bypassed' }}
          </text>
          <path d="M 482 138 L 509 138" fill="none" :stroke="trace.didClamp ? 'var(--hw-sig-critical)' : 'var(--hw-sig-active)'" stroke-width="2" :marker-end="trace.didClamp ? 'url(#ch1-mac-arrow-critical)' : 'url(#ch1-mac-arrow-active)'" />
        </g>

        <!-- Bypass wire for mac.set directly into mac_acc (reg) -->
        <path
          v-if="trace.isSet"
          d="M 174 58 L 684 58 L 684 106"
          fill="none"
          stroke="var(--hw-sig-active)"
          stroke-width="2.2"
          stroke-dasharray="5 3"
          marker-end="url(#ch1-mac-arrow-active)"
        />
        <text v-if="trace.isSet" x="430" y="50" text-anchor="middle" font-size="9.5" font-weight="700" fill="var(--hw-sig-active)">
          mac.set scalar bypass: s32(rs1) → mac_acc
        </text>

        <!-- STAGE 4: SAT32 CLAMP (Dimmed when mac.set/mac.get bypasses ADDER + clamp) + MAC_ACC REGISTER + FEEDBACK LOOP + RD -->
        <g :opacity="trace.isMac ? 1 : 0.25">
          <rect
            x="510"
            y="108"
            width="82"
            height="60"
            rx="7"
            :fill="trace.didClamp ? 'rgba(220, 38, 38, 0.08)' : 'var(--vp-c-bg)'"
            :stroke="trace.didClamp ? 'var(--hw-sig-critical)' : 'var(--hw-sig-active)'"
            stroke-width="1.6"
          />
          <text x="551" y="128" text-anchor="middle" font-size="10.5" font-weight="700" :fill="trace.didClamp ? 'var(--hw-sig-critical)' : 'var(--hw-sig-active)'">
            sat32
          </text>
          <text x="551" y="145" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">
            {{ trace.clampStatus }}
          </text>
          <text x="551" y="160" text-anchor="middle" font-size="9.5" fill="var(--vp-c-text-2)">[INT32]</text>

          <path d="M 592 138 L 615 138" fill="none" stroke="var(--hw-sig-state)" stroke-width="2" marker-end="url(#ch1-mac-arrow-state)" />
        </g>

        <!-- Dedicated mac_acc Flip-Flop Register -->
        <rect x="616" y="108" width="136" height="60" rx="7" fill="var(--vp-c-bg)" stroke="var(--hw-sig-state)" stroke-width="1.8" />
        <polygon points="616,154 624,160 616,166" fill="none" stroke="var(--hw-sig-state)" stroke-width="1.3" />
        <text x="684" y="127" text-anchor="middle" font-size="10.5" font-weight="700" fill="var(--hw-sig-state)">
          mac_acc (reg)
        </text>
        <text x="684" y="146" text-anchor="middle" font-size="10.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">
          {{ fmtNum(trace.clamped) }}
        </text>
        <text x="684" y="162" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" :fill="cur.rd === 0 ? 'var(--hw-sig-ctrl)' : 'var(--hw-sig-a)'">
          {{ cur.rd === 0 ? 'rd=x0 (drop)' : `→ x${cur.rd}` }}
        </text>

        <!-- mac.get readback target pill -->
        <template v-if="trace.isGet">
          <path d="M 656 108 L 656 76 L 694 76" fill="none" stroke="var(--hw-sig-active)" stroke-width="2.2" marker-end="url(#ch1-mac-arrow-active)" />
          <rect x="700" y="62" width="52" height="26" rx="5" fill="var(--vp-c-brand-soft)" stroke="var(--hw-sig-active)" stroke-width="1.4" />
          <text x="726" y="79" text-anchor="middle" font-size="10" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-active)">
            x{{ cur.rd }}
          </text>
          <text x="646" y="71" text-anchor="end" font-size="9.5" font-weight="700" fill="var(--hw-sig-active)">
            mac.get →
          </text>
        </template>

        <!-- FEEDBACK LOOP: mac_acc output -> bottom rail -> MUX2 lower input (0:acc) -->
        <g :opacity="trace.isMac ? 1 : 0.25">
          <path
            d="M 684 168 L 684 278 L 194 278 L 194 232 L 208 232"
            fill="none"
            stroke="var(--hw-sig-state)"
            stroke-width="2"
            :stroke-dasharray="trace.isClr || !trace.isMac ? '4 3' : undefined"
            marker-end="url(#ch1-mac-arrow-state)"
          />
          <rect x="306" y="266" width="288" height="20" rx="4" fill="var(--vp-c-bg)" stroke="var(--hw-sig-state)" stroke-width="1" />
          <text x="450" y="280" text-anchor="middle" font-size="9.5" font-weight="700" fill="var(--hw-sig-state)">
            mac_acc feedback loop (prior: {{ fmtNum(cur.priorAcc) }})
          </text>
        </g>

        <text x="380" y="303" text-anchor="middle" font-size="10" fill="var(--vp-c-text-2)">
          Dedicated mac_acc feedback preserves the two-read, one-write (2R1W) rs1/rs2/rd operand budget.
        </text>
      </svg>
    </div>
    <p class="hw-widget-caption">
      <strong class="hw-mono" style="color: var(--hw-sig-active)">{{ cur.insn }}:</strong> {{ cur.explain }}
    </p>
  </div>
</template>
