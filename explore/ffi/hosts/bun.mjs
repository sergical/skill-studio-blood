// Calls the Blood library from Bun through its C interface.  bun explore/ffi/hosts/bun.mjs DIR
import { dlopen, FFIType, ptr } from 'bun:ffi'
import { resolve } from 'node:path'
const lib = dlopen(resolve(import.meta.dirname, '../../../out/libffiprobe.dylib'), {
  probe_add: { args: [FFIType.u64, FFIType.u64], returns: FFIType.u64 },
  probe_skills: { args: [FFIType.ptr, FFIType.usize, FFIType.ptr, FFIType.usize], returns: FFIType.i64 },
  blood_last_trap_code: { args: [], returns: FFIType.i32 },
})
console.log('probe_add(2, 40) =', String(lib.symbols.probe_add(2n, 40n)))
const dir = Buffer.from(process.argv[2])
let out = new Uint8Array(16)
let n = Number(lib.symbols.probe_skills(ptr(dir), dir.length, ptr(out), out.length))
console.log('first call with a 16-byte buffer returned', n)
if (n < 0) {
  out = new Uint8Array(-n)
  const t0 = performance.now()
  n = Number(lib.symbols.probe_skills(ptr(dir), dir.length, ptr(out), out.length))
  console.log(`second call returned ${n} bytes in ${(performance.now() - t0).toFixed(2)} ms`)
}
const lines = new TextDecoder().decode(out.subarray(0, n)).trimEnd().split('\n')
console.log(lines.length, 'skills; first:', lines[0])
console.log('trap code:', lib.symbols.blood_last_trap_code())
