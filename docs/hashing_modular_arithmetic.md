# Part 2 — Modular Arithmetic (Hashing Module)

## 1. Why Modular Arithmetic Applies Here

The integrity-verification stage of the pipeline needs to produce a
**fixed-size fingerprint** of a file that changes completely if even
a single bit of the file is modified. SHA-256 achieves this using
**modular arithmetic** — specifically, arithmetic modulo 2³² — as the
mathematical foundation of its compression function.

## 2. What is Modular Arithmetic?

Modular arithmetic is a system of arithmetic for integers where numbers
"wrap around" after reaching a certain value — the **modulus**.

```
a mod n = r       where 0 ≤ r < n
```

Examples:
- 17 mod 5 = 2
- 256 mod 256 = 0
- (2³² - 1) + 1 mod 2³² = 0   (overflow wraps to 0)

## 3. How SHA-256 Uses Modular Arithmetic

SHA-256 processes input in 512-bit blocks. For each block, it runs
**64 rounds** of a compression function. Each round performs:

### Addition mod 2³²
```
T₁ = (h + Σ₁(e) + Ch(e,f,g) + Kₜ + Wₜ) mod 2³²
T₂ = (Σ₀(a) + Maj(a,b,c)) mod 2³²
```

Where:
- `h, e, a, b, c, f, g` are 32-bit working variables
- `Kₜ` are round constants (derived from cube roots of primes)
- `Wₜ` are message schedule words
- All additions are performed **mod 2³²** (modulo 4,294,967,296)

### Bitwise Operations
- **ROTR(x, n)**: Right-rotate x by n bits
- **SHR(x, n)**: Right-shift x by n bits
- **Ch(x, y, z)** = (x AND y) XOR (NOT x AND z)
- **Maj(x, y, z)** = (x AND y) XOR (x AND z) XOR (y AND z)
- **Σ₀(x)** = ROTR(x,2) XOR ROTR(x,13) XOR ROTR(x,22)
- **Σ₁(x)** = ROTR(x,6) XOR ROTR(x,11) XOR ROTR(x,25)

## 4. Properties Exploited by This Project

### Determinism
The same input always produces the same 256-bit hash.
```
SHA-256("hello") = 2cf24dba5fb0a30e26e83b2ac5b9e29e...
SHA-256("hello") = 2cf24dba5fb0a30e26e83b2ac5b9e29e...  (always)
```

### Avalanche Effect
A tiny change in input produces a completely different hash.
```
SHA-256("hello")  = 2cf24dba5fb0a30e26e83b2ac5b9e29e...
SHA-256("hellp")  = 46dff4c31b083c36ba5e7a90e1981b91...  (totally different!)
```

### Fixed Output Size
Regardless of input size, the output is always 256 bits (64 hex characters).

### One-Way Function
It is computationally infeasible to reverse the hash — you cannot
recover the original file from its hash.

## 5. Mapping to Code

| Math Concept              | Code                                          |
|---------------------------|-----------------------------------------------|
| Hash function H(m)        | `hashlib.sha256(data).hexdigest()`            |
| Chunked processing        | Read file in 8KB blocks → `hash.update(chunk)`|
| Deterministic digest      | `compute_sha256(file)` → 64-char hex string   |
| Equality comparison       | `current_hash == original_hash`               |
| Verdict                   | Match → "Authentic", Mismatch → "Tampered"   |

## 6. The Hash Store

We maintain a JSON database (`hash_store.json`) mapping filenames to
their "known-good" SHA-256 digests:

```json
{
  "image1.jpg": "a3f2b8c9d4e5f6...",
  "photo.png":  "7b8c9d0e1f2a3b..."
}
```

When a file is checked:
1. Compute its current SHA-256 hash
2. Look up the stored hash
3. Compare: `current == stored` → Authentic, else → Tampered

## 7. Test Coverage

`test_hashing.py` verifies:
- **Determinism**: Same file → same hash (every time)
- **Avalanche**: Different content → different hash
- **Bytes consistency**: File hash matches in-memory hash of same data
- **Empty file**: Known SHA-256 of empty input matches expected value
- **Register & Compare**: Authentic file passes, tampered file fails
- **Unknown file**: Unregistered file returns "Unknown" verdict
- **Store persistence**: JSON store survives load/save cycles
