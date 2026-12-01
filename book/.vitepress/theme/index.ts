import DefaultTheme from 'vitepress/theme'
import type { Theme } from 'vitepress'
import Layout from './Layout.vue'
import MermaidDiagram from './MermaidDiagram.vue'
import BinaryAdditionCarryDiagram from './components/brain01/BinaryAdditionCarryDiagram.vue'
import UnsignedClockRing from './components/brain01/UnsignedClockRing.vue'
import ModularRingAdder from './components/brain01/ModularRingAdder.vue'
import SignExtensionWidener from './components/brain01/SignExtensionWidener.vue'
import RightShiftComparator from './components/brain01/RightShiftComparator.vue'
import RiscvBitfieldDecoder from './components/brain01/RiscvBitfieldDecoder.vue'
import OracleStepTracer from './components/brain01/OracleStepTracer.vue'
import RiscvFormatMatrix from './components/brain01/RiscvFormatMatrix.vue'
import Product64SplitDiagram from './components/brain01/Product64SplitDiagram.vue'
import LuiBiasCarryDiagram from './components/brain01/LuiBiasCarryDiagram.vue'
import TimerRolloverTearDiagram from './components/brain01/TimerRolloverTearDiagram.vue'
import TruncatingDivisionComparator from './components/brain01/TruncatingDivisionComparator.vue'
import XapexMacDatapath from './components/brain01/XapexMacDatapath.vue'
import BitwiseGatePanel from './components/brain01/BitwiseGatePanel.vue'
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
    app.component('BinaryAdditionCarryDiagram', BinaryAdditionCarryDiagram)
    app.component('UnsignedClockRing', UnsignedClockRing)
    app.component('ModularRingAdder', ModularRingAdder)
    app.component('SignExtensionWidener', SignExtensionWidener)
    app.component('RightShiftComparator', RightShiftComparator)
    app.component('RiscvBitfieldDecoder', RiscvBitfieldDecoder)
    app.component('OracleStepTracer', OracleStepTracer)
    app.component('RiscvFormatMatrix', RiscvFormatMatrix)
    app.component('Product64SplitDiagram', Product64SplitDiagram)
    app.component('LuiBiasCarryDiagram', LuiBiasCarryDiagram)
    app.component('TimerRolloverTearDiagram', TimerRolloverTearDiagram)
    app.component('TruncatingDivisionComparator', TruncatingDivisionComparator)
    app.component('XapexMacDatapath', XapexMacDatapath)
    app.component('BitwiseGatePanel', BitwiseGatePanel)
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
  },
} satisfies Theme
