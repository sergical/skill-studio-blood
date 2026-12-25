// Calls the Blood library from Deno through its C interface.  deno run --allow-ffi --allow-read explore/ffi/hosts/deno.ts DIR
const here = new URL('.', import.meta.url).pathname
const lib = Deno.dlopen(here + '../../../out/libffiprobe.dylib', {
  probe_add: { parameters: ['u64', 'u64'], result: 'u64' },
  probe_skills: { parameters: ['buffer', 'usize', 'buffer', 'usize'], result: 'i64' },
})
console.log('probe_add(2, 40) =', String(lib.symbols.probe_add(2n, 40n)))
const dir = new TextEncoder().encode(Deno.args[0])
let out = new Uint8Array(16)
let n = Number(lib.symbols.probe_skills(dir, BigInt(dir.length), out, BigInt(out.length)))
console.log('first call with a 16-byte buffer returned', n)
if (n < 0) {
  out = new Uint8Array(-n)
  const t0 = performance.now()
  n = Number(lib.symbols.probe_skills(dir, BigInt(dir.length), out, BigInt(out.length)))
  console.log(`second call returned ${n} bytes in ${(performance.now() - t0).toFixed(2)} ms`)
}
const lines = new TextDecoder().decode(out.subarray(0, n)).trimEnd().split('\n')
console.log(lines.length, 'skills; first:', lines[0])
