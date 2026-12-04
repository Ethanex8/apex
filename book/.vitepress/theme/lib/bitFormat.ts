/**
 * Purpose: Pure 32-bit unsigned/signed bit-manipulation and formatting helpers shared across Apex hardware visualizers.
 * Usage: Imported by RV32 decoders, ALU/shifter visualizers, and `hardwareLib.test.mts`.
 * Invariants: Uses unsigned shifts (`>>> 0`) and `(val << (32 - w)) >> (32 - w)` sign extension so `w === 32` never wraps `1 << 32` to `1`.
 */

/** Full unsigned 32-bit mask (`2^32 - 1`). */
export const U32_MASK = 0xffff_ffff
/** Exact `2^32` modulus in `BigInt` for 33-bit carry/borrow arithmetic. */
export const U32_MOD_BIGINT = 0x1_0000_0000n
/** Bits per byte. */
export const BYTE_BITS = 8
/** Architectural RV32 word width in bits. */
export const WORD_BITS = 32

/** Coerce a JavaScript number to an unsigned 32-bit integer `[0, 0xFFFF_FFFF]`. */
export function toU32(val: number): number {
  return val >>> 0
}

/** Coerce a JavaScript number to a two's-complement signed 32-bit integer `[-2^31, 2^31 - 1]`. */
export function toI32(val: number): number {
  return val | 0
}

/** Extract inclusive bit slice `[hi:lo]` from a 32-bit word as an unsigned integer. */
export function extractBits(word: number, hi: number, lo: number): number {
  if (!Number.isInteger(lo) || !Number.isInteger(hi) || lo < 0 || hi >= WORD_BITS || hi < lo) {
    throw new RangeError(`Invalid bit slice [${hi}:${lo}] for 32-bit word`)
  }
  const width = hi - lo + 1
  const mask = width === WORD_BITS ? U32_MASK : (1 << width) - 1
  return ((word >>> lo) & mask) >>> 0
}

/** Sign-extend the lowest `widthBits` (`1..32`) of `val` to a JS signed 32-bit integer. */
export function signExtend(val: number, widthBits: number): number {
  if (!Number.isInteger(widthBits) || widthBits < 1 || widthBits > WORD_BITS) {
    throw new RangeError(`widthBits must be an integer in [1, ${WORD_BITS}], got ${widthBits}`)
  }
  const shift = WORD_BITS - widthBits
  return (val << shift) >> shift
}

/** Format a 32-bit integer as uppercase `0xXXXXXXXX`. */
export function fmtHex32(val: number): string {
  return `0x${toU32(val).toString(16).toUpperCase().padStart(8, '0')}`
}

/** Format a 32-bit or narrower unsigned integer as uppercase hex padded to `hexDigits` nibbles (without `0x`). */
export function fmtHexDigits(val: number, hexDigits: number): string {
  return toU32(val).toString(16).toUpperCase().padStart(hexDigits, '0')
}

/** Format a 32-bit integer as uppercase `0xXXXX_XXXX` with a 16-bit halfword separator. */
export function fmtHex32Underscore(val: number): string {
  const hex = toU32(val).toString(16).toUpperCase().padStart(8, '0')
  return `0x${hex.slice(0, 4)}_${hex.slice(4)}`
}

/** Format the lowest 8 bits of `val` as uppercase `0xXX`. */
export function fmtHexByte(val: number): string {
  return `0x${(val & 0xff).toString(16).toUpperCase().padStart(2, '0')}`
}

/** Format the lowest `bits` bits of `val` as a zero-padded binary string (safe up to 64 bits via `BigInt`). */
export function fmtBin(val: number, bits: number): string {
  if (!Number.isInteger(bits) || bits < 1) {
    throw new RangeError(`bits must be a positive integer, got ${bits}`)
  }
  return BigInt.asUintN(bits, BigInt(toU32(val))).toString(2).padStart(bits, '0')
}

/** Format a signed 32-bit integer with explicit unary `-` for negatives and bare decimal for zero/positives. */
export function fmtSignedI32(val: number): string {
  return String(toI32(val))
}
