<!--
  Purpose: Program-first CPU fetch-decode-execute-commit block diagram stepping through a
           5-instruction sensor array summation loop across PC, registers, and BRAM memory.
  Usage:   Embedded as <CpuLoopDiagram /> in Chapter 1 Section 1.
  Outputs: Step controls, mobile result strip, active architectural datapath SVG, and state card.
-->
<script setup lang="ts">
import { computed, ref } from 'vue'
import HwSvgDefs from '../symbols/HwSvgDefs.vue'

interface LoopStep {
  step: number
  asm: string
  wordHex: string
  pc: string
  nextPc: string
  decodeType: string
  decodeFields: string
  execAction: string
  regs: { x10: number; x11: string; x12: number; x13: number }
  changedReg: string
  usesMem: boolean
  isBranch: boolean
  note: string
}

const traceSteps: LoopStep[] = [
  {
    step: 0,
    asm: 'Initial State (Before Step 1)',
    wordHex: '—',
    pc: '0x0000_0000',
    nextPc: '0x0000_0000',
    decodeType: 'Idle before Step 1',
    decodeFields: 'x10=0, x11=0x1000_0000',
    execAction: 'Memory[0x1000_0000] holds 32-bit samples [10, −3, 7]',
    regs: { x10: 0, x11: '0x1000_0000', x12: 3, x13: 0 },
    changedReg: '',
    usesMem: false,
    isBranch: false,
    note: 'Before instruction 1 executes, registers hold the loop sum (0), base memory pointer, and count (3).',
  },
  {
    step: 1,
    asm: '0x00: lw x13, 0(x11)',
    wordHex: '0x0005_A683',
    pc: '0x0000_0000',
    nextPc: '0x0000_0004',
    decodeType: 'Load Word (lw)',
    decodeFields: 'rs1=x11, imm=0, rd=x13',
    execAction: 'Reads Mem[0x1000_0000] = 10 → writes x13 = 10; PC ← 0x04',
    regs: { x10: 0, x11: '0x1000_0000', x12: 3, x13: 10 },
    changedReg: 'x13',
    usesMem: true,
    isBranch: false,
    note: 'Fetch reads 0x0005_A683 at PC=0x00, loads 32-bit sample 10 into x13, and steps PC by +4.',
  },
  {
    step: 2,
    asm: '0x04: add x10, x10, x13',
    wordHex: '0x00D5_0533',
    pc: '0x0000_0004',
    nextPc: '0x0000_0008',
    decodeType: 'Add Registers (add)',
    decodeFields: 'rs1=x10, rs2=x13, rd=x10',
    execAction: 'Adds 0 + 10 = 10 → writes x10 = 10; PC ← 0x08',
    regs: { x10: 10, x11: '0x1000_0000', x12: 3, x13: 10 },
    changedReg: 'x10',
    usesMem: false,
    isBranch: false,
    note: 'Register-to-register add reads prior x10 and x13, adds them in 32 bits, and commits x10 = 10.',
  },
  {
    step: 3,
    asm: '0x08: addi x11, x11, 4',
    wordHex: '0x0045_8593',
    pc: '0x0000_0008',
    nextPc: '0x0000_000C',
    decodeType: 'Add Constant (addi)',
    decodeFields: 'rs1=x11, imm=+4, rd=x11',
    execAction: 'Advances byte pointer +4 → x11 = 0x1000_0004; PC ← 0x0C',
    regs: { x10: 10, x11: '0x1000_0004', x12: 3, x13: 10 },
    changedReg: 'x11',
    usesMem: false,
    isBranch: false,
    note: 'Each 32-bit sample occupies 4 byte addresses, so stepping to the next sample adds +4 to pointer x11.',
  },
  {
    step: 4,
    asm: '0x0C: addi x12, x12, −1',
    wordHex: '0xFFF6_0613',
    pc: '0x0000_000C',
    nextPc: '0x0000_0010',
    decodeType: 'Add Constant (addi)',
    decodeFields: 'rs1=x12, imm=−1, rd=x12',
    execAction: 'Adds 3 + (−1) = 2 → writes x12 = 2; PC ← 0x10',
    regs: { x10: 10, x11: '0x1000_0004', x12: 2, x13: 10 },
    changedReg: 'x12',
    usesMem: false,
    isBranch: false,
    note: 'Fixed-width 12-bit 0xFFF widens to −1 so the same add rule decrements loop counter x12 from 3 to 2.',
  },
  {
    step: 5,
    asm: '0x10: bne x12, x0, −16',
    wordHex: '0xFE06_18E3',
    pc: '0x0000_0010',
    nextPc: '0x0000_0000',
    decodeType: 'Branch Not Equal (bne)',
    decodeFields: 'rs1=x12, rs2=x0, off=−16',
    execAction: 'Since x12 != x0, branches PC ← 0x10 − 16 = 0x00 (x10..x13 unchanged)',
    regs: { x10: 10, x11: '0x1000_0004', x12: 2, x13: 10 },
    changedReg: '',
    usesMem: false,
    isBranch: true,
    note: 'Comparing x12 (2) != x0 (0) diverts next PC backward 16 bytes to 0x00 for the second iteration.',
  },
]

