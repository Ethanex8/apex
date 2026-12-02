import DefaultTheme from 'vitepress/theme'
import type { Theme } from 'vitepress'
import Layout from './Layout.vue'
import MermaidDiagram from './MermaidDiagram.vue'
import CpuLoopDiagram from './components/brain01/CpuLoopDiagram.vue'
import UnsignedClockRing from './components/brain01/UnsignedClockRing.vue'
import ModularRingAdder from './components/brain01/ModularRingAdder.vue'
import SignExtensionWidener from './components/brain01/SignExtensionWidener.vue'
import RightShiftComparator from './components/brain01/RightShiftComparator.vue'
import RiscvBitfieldDecoder from './components/brain01/RiscvBitfieldDecoder.vue'
import OracleStepTracer from './components/brain01/OracleStepTracer.vue'
import RiscvFormatMatrix from './components/brain01/RiscvFormatMatrix.vue'
import XapexMacDatapath from './components/brain01/XapexMacDatapath.vue'
import MemoryMapDiagram from './components/brain01/MemoryMapDiagram.vue'
import LittleEndianByteLanes from './components/brain01/LittleEndianByteLanes.vue'
import TrapChoreographyDiagram from './components/brain01/TrapChoreographyDiagram.vue'
import CmosGateVisualizer from './components/brain02/CmosGateVisualizer.vue'
import MuxCriticalPathDiagram from './components/brain02/MuxCriticalPathDiagram.vue'
import FpgaFabricMatrixDiagram from './components/brain02/FpgaFabricMatrixDiagram.vue'
import FpgaLutVisualizer from './components/brain02/FpgaLutVisualizer.vue'
import HalfFullAdderDiagram from './components/brain02/HalfFullAdderDiagram.vue'
import RippleCarryVisualizer from './components/brain02/RippleCarryVisualizer.vue'
import CarryLookaheadTreeVisualizer from './components/brain02/CarryLookaheadTreeVisualizer.vue'
import FpgaCarryChainVisualizer from './components/brain02/FpgaCarryChainVisualizer.vue'
import AdderSubtractorMuxDiagram from './components/brain02/AdderSubtractorMuxDiagram.vue'
import UnsignedBorrowThresholdDiagram from './components/brain02/UnsignedBorrowThresholdDiagram.vue'
import AluComparatorDiagram from './components/brain02/AluComparatorDiagram.vue'
import BarrelShifterCascadeDiagram from './components/brain02/BarrelShifterCascadeDiagram.vue'
import BarrelShifterVisualizer from './components/brain02/BarrelShifterVisualizer.vue'
import AluDatapathExplorer from './components/brain02/AluDatapathExplorer.vue'
import LatchVsFlipFlopDiagram from './components/brain03/LatchVsFlipFlopDiagram.vue'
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

export default {
  extends: DefaultTheme,
  Layout,
  enhanceApp({ app }) {
    app.component('MermaidDiagram', MermaidDiagram)
    app.component('MosfetSymbol', MosfetSymbol)
    app.component('LogicGateSymbol', LogicGateSymbol)
    app.component('HwSvgDefs', HwSvgDefs)
    app.component('BitToggleRow', BitToggleRow)
    app.component('CpuLoopDiagram', CpuLoopDiagram)
    app.component('UnsignedClockRing', UnsignedClockRing)
    app.component('ModularRingAdder', ModularRingAdder)
    app.component('SignExtensionWidener', SignExtensionWidener)
    app.component('RightShiftComparator', RightShiftComparator)
    app.component('RiscvBitfieldDecoder', RiscvBitfieldDecoder)
    app.component('OracleStepTracer', OracleStepTracer)
    app.component('RiscvFormatMatrix', RiscvFormatMatrix)
    app.component('XapexMacDatapath', XapexMacDatapath)
    app.component('MemoryMapDiagram', MemoryMapDiagram)
    app.component('LittleEndianByteLanes', LittleEndianByteLanes)
    app.component('TrapChoreographyDiagram', TrapChoreographyDiagram)
    app.component('CmosGateVisualizer', CmosGateVisualizer)
    app.component('MuxCriticalPathDiagram', MuxCriticalPathDiagram)
    app.component('FpgaFabricMatrixDiagram', FpgaFabricMatrixDiagram)
    app.component('FpgaLutVisualizer', FpgaLutVisualizer)
    app.component('HalfFullAdderDiagram', HalfFullAdderDiagram)
    app.component('RippleCarryVisualizer', RippleCarryVisualizer)
    app.component('CarryLookaheadTreeVisualizer', CarryLookaheadTreeVisualizer)
    app.component('FpgaCarryChainVisualizer', FpgaCarryChainVisualizer)
    app.component('AdderSubtractorMuxDiagram', AdderSubtractorMuxDiagram)
    app.component('UnsignedBorrowThresholdDiagram', UnsignedBorrowThresholdDiagram)
    app.component('AluComparatorDiagram', AluComparatorDiagram)
    app.component('BarrelShifterCascadeDiagram', BarrelShifterCascadeDiagram)
    app.component('BarrelShifterVisualizer', BarrelShifterVisualizer)
    app.component('AluDatapathExplorer', AluDatapathExplorer)
    app.component('LatchVsFlipFlopDiagram', LatchVsFlipFlopDiagram)
    app.component('ClockTimingBudgetVisualizer', ClockTimingBudgetVisualizer)
    app.component('RegfileExplorer', RegfileExplorer)
    app.component('ImmediateWireRouter', ImmediateWireRouter)
    app.component('UartSystemOverviewDiagram', UartSystemOverviewDiagram)
    app.component('MetastableHillDiagram', MetastableHillDiagram)
    app.component('MetastabilityExplorer', MetastabilityExplorer)
    app.component('SynchronizerTopologyDiagram', SynchronizerTopologyDiagram)
    app.component('ResetBridgeTimingDiagram', ResetBridgeTimingDiagram)
    app.component('UartFrameExplorer', UartFrameExplorer)
    app.component('OversamplingDriftVisualizer', OversamplingDriftVisualizer)
    app.component('CircularFifoVisualizer', CircularFifoVisualizer)
    app.component('UartFsmDiagram', UartFsmDiagram)
  },
} satisfies Theme
