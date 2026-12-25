// Calls the Blood library from Rust, linked statically.  Build lines are in docs/blood-exploration.md, under "Calling Blood from other languages".
use std::time::Instant;

extern "C" {
    fn probe_add(a: u64, b: u64) -> u64;
    fn probe_skills(dir: *const u8, dir_len: usize, out: *mut u8, out_len: usize) -> i64;
}

fn main() {
    let dir = std::env::args().nth(1).expect("usage: host DIR");
    println!("probe_add(2, 40) = {}", unsafe { probe_add(2, 40) });
    let mut out = vec![0u8; 16];
    let mut n = unsafe { probe_skills(dir.as_ptr(), dir.len(), out.as_mut_ptr(), out.len()) };
    println!("first call with a 16-byte buffer returned {n}");
    if n < 0 {
        out = vec![0u8; (-n) as usize];
        let t0 = Instant::now();
        n = unsafe { probe_skills(dir.as_ptr(), dir.len(), out.as_mut_ptr(), out.len()) };
        println!("second call returned {n} bytes in {:.2} ms", t0.elapsed().as_secs_f64() * 1000.0);
    }
    let text = std::str::from_utf8(&out[..n as usize]).unwrap();
    println!("{} skills; first: {}", text.lines().count(), text.lines().next().unwrap_or(""));
}