const stepIdx = ref<number>(1)
const cur = computed(() => traceSteps[stepIdx.value])
</script>

<template>
  <div class="hw-widget">
    <div class="hw-widget-header">
      <div class="hw-widget-title">CPU Fetch–Decode–Execute–Commit Loop (5-Instruction Array Sum)</div>
    </div>
    <p class="hw-widget-subtitle">
      Step through the first iteration over 32-bit samples [10, −3, 7] to trace how each instruction updates PC, registers, or memory.
    </p>

    <div class="hw-result-strip hw-mono">
      <span style="color: var(--hw-sig-active); font-weight: 700">Step {{ cur.step }}: {{ cur.asm }}</span>
      <span style="color: var(--hw-sig-ctrl)">PC: {{ cur.pc }} → {{ cur.nextPc }}</span>
      <span style="color: var(--hw-sig-a)">x10={{ cur.regs.x10 }}, x12={{ cur.regs.x12 }}, x13={{ cur.regs.x13 }}</span>
    </div>

    <div style="display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 10px">
      <button
        v-for="s in traceSteps"
        :key="s.step"
        type="button"
        class="hw-btn hw-mono"
        :class="{ active: stepIdx === s.step }"
        @click="stepIdx = s.step"
      >
        {{ s.step === 0 ? 'Reset' : `${s.step}. ${s.asm.split(': ')[1].split(',')[0]}` }}
      </button>
    </div>

    <div class="hw-mobile-scroll-hint">Swipe horizontally to trace PC, Decoder, Registers, and Execution Units</div>
    <div style="overflow-x: auto; padding-bottom: 4px">
      <svg
        viewBox="0 0 704 226"
        class="hw-svg-diagram"
        style="min-width: 560px"
        role="img"
        aria-label="Processor fetch-decode-execute-commit block diagram connecting Program Counter, Instruction Memory, Register File, ALU, and Data Memory"
      >
        <HwSvgDefs prefix="cpu-loop" />

        <!-- 1. Program Counter (PC) -->
        <rect x="18" y="34" width="126" height="66" rx="8" fill="var(--vp-c-bg)" stroke="var(--hw-sig-ctrl)" stroke-width="1.8" />
        <text x="81" y="54" text-anchor="middle" font-size="10.5" font-weight="700" fill="var(--hw-sig-ctrl)">1. Program Counter</text>
        <text x="81" y="72" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">
          PC = {{ cur.pc }}
        </text>
        <text x="81" y="88" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-active)">
          Next → {{ cur.nextPc }}
        </text>

        <!-- Fetch Wire: PC -> Instruction Memory -->
        <line x1="144" y1="67" x2="174" y2="67" stroke="var(--hw-sig-ctrl)" stroke-width="1.8" marker-end="url(#cpu-loop-arrow-ctrl)" />

        <!-- 2. Instruction Memory + Decoder -->
        <rect x="178" y="24" width="174" height="86" rx="8" fill="var(--vp-c-bg)" stroke="var(--hw-sig-active)" stroke-width="1.7" />
        <text x="265" y="43" text-anchor="middle" font-size="10.5" font-weight="700" fill="var(--hw-sig-active)">2. Fetch &amp; Decode</text>
        <text x="265" y="61" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">
          Word: {{ cur.wordHex }}
        </text>
        <text x="265" y="79" text-anchor="middle" font-size="9.5" fill="var(--vp-c-text-2)">
          {{ cur.decodeType }}
        </text>
        <text x="265" y="96" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">
          {{ cur.decodeFields }}
        </text>

        <!-- Decode Wire -> Register File -->
        <line x1="352" y1="67" x2="384" y2="67" stroke="var(--hw-sig-active)" stroke-width="1.8" marker-end="url(#cpu-loop-arrow-active)" />

        <!-- 3. Register File (x0..x31) -->
        <rect x="388" y="18" width="148" height="106" rx="8" fill="var(--vp-c-bg)" :stroke="cur.changedReg ? 'var(--hw-sig-a)' : 'var(--vp-c-divider)'" :stroke-width="cur.changedReg ? 1.9 : 1.3" />
        <text x="462" y="37" text-anchor="middle" font-size="10.5" font-weight="700" fill="var(--hw-sig-a)">3. Register File (x0=0)</text>
        <text x="401" y="56" font-size="9.5" font-family="var(--vp-font-family-mono)" :font-weight="cur.changedReg === 'x10' ? '700' : '400'" :fill="cur.changedReg === 'x10' ? 'var(--hw-sig-a)' : 'var(--vp-c-text-1)'">
          x10 (sum) = {{ cur.regs.x10 }}
        </text>
        <text x="401" y="73" font-size="9.5" font-family="var(--vp-font-family-mono)" :font-weight="cur.changedReg === 'x11' ? '700' : '400'" :fill="cur.changedReg === 'x11' ? 'var(--hw-sig-a)' : 'var(--vp-c-text-1)'">
          x11 (ptr) = {{ cur.regs.x11 }}
        </text>
        <text x="401" y="90" font-size="9.5" font-family="var(--vp-font-family-mono)" :font-weight="cur.changedReg === 'x12' ? '700' : '400'" :fill="cur.changedReg === 'x12' ? 'var(--hw-sig-a)' : 'var(--vp-c-text-1)'">
          x12 (cnt) = {{ cur.regs.x12 }}
        </text>
        <text x="401" y="107" font-size="9.5" font-family="var(--vp-font-family-mono)" :font-weight="cur.changedReg === 'x13' ? '700' : '400'" :fill="cur.changedReg === 'x13' ? 'var(--hw-sig-a)' : 'var(--vp-c-text-1)'">
          x13 (val) = {{ cur.regs.x13 }}
        </text>

        <!-- Reg -> Math/Compare -> Data Memory address wire -->
        <line x1="536" y1="48" x2="572" y2="48" stroke="var(--hw-sig-a)" stroke-width="1.8" marker-end="url(#cpu-loop-arrow-a)" />
        <line
          x1="631"
          y1="78"
          x2="631"
          y2="88"
          :stroke="cur.usesMem ? 'var(--hw-sig-active)' : 'var(--vp-c-text-3)'"
          :stroke-width="cur.usesMem ? 1.8 : 1.2"
          :marker-end="cur.usesMem ? 'url(#cpu-loop-arrow-active)' : 'url(#cpu-loop-arrow-muted)'"
        />

        <!-- 4. Execution & Data Memory -->
        <rect x="576" y="20" width="110" height="58" rx="8" fill="var(--vp-c-bg)" :stroke="cur.step > 0 && !cur.usesMem ? 'var(--hw-sig-b)' : 'var(--vp-c-divider)'" :stroke-width="cur.step > 0 && !cur.usesMem ? 1.8 : 1.2" />
        <text x="631" y="41" text-anchor="middle" font-size="10" font-weight="700" fill="var(--hw-sig-b)">Math / Compare</text>
        <text x="631" y="58" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">
          {{ cur.isBranch ? 'x12 != 0' : cur.usesMem ? 'addr+0' : cur.step === 0 ? 'Idle' : '32-bit add' }}
        </text>

        <rect x="576" y="92" width="110" height="58" rx="8" fill="var(--vp-c-bg)" :stroke="cur.usesMem ? 'var(--hw-sig-active)' : 'var(--vp-c-divider)'" :stroke-width="cur.usesMem ? 1.9 : 1.2" />
        <text x="631" y="113" text-anchor="middle" font-size="10" font-weight="700" fill="var(--hw-sig-active)">Data Memory</text>
        <text x="631" y="130" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">
          [10, −3, 7]
        </text>

        <!-- Writeback Wire: ALU + Data Memory feed one shared Register File writeback bus -->
        <path
          d="M 576 68 L 560 68 L 560 134"
          fill="none"
          :stroke="cur.changedReg && !cur.usesMem ? 'var(--hw-sig-a)' : 'var(--vp-c-divider)'"
          :stroke-width="cur.changedReg && !cur.usesMem ? 1.9 : 1.1"
        />
        <line
          x1="576"
          y1="134"
          x2="560"
          y2="134"
          :stroke="cur.usesMem ? 'var(--hw-sig-a)' : 'var(--vp-c-divider)'"
          :stroke-width="cur.usesMem ? 1.9 : 1.1"
        />
        <path
          d="M 560 134 L 462 134 L 462 128"
          fill="none"
          :stroke="cur.changedReg ? 'var(--hw-sig-a)' : 'var(--vp-c-divider)'"
          :stroke-width="cur.changedReg ? 1.9 : 1.1"
          :marker-end="cur.changedReg ? 'url(#cpu-loop-arrow-a)' : undefined"
        />
        <!-- Next-PC Feedback Wire: ALU/Compare branch resolution -> PC -->
        <path
          d="M 686 49 L 696 49 L 696 178 L 81 178 L 81 101"
          fill="none"
          :stroke="cur.isBranch ? 'var(--hw-sig-ctrl)' : 'var(--vp-c-text-3)'"
          :stroke-width="cur.isBranch ? 2.1 : 1.4"
          stroke-dasharray="4 3"
          :marker-end="cur.isBranch ? 'url(#cpu-loop-arrow-ctrl)' : 'url(#cpu-loop-arrow-muted)'"
        />
        <text x="356" y="172" text-anchor="middle" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" :fill="cur.isBranch ? 'var(--hw-sig-ctrl)' : 'var(--vp-c-text-2)'">
          Next-PC Update: {{ cur.step === 0 ? 'Reset holds PC at 0x0000_0000' : cur.isBranch ? 'PC ← PC − 16 (Loop Jump)' : 'PC ← PC + 4 (Sequential Step)' }}
        </text>

        <!-- Commit Banner -->
        <rect x="18" y="190" width="668" height="28" rx="6" fill="var(--vp-c-bg-soft)" stroke="var(--vp-c-divider)" />
        <text x="352" y="208" text-anchor="middle" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">
          {{ cur.execAction }}
        </text>
      </svg>
    </div>

    <div class="hw-widget-caption">{{ cur.note }}</div>
  </div>
</template>
