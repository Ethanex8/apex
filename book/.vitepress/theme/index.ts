/**
 * Purpose: VitePress theme entrypoint registering global textbook hardware visualizers and symbols.
 * Usage: Loaded automatically by VitePress when rendering `.vitepress/theme`.
 * Invariants: Keys in `THEME_COMPONENTS` match the Vue tag names used across textbook chapters and markdown plugins.
 */
import DefaultTheme from 'vitepress/theme'
import type { Component } from 'vue'
import type { Theme } from 'vitepress'
import Layout from './Layout.vue'
import MermaidDiagram from './MermaidDiagram.vue'
import CpuLoopDiagram from './components/brain01/CpuLoopDiagram.vue'
import RiscvBitfieldDecoder from './components/brain01/RiscvBitfieldDecoder.vue'
import OracleStepTracer from './components/brain01/OracleStepTracer.vue'
import RiscvFormatMatrix from './components/brain01/RiscvFormatMatrix.vue'
import XapexMacDatapath from './components/brain01/XapexMacDatapath.vue'
import MemoryMapDiagram from './components/brain01/MemoryMapDiagram.vue'
import LittleEndianByteLanes from './components/brain01/LittleEndianByteLanes.vue'
import TrapChoreographyDiagram from './components/brain01/TrapChoreographyDiagram.vue'
import MemoryArrayDiagram from './components/brain02/MemoryArrayDiagram.vue'
import FpgaFabricMatrixDiagram from './components/brain02/FpgaFabricMatrixDiagram.vue'
import FpgaLogicTileDiagram from './components/brain02/FpgaLogicTileDiagram.vue'
import FpgaLutVisualizer from './components/brain02/FpgaLutVisualizer.vue'
import FpgaSwitchMatrixDiagram from './components/brain02/FpgaSwitchMatrixDiagram.vue'
import FpgaCarryChainVisualizer from './components/brain02/FpgaCarryChainVisualizer.vue'
import AdderSubtractorMuxDiagram from './components/brain02/AdderSubtractorMuxDiagram.vue'
import UnsignedBorrowThresholdDiagram from './components/brain02/UnsignedBorrowThresholdDiagram.vue'
import AluComparatorDiagram from './components/brain02/AluComparatorDiagram.vue'
import BarrelShifterVisualizer from './components/brain02/BarrelShifterVisualizer.vue'
import AluDatapathExplorer from './components/brain02/AluDatapathExplorer.vue'
import ClockTimingBudgetVisualizer from './components/brain03/ClockTimingBudgetVisualizer.vue'
import RegfileExplorer from './components/brain03/RegfileExplorer.vue'
import ImmediateWireRouter from './components/brain03/ImmediateWireRouter.vue'
import UartSystemOverviewDiagram from './components/brain04/UartSystemOverviewDiagram.vue'
import MetastableHillDiagram from './components/brain04/MetastableHillDiagram.vue'
import MetastabilityExplorer from './components/brain04/MetastabilityExplorer.vue'
import SynchronizerTopologyDiagram from './components/brain04/SynchronizerTopologyDiagram.vue'
import ResetBridgeTimingDiagram from './components/brain04/ResetBridgeTimingDiagram.vue'
import UartFrameExplorer from './components/brain04/UartFrameExplorer.vue'
import OversamplingDriftVisualizer from './components/brain04/OversamplingDriftVisualizer.vue'
import CircularFifoVisualizer from './components/brain04/CircularFifoVisualizer.vue'
import UartFsmDiagram from './components/brain04/UartFsmDiagram.vue'
import MosfetSymbol from './components/symbols/MosfetSymbol.vue'
import LogicGateSymbol from './components/symbols/LogicGateSymbol.vue'
import HwSvgDefs from './components/symbols/HwSvgDefs.vue'
import BitToggleRow from './components/symbols/BitToggleRow.vue'
import './custom.css'

const THEME_COMPONENTS: Record<string, Component> = {
  MermaidDiagram,
  MosfetSymbol,
  LogicGateSymbol,
  HwSvgDefs,
  BitToggleRow,
  CpuLoopDiagram,
  RiscvBitfieldDecoder,
  OracleStepTracer,
  RiscvFormatMatrix,
  XapexMacDatapath,
  MemoryMapDiagram,
  LittleEndianByteLanes,
  TrapChoreographyDiagram,
  MemoryArrayDiagram,
  FpgaFabricMatrixDiagram,
  FpgaLogicTileDiagram,
  FpgaLutVisualizer,
  FpgaSwitchMatrixDiagram,
  FpgaCarryChainVisualizer,
  AdderSubtractorMuxDiagram,
  UnsignedBorrowThresholdDiagram,
  AluComparatorDiagram,
  BarrelShifterVisualizer,
  AluDatapathExplorer,
  ClockTimingBudgetVisualizer,
  RegfileExplorer,
  ImmediateWireRouter,
  UartSystemOverviewDiagram,
  MetastableHillDiagram,
  MetastabilityExplorer,
  SynchronizerTopologyDiagram,
  ResetBridgeTimingDiagram,
  UartFrameExplorer,
  OversamplingDriftVisualizer,
  CircularFifoVisualizer,
  UartFsmDiagram,
}

export default {
  extends: DefaultTheme,
  Layout,
  enhanceApp({ app }) {
    for (const [name, component] of Object.entries(THEME_COMPONENTS)) {
      app.component(name, component)
    }
  },
} satisfies Theme
