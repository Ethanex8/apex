<!--
  Purpose: Interactive 32x32 dual-port register file explorer contrasting combinational pre-edge
           reads against synchronous posedge writes and x0 hardwired zero immunity.
  Usage:   Embedded as <RegfileExplorer /> in Chapter 2 Section 7.
  Outputs: Presets, interactive controls, Tick Rising Edge button, pre/post-edge strip, and SVG.
-->
<script setup lang="ts">
import { computed, ref } from 'vue'
import { fmtHex32Underscore as hex32, toU32 } from '../../lib/bitFormat.ts'
import HwSvgDefs from '../symbols/HwSvgDefs.vue'

/** Subset of RV32I GPR indices exposed inside the interactive register file panel. */
const WATCHED_REGS = [0, 1, 2, 5, 6] as const
/** Union of watched register numbers shown in `<RegfileExplorer />`. */
type WatchedReg = (typeof WATCHED_REGS)[number]

const regBank = ref<Record<WatchedReg, number>>({
  0: 0x0000_0000,
  1: 0x0000_000a,
  2: 0x0000_0020,
  5: 0x1234_5678,
  6: 0xffff_fffe,
})

const rs1 = ref<WatchedReg>(1)
const rs2 = ref<WatchedReg>(2)
const rd = ref<WatchedReg>(1)
const we = ref<0 | 1>(1)
const wdata = ref<number>(0x0000_000b)
const lastEvent = ref<string>('Ready: pre-edge reads show current stored state.')

const rdata1 = computed(() => (rs1.value === 0 ? 0 : regBank.value[rs1.value]))
const rdata2 = computed(() => (rs2.value === 0 ? 0 : regBank.value[rs2.value]))
const writeActive = computed(() => we.value === 1 && rd.value !== 0)

/** Commit a synchronous rising-edge write to `rd` when `we === 1` and `rd !== 0`. */
function tickEdge(): void {
  if (we.value === 0) {
    lastEvent.value = `posedge clk: we=0 held x${rd.value} unchanged at ${hex32(regBank.value[rd.value])}.`
    return
  }
  if (rd.value === 0) {
    lastEvent.value = `posedge clk: write to x0 blocked; x0 stays ${hex32(0)}.`
    return
  }
  const before = regBank.value[rd.value]
  regBank.value = { ...regBank.value, [rd.value]: toU32(wdata.value) }
  lastEvent.value = `posedge clk: x${rd.value} updated ${hex32(before)} -> ${hex32(wdata.value)}.`
}

/** Load one of the four textbook read/write/x0-guard scenarios into control inputs. */
function loadPreset(kind: 'addi' | 'x0' | 'dual' | 'we0'): void {
  regBank.value = {
    0: 0x0000_0000,
    1: 0x0000_000a,
    2: 0x0000_0020,
    5: 0x1234_5678,
    6: 0xffff_fffe,
  }
  if (kind === 'addi') {
    rs1.value = 1
    rs2.value = 0
    rd.value = 1
    we.value = 1
    wdata.value = 0x0000_000b
    lastEvent.value = 'addi x1, x1, 1 staged: rdata1 reads old 0x0000_000A while wdata waits for posedge clk.'
  } else if (kind === 'x0') {
    rs1.value = 0
    rs2.value = 1
    rd.value = 0
    we.value = 1
    wdata.value = 0xdead_beef
    lastEvent.value = 'x0 write guard staged: rd=x0 with we=1 and wdata=0xDEAD_BEEF.'
  } else if (kind === 'dual') {
    rs1.value = 2
    rs2.value = 5
    rd.value = 6
    we.value = 1
    wdata.value = 0x0000_00ff
    lastEvent.value = 'Dual-port read: rdata1 reads x2 while rdata2 reads x5 simultaneously.'
  } else {
    rs1.value = 5
    rs2.value = 6
    rd.value = 5
    we.value = 0
    wdata.value = 0xbad0_0000
    lastEvent.value = 'Write gated off (we=0): rising edge leaves x5 untouched.'
  }
}
</script>

