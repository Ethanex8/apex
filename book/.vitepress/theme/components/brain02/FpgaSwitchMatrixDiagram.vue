<!--
  Purpose: Interactive MOSFET-level schematic of a Programmable Switch Matrix (SM) junction
           showing six SRAM-controlled nMOS pass transistors bridging West, North, East, and South
           metal tracks, linking interconnect delay directly to series R_sw and drain C_sw.
  Usage:   Embedded as <FpgaSwitchMatrixDiagram /> in Chapter 2 Section 2.
  Outputs: Route presets, per-switch SRAM toggles, mobile RC strip, and >=9.5pt schematic.
-->
<script setup lang="ts">
import { computed, ref } from 'vue'
import HwSvgDefs from '../symbols/HwSvgDefs.vue'
import MosfetSymbol from '../symbols/MosfetSymbol.vue'

type SwitchId = 'WE' | 'NS' | 'WN' | 'WS' | 'EN' | 'ES'

interface SwitchState {
  WE: boolean
  NS: boolean
  WN: boolean
  WS: boolean
  EN: boolean
  ES: boolean
}

const switches = ref<SwitchState>({
  WE: true,
  NS: false,
  WN: false,
  WS: false,
  EN: false,
  ES: false,
})

function toggleSwitch(id: SwitchId): void {
  switches.value = { ...switches.value, [id]: !switches.value[id] }
}

function applyPreset(preset: 'straight' | 'turn' | 'fanout' | 'open'): void {
  if (preset === 'straight') {
    switches.value = { WE: true, NS: false, WN: false, WS: false, EN: false, ES: false }
  } else if (preset === 'turn') {
    switches.value = { WE: false, NS: false, WN: false, WS: true, EN: false, ES: false }
  } else if (preset === 'fanout') {
    switches.value = { WE: true, NS: false, WN: false, WS: true, EN: false, ES: false }
  } else {
    switches.value = { WE: false, NS: false, WN: false, WS: false, EN: false, ES: false }
  }
}

// Compute which ports (W, N, E, S) are electrically connected to driven West input
const reach = computed(() => {
  const s = switches.value
  const adj: Record<'W' | 'N' | 'E' | 'S', Array<'W' | 'N' | 'E' | 'S'>> = {
    W: [],
    N: [],
    E: [],
    S: [],
  }
  const addEdge = (a: 'W' | 'N' | 'E' | 'S', b: 'W' | 'N' | 'E' | 'S') => {
    adj[a].push(b)
    adj[b].push(a)
  }
  if (s.WE) addEdge('W', 'E')
  if (s.NS) addEdge('N', 'S')
  if (s.WN) addEdge('W', 'N')
  if (s.WS) addEdge('W', 'S')
  if (s.EN) addEdge('E', 'N')
  if (s.ES) addEdge('E', 'S')

  const visited = new Set<'W' | 'N' | 'E' | 'S'>(['W'])
  const queue: Array<'W' | 'N' | 'E' | 'S'> = ['W']
  while (queue.length > 0) {
    const cur = queue.shift()!
    for (const nxt of adj[cur]) {
      if (!visited.has(nxt)) {
        visited.add(nxt)
        queue.push(nxt)
      }
    }
  }

  const onCount = Object.values(s).filter(Boolean).length
  const destinations = (['N', 'E', 'S'] as const).filter((p) => visited.has(p))
  const westActive = visited.has('W')
  const activePortsText = destinations.length > 0 ? `West → ${destinations.join(' + ')}` : 'West isolated (0 exits)'

  return {
    W: westActive,
    N: visited.has('N'),
    E: visited.has('E'),
    S: visited.has('S'),
    onCount,
    destinations,
    activePortsText,
    totalDrainLoad: 6, // Every track intersection hangs 3 switch drains per track (6 total at junction)
  }
})

