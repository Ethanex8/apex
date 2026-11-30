<!-- Shared MSB-to-LSB bit toggle strip enforcing unified `signalBit=val` chip syntax. -->
<script setup lang="ts">
import { computed } from 'vue'

const props = withDefaults(
  defineProps<{
    label: string
    modelValue: number
    width?: number
    bitPrefix?: string
    accentColor?: string
  }>(),
  {
    width: 4,
    bitPrefix: '',
    accentColor: 'var(--vp-c-brand-1)',
  },
)

const emit = defineEmits<{
  'update:modelValue': [value: number]
}>()

const bits = computed(() => {
  const out: number[] = []
  for (let i = props.width - 1; i >= 0; i -= 1) {
    out.push(i)
  }
  return out
})

const prefix = computed(() => props.bitPrefix || props.label)

function bitVal(bit: number): number {
  return (props.modelValue >>> bit) & 1
}

function toggleBit(bit: number): void {
  const next = (props.modelValue ^ (1 << bit)) >>> 0
  emit('update:modelValue', next)
}
</script>

<template>
  <div class="hw-bit-toggle-group">
    <span class="hw-bit-toggle-label">{{ label }}</span>
    <div class="hw-bit-toggle-chips" role="group" :aria-label="label">
      <button
        v-for="bit in bits"
        :key="bit"
        type="button"
        class="hw-btn hw-mono hw-bit-chip"
        :aria-pressed="bitVal(bit) === 1"
        :style="
          bitVal(bit) === 1
            ? {
                borderColor: accentColor,
                color: accentColor,
                backgroundColor: 'var(--book-surface-subtle)',
              }
            : undefined
        "
        @click="toggleBit(bit)"
      >
        {{ prefix }}{{ bit }}={{ bitVal(bit) }}
      </button>
    </div>
  </div>
</template>