<template>
  <div class="hw-widget">
    <div class="hw-widget-header">
      <div class="hw-widget-title">32x32 Dual-Port Register File Explorer</div>
    </div>
    <div class="hw-widget-subtitle">
      Select a scenario or register indices, inspect combinational reads before the edge, then click Tick Rising Edge to commit
    </div>

    <div style="display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 8px">
      <button type="button" class="hw-btn hw-mono" @click="loadPreset('addi')">addi x1, x1, 1</button>
      <button type="button" class="hw-btn hw-mono" @click="loadPreset('x0')">Write Guard (rd=x0)</button>
      <button type="button" class="hw-btn hw-mono" @click="loadPreset('dual')">Dual Read (x2, x5)</button>
      <button type="button" class="hw-btn hw-mono" @click="loadPreset('we0')">Disabled (we=0)</button>
      <button type="button" class="hw-btn hw-mono active" @click="tickEdge()">Tick Rising Edge (posedge clk)</button>
    </div>

    <div class="hw-result-strip hw-mono">
      <span style="color: var(--hw-sig-a); font-weight: 700">rdata1 (x{{ rs1 }}): {{ hex32(rdata1) }}</span>
      <span style="color: var(--hw-sig-b); font-weight: 700">rdata2 (x{{ rs2 }}): {{ hex32(rdata2) }}</span>
      <span :style="{ color: writeActive ? 'var(--hw-sig-active)' : 'var(--hw-sig-ctrl)', fontWeight: 700 }">
        {{ writeActive ? `Pending Write: x${rd} <= ${hex32(wdata)}` : `Write Blocked (${we === 0 ? 'we=0' : 'rd=x0'})` }}
      </span>
    </div>

    <div style="display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 10px">
      <div class="hw-card hw-mono" style="display: flex; flex-wrap: wrap; align-items: center; gap: 6px; font-size: 12px">
        <span>rs1:</span>
        <button v-for="r in WATCHED_REGS" :key="`rs1-${r}`" type="button" class="hw-btn" :class="{ active: rs1 === r }" @click="rs1 = r">x{{ r }}</button>
        <span style="margin-left: 6px">rs2:</span>
        <button v-for="r in WATCHED_REGS" :key="`rs2-${r}`" type="button" class="hw-btn" :class="{ active: rs2 === r }" @click="rs2 = r">x{{ r }}</button>
      </div>
      <div class="hw-card hw-mono" style="display: flex; flex-wrap: wrap; align-items: center; gap: 6px; font-size: 12px">
        <span>rd:</span>
        <button v-for="r in WATCHED_REGS" :key="`rd-${r}`" type="button" class="hw-btn" :class="{ active: rd === r }" @click="rd = r">x{{ r }}</button>
        <button type="button" class="hw-btn" :class="{ active: we === 1 }" @click="we = we === 1 ? 0 : 1">we = {{ we }}</button>
      </div>
    </div>

    <div class="hw-mobile-scroll-hint">Swipe horizontally to inspect register file write guard and dual read ports</div>
    <div style="overflow-x: auto; padding-bottom: 4px">
      <svg
        viewBox="0 0 660 210"
        class="hw-svg-diagram"
        style="min-width: 520px"
        role="img"
        aria-label="32x32 register file schematic showing synchronous write guard and dual combinational x0-guarded read ports"
      >
        <HwSvgDefs prefix="rfe" />
        <rect x="4" y="4" width="652" height="202" rx="8" fill="var(--vp-c-bg)" stroke="var(--vp-c-divider)" stroke-width="1.2" />

        <!-- Left Inputs (cleanly separated vertically: y=44, 96, 128, 156, 184) -->
        <text x="20" y="44" font-size="10.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-ctrl)">
          we={{ we }}, rd=x{{ rd }}
        </text>
        <line
          x1="138"
          y1="40"
          x2="206"
          y2="40"
          :stroke="writeActive ? 'var(--hw-sig-active)' : 'var(--hw-sig-ctrl)'"
          stroke-width="2"
          :marker-end="writeActive ? 'url(#rfe-arrow-active)' : 'url(#rfe-arrow-ctrl)'"
        />

        <text x="20" y="96" font-size="10" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-active)">
          wdata={{ hex32(wdata) }}
        </text>
        <line
          x1="158"
          y1="92"
          x2="200"
          y2="92"
          :stroke="writeActive ? 'var(--hw-sig-active)' : 'var(--vp-c-text-3)'"
          stroke-width="2"
          :marker-end="writeActive ? 'url(#rfe-arrow-active)' : 'url(#rfe-arrow-muted)'"
        />

        <text x="20" y="184" font-size="10" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-ctrl)">
          clk (posedge)
        </text>
        <line x1="120" y1="180" x2="204" y2="180" stroke="var(--hw-sig-ctrl)" stroke-width="1.6" />

        <!-- Write Guard -->
        <rect
          x="210"
          y="20"
          width="110"
          height="46"
          rx="6"
          fill="var(--vp-c-bg-soft)"
          :stroke="writeActive ? 'var(--hw-sig-active)' : 'var(--hw-sig-critical)'"
          stroke-width="1.6"
        />
        <text x="265" y="39" text-anchor="middle" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">
          we &amp;&amp; rd != 0
        </text>
        <text
          x="265"
          y="55"
          text-anchor="middle"
          font-size="9.5"
          font-weight="700"
          font-family="var(--vp-font-family-mono)"
          :fill="writeActive ? 'var(--hw-sig-a)' : 'var(--hw-sig-critical)'"
        >
          {{ writeActive ? 'ARMED (posedge)' : 'BLOCKED' }}
        </text>
        <line x1="265" y1="66" x2="265" y2="82" :stroke="writeActive ? 'var(--hw-sig-active)' : 'var(--vp-c-text-3)'" stroke-width="1.8" />

        <!-- Register Bank -->
        <rect x="204" y="82" width="210" height="114" rx="8" fill="var(--vp-c-bg-soft)" stroke="var(--hw-sig-state)" stroke-width="1.8" />
        <polygon points="204,174 213,180 204,186" fill="none" stroke="var(--hw-sig-ctrl)" stroke-width="1.5" />
        <text x="309" y="100" text-anchor="middle" font-size="10.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">
          regs[0..31] (32 x 32b)
        </text>

        <g v-for="(r, idx) in WATCHED_REGS" :key="`slot-${r}`">
          <rect
            x="216"
            :y="108 + idx * 16"
            width="186"
            height="13"
            rx="3"
            :fill="rd === r && we === 1 ? 'var(--vp-c-brand-soft)' : 'var(--vp-c-bg)'"
            :stroke="rs1 === r ? 'var(--hw-sig-a)' : rs2 === r ? 'var(--hw-sig-b)' : 'var(--vp-c-divider)'"
            stroke-width="1"
          />
          <text x="224" :y="118 + idx * 16" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">
            {{ r === 0 ? 'x0 (hardwired)' : `x${r}` }}
          </text>
          <text x="394" :y="118 + idx * 16" text-anchor="end" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">
            {{ hex32(regBank[r]) }}
          </text>
        </g>

        <!-- Read Address Wires -->
        <text x="20" y="128" font-size="10.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-a)">
          rs1 = x{{ rs1 }}
        </text>
        <line x1="94" y1="124" x2="200" y2="124" stroke="var(--hw-sig-a)" stroke-width="1.8" marker-end="url(#rfe-arrow-a)" />

        <text x="20" y="156" font-size="10.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-b)">
          rs2 = x{{ rs2 }}
        </text>
        <line x1="94" y1="152" x2="200" y2="152" stroke="var(--hw-sig-b)" stroke-width="1.8" marker-end="url(#rfe-arrow-b)" />

        <!-- Right Read Outputs -->
        <line x1="414" y1="118" x2="486" y2="118" stroke="var(--hw-sig-a)" stroke-width="2" marker-end="url(#rfe-arrow-a)" />
        <rect x="490" y="98" width="150" height="40" rx="6" fill="var(--vp-c-bg-soft)" stroke="var(--hw-sig-a)" stroke-width="1.5" />
        <text x="565" y="114" text-anchor="middle" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-a)">
          rdata1 ({{ rs1 === 0 ? 'x0 -> 0' : `regs[x${rs1}]` }})
        </text>
        <text x="565" y="130" text-anchor="middle" font-size="10.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">
          {{ hex32(rdata1) }}
        </text>

        <line x1="414" y1="158" x2="486" y2="158" stroke="var(--hw-sig-b)" stroke-width="2" marker-end="url(#rfe-arrow-b)" />
        <rect x="490" y="144" width="150" height="40" rx="6" fill="var(--vp-c-bg-soft)" stroke="var(--hw-sig-b)" stroke-width="1.5" />
        <text x="565" y="160" text-anchor="middle" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-b)">
          rdata2 ({{ rs2 === 0 ? 'x0 -> 0' : `regs[x${rs2}]` }})
        </text>
        <text x="565" y="176" text-anchor="middle" font-size="10.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">
          {{ hex32(rdata2) }}
        </text>
      </svg>
    </div>

    <div class="hw-widget-caption">{{ lastEvent }}</div>
  </div>
</template>