const SWITCH_ITEMS: Array<{ id: SwitchId; label: string }> = [
  { id: 'WE', label: 'W↔E' },
  { id: 'NS', label: 'N↔S' },
  { id: 'WN', label: 'W↔N' },
  { id: 'WS', label: 'W↔S' },
  { id: 'EN', label: 'E↔N' },
  { id: 'ES', label: 'E↔S' },
]
</script>

<template>
  <div class="hw-widget">
    <div class="hw-widget-header">
      <div class="hw-widget-title">Programmable Switch Matrix (SRAM-Controlled nMOS Pass Switches)</div>
    </div>
    <div class="hw-widget-subtitle">
      Select a routing preset or click individual SRAM bits to see conducting nMOS channels route West across the junction
    </div>

    <div style="display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 8px; align-items: center">
      <span class="hw-label" style="margin: 0">Presets:</span>
      <button type="button" class="hw-btn hw-mono" @click="applyPreset('straight')">West → East</button>
      <button type="button" class="hw-btn hw-mono" @click="applyPreset('turn')">West → South</button>
      <button type="button" class="hw-btn hw-mono" @click="applyPreset('fanout')">Fan-Out (E + S)</button>
      <button type="button" class="hw-btn hw-mono" @click="applyPreset('open')">All Open</button>
    </div>

    <div style="display: flex; flex-wrap: wrap; gap: 5px; margin-bottom: 8px; align-items: center">
      <span class="hw-label" style="margin: 0">SRAM Bits:</span>
      <button
        v-for="sw in SWITCH_ITEMS"
        :key="sw.id"
        type="button"
        class="hw-btn hw-mono hw-bit-chip"
        :class="{ active: switches[sw.id] }"
        @click="toggleSwitch(sw.id)"
      >
        {{ sw.label }}={{ switches[sw.id] ? '1' : '0' }}
      </button>
    </div>

    <div class="hw-result-strip hw-mono">
      <span style="color: var(--hw-sig-active); font-weight: 700">{{ reach.activePortsText }}</span>
      <span style="color: var(--hw-sig-ctrl)">ON switches: {{ reach.onCount }} (series R_sw)</span>
      <span style="color: var(--vp-c-text-2)">Junction C_sw: 6 MOSFET drains attached</span>
    </div>

    <div class="hw-mobile-scroll-hint">Swipe horizontally to inspect the 6 nMOS switches and RC delay summary</div>
    <div style="overflow-x: auto; padding-bottom: 4px">
      <svg
        viewBox="0 0 740 314"
        class="hw-svg-diagram"
        style="min-width: 580px"
        role="img"
        aria-label="Programmable switch matrix junction with six SRAM-controlled nMOS pass transistors bridging West, North, East, and South metal routing tracks"
      >
        <HwSvgDefs prefix="sm-mos" />

        <!-- Junction Box Backdrop -->
        <rect x="116" y="42" width="388" height="228" rx="10" fill="var(--vp-c-bg)" stroke="var(--vp-c-divider)" stroke-width="1.4" stroke-dasharray="5 3" />
        <text x="128" y="60" font-size="10" font-weight="700" fill="var(--vp-c-text-2)">Switch Matrix (SM)</text>

        <!-- External Metal Routing Tracks -->
        <!-- West (Always Driven Input) -->
        <line x1="22" y1="156" x2="156" y2="156" stroke="var(--hw-sig-active)" stroke-width="2.8" marker-end="url(#sm-mos-arrow-active)" />
        <text x="24" y="144" font-size="10.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-active)">West (In)</text>

        <!-- North Track -->
        <line x1="310" y1="74" x2="310" y2="24" :stroke="reach.N ? 'var(--hw-sig-active)' : 'var(--vp-c-text-3)'" :stroke-width="reach.N ? 2.8 : 1.5" :marker-end="reach.N ? 'url(#sm-mos-arrow-active)' : undefined" />
        <text x="322" y="28" font-size="10.5" font-weight="700" font-family="var(--vp-font-family-mono)" :fill="reach.N ? 'var(--hw-sig-active)' : 'var(--vp-c-text-2)'">North</text>

        <!-- South Track -->
        <line x1="310" y1="238" x2="310" y2="294" :stroke="reach.S ? 'var(--hw-sig-active)' : 'var(--vp-c-text-3)'" :stroke-width="reach.S ? 2.8 : 1.5" :marker-end="reach.S ? 'url(#sm-mos-arrow-active)' : undefined" />
        <text x="322" y="294" font-size="10.5" font-weight="700" font-family="var(--vp-font-family-mono)" :fill="reach.S ? 'var(--hw-sig-active)' : 'var(--vp-c-text-2)'">South</text>

        <!-- East Track -->
        <line x1="464" y1="156" x2="544" y2="156" :stroke="reach.E ? 'var(--hw-sig-active)' : 'var(--vp-c-text-3)'" :stroke-width="reach.E ? 2.8 : 1.5" :marker-end="reach.E ? 'url(#sm-mos-arrow-active)' : undefined" />
        <text x="506" y="144" text-anchor="middle" font-size="10.5" font-weight="700" font-family="var(--vp-font-family-mono)" :fill="reach.E ? 'var(--hw-sig-active)' : 'var(--vp-c-text-2)'">East</text>

        <!-- Internal Hub Junction Dots -->
        <circle cx="156" cy="156" r="4" fill="var(--hw-sig-active)" />
        <circle cx="464" cy="156" r="4" :fill="reach.E ? 'var(--hw-sig-active)' : 'var(--vp-c-text-3)'" />
        <circle cx="310" cy="74" r="4" :fill="reach.N ? 'var(--hw-sig-active)' : 'var(--vp-c-text-3)'" />
        <circle cx="310" cy="238" r="4" :fill="reach.S ? 'var(--hw-sig-active)' : 'var(--vp-c-text-3)'" />

        <!-- 1. Straight W <-> E Horizontal Switch (centered at x=244, y=156) -->
        <line x1="156" y1="156" x2="220" y2="156" stroke="var(--hw-sig-active)" stroke-width="2.2" />
        <line x1="268" y1="156" x2="464" y2="156" :stroke="switches.WE ? 'var(--hw-sig-active)' : 'var(--vp-c-divider)'" :stroke-width="switches.WE ? 2.4 : 1.3" />
        <g transform="rotate(90, 244, 156)">
          <MosfetSymbol kind="nmos" :x="244" :y="156" :active="switches.WE" :gate-len="24" active-color="var(--hw-sig-active)" />
        </g>
        <g style="cursor: pointer" @click="toggleSwitch('WE')">
          <rect x="218" y="114" width="52" height="18" rx="4" :fill="switches.WE ? 'var(--vp-c-brand-soft)' : 'var(--vp-c-bg-soft)'" :stroke="switches.WE ? 'var(--hw-sig-ctrl)' : 'var(--vp-c-divider)'" />
          <text x="244" y="127" text-anchor="middle" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" :fill="switches.WE ? 'var(--hw-sig-ctrl)' : 'var(--vp-c-text-2)'">
            WE={{ switches.WE ? 1 : 0 }}
          </text>
        </g>

        <!-- 2. Straight N <-> S Vertical Switch (along x=310, hopping over y=156 cleanly) -->
        <path
          d="M 310 74 L 310 148 A 8 8 0 0 1 310 164 L 310 176"
          fill="none"
          :stroke="reach.N && switches.NS ? 'var(--hw-sig-active)' : switches.NS ? 'var(--hw-sig-a)' : 'var(--vp-c-divider)'"
          :stroke-width="switches.NS ? 2.2 : 1.3"
        />
        <line x1="310" y1="224" x2="310" y2="238" :stroke="reach.S && switches.NS ? 'var(--hw-sig-active)' : switches.NS ? 'var(--hw-sig-a)' : 'var(--vp-c-divider)'" :stroke-width="switches.NS ? 2.2 : 1.3" />
        <MosfetSymbol kind="nmos" :x="310" :y="200" :active="switches.NS" :gate-len="22" active-color="var(--hw-sig-active)" />
        <g style="cursor: pointer" @click="toggleSwitch('NS')">
          <rect x="318" y="172" width="50" height="18" rx="4" :fill="switches.NS ? 'var(--vp-c-brand-soft)' : 'var(--vp-c-bg-soft)'" :stroke="switches.NS ? 'var(--hw-sig-ctrl)' : 'var(--vp-c-divider)'" />
          <text x="343" y="185" text-anchor="middle" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" :fill="switches.NS ? 'var(--hw-sig-ctrl)' : 'var(--vp-c-text-2)'">
            NS={{ switches.NS ? 1 : 0 }}
          </text>
        </g>

        <!-- 3. Corner W <-> N Switch (vertical at x=190, y=106) -->
        <polyline points="156,156 156,136 190,136 190,130" fill="none" stroke="var(--hw-sig-active)" stroke-width="2" />
        <polyline points="190,82 190,74 310,74" fill="none" :stroke="switches.WN && reach.N ? 'var(--hw-sig-active)' : 'var(--vp-c-divider)'" :stroke-width="switches.WN ? 2.2 : 1.2" />
        <MosfetSymbol kind="nmos" :x="190" :y="106" :active="switches.WN" :gate-len="22" active-color="var(--hw-sig-active)" />
        <g style="cursor: pointer" @click="toggleSwitch('WN')">
          <rect x="202" y="88" width="52" height="18" rx="4" :fill="switches.WN ? 'var(--vp-c-brand-soft)' : 'var(--vp-c-bg-soft)'" :stroke="switches.WN ? 'var(--hw-sig-ctrl)' : 'var(--vp-c-divider)'" />
          <text x="228" y="101" text-anchor="middle" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" :fill="switches.WN ? 'var(--hw-sig-ctrl)' : 'var(--vp-c-text-2)'">
            WN={{ switches.WN ? 1 : 0 }}
          </text>
        </g>

        <!-- 4. Corner W <-> S Switch (vertical at x=190, y=206) -->
        <polyline points="156,156 156,176 190,176 190,182" fill="none" stroke="var(--hw-sig-active)" stroke-width="2" />
        <polyline points="190,230 190,238 310,238" fill="none" :stroke="switches.WS && reach.S ? 'var(--hw-sig-active)' : 'var(--vp-c-divider)'" :stroke-width="switches.WS ? 2.2 : 1.2" />
        <MosfetSymbol kind="nmos" :x="190" :y="206" :active="switches.WS" :gate-len="22" active-color="var(--hw-sig-active)" />
        <g style="cursor: pointer" @click="toggleSwitch('WS')">
          <rect x="202" y="198" width="52" height="18" rx="4" :fill="switches.WS ? 'var(--vp-c-brand-soft)' : 'var(--vp-c-bg-soft)'" :stroke="switches.WS ? 'var(--hw-sig-ctrl)' : 'var(--vp-c-divider)'" />
          <text x="228" y="211" text-anchor="middle" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" :fill="switches.WS ? 'var(--hw-sig-ctrl)' : 'var(--vp-c-text-2)'">
            WS={{ switches.WS ? 1 : 0 }}
          </text>
        </g>

        <!-- 5. Corner E <-> N Switch (vertical at x=430, y=106) -->
        <polyline points="464,156 464,136 430,136 430,130" fill="none" :stroke="reach.E ? 'var(--hw-sig-active)' : 'var(--vp-c-divider)'" :stroke-width="reach.E ? 2 : 1.2" />
        <polyline points="430,82 430,74 310,74" fill="none" :stroke="switches.EN && reach.N ? 'var(--hw-sig-active)' : 'var(--vp-c-divider)'" :stroke-width="switches.EN ? 2.2 : 1.2" />
        <MosfetSymbol kind="nmos" :x="430" :y="106" :active="switches.EN" gate-side="right" :gate-len="22" active-color="var(--hw-sig-active)" />
        <g style="cursor: pointer" @click="toggleSwitch('EN')">
          <rect x="366" y="88" width="50" height="18" rx="4" :fill="switches.EN ? 'var(--vp-c-brand-soft)' : 'var(--vp-c-bg-soft)'" :stroke="switches.EN ? 'var(--hw-sig-ctrl)' : 'var(--vp-c-divider)'" />
          <text x="391" y="101" text-anchor="middle" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" :fill="switches.EN ? 'var(--hw-sig-ctrl)' : 'var(--vp-c-text-2)'">
            EN={{ switches.EN ? 1 : 0 }}
          </text>
        </g>

        <!-- 6. Corner E <-> S Switch (vertical at x=430, y=206) -->
        <polyline points="464,156 464,176 430,176 430,182" fill="none" :stroke="reach.E ? 'var(--hw-sig-active)' : 'var(--vp-c-divider)'" :stroke-width="reach.E ? 2 : 1.2" />
        <polyline points="430,230 430,238 310,238" fill="none" :stroke="switches.ES && reach.S ? 'var(--hw-sig-active)' : 'var(--vp-c-divider)'" :stroke-width="switches.ES ? 2.2 : 1.2" />
        <MosfetSymbol kind="nmos" :x="430" :y="206" :active="switches.ES" gate-side="right" :gate-len="22" active-color="var(--hw-sig-active)" />
        <g style="cursor: pointer" @click="toggleSwitch('ES')">
          <rect x="366" y="198" width="50" height="18" rx="4" :fill="switches.ES ? 'var(--vp-c-brand-soft)' : 'var(--vp-c-bg-soft)'" :stroke="switches.ES ? 'var(--hw-sig-ctrl)' : 'var(--vp-c-divider)'" />
          <text x="391" y="211" text-anchor="middle" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" :fill="switches.ES ? 'var(--hw-sig-ctrl)' : 'var(--vp-c-text-2)'">
            ES={{ switches.ES ? 1 : 0 }}
          </text>
        </g>

        <!-- Right RC Physics Panel -->
        <rect x="556" y="34" width="172" height="244" rx="8" fill="var(--vp-c-bg)" stroke="var(--hw-sig-ctrl)" stroke-width="1.5" />
        <text x="642" y="58" text-anchor="middle" font-size="11" font-weight="700" fill="var(--hw-sig-ctrl)">
          RC Hop Physics
        </text>
        <line x1="568" y1="68" x2="716" y2="68" stroke="var(--vp-c-divider)" />

        <text x="570" y="90" font-size="9.5" font-weight="700" fill="var(--vp-c-text-1)">1. Series Channel R_sw</text>
        <text x="570" y="106" font-size="9.5" fill="var(--vp-c-text-2)">ON nMOS channel resists</text>
        <text x="570" y="120" font-size="9.5" fill="var(--vp-c-text-2)">current across each hop.</text>

        <text x="570" y="148" font-size="9.5" font-weight="700" fill="var(--vp-c-text-1)">2. Parasitic Drain C_sw</text>
        <text x="570" y="164" font-size="9.5" fill="var(--vp-c-text-2)">Even OFF switches hang</text>
        <text x="570" y="178" font-size="9.5" fill="var(--vp-c-text-2)">drain charge on the wire.</text>

        <line x1="568" y1="192" x2="716" y2="192" stroke="var(--vp-c-divider)" />
        <text x="642" y="214" text-anchor="middle" font-size="10" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-active)">
          ~0.3–0.6 ns / SM hop
        </text>
        <text x="642" y="232" text-anchor="middle" font-size="9.5" fill="var(--vp-c-text-2)">vs. ~0.05 ns local wire</text>
        <text x="642" y="258" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-ctrl)">
          Active: {{ reach.onCount }} / 6 ON
        </text>
      </svg>
    </div>

    <div class="hw-widget-caption">
      Each programmable routing junction places six SRAM-gated nMOS pass transistors across intersecting metal tracks; series switch resistance and parasitic drain capacitance make multi-hop routes slower than intra-tile merges.
    </div>
  </div>
</template>
