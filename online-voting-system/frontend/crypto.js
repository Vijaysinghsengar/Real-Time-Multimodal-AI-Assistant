/**
 * Client-Side Cryptography for CivicTrust Online Voting System:
 * - Chaum RSA Blind Signature blinding & unblinding (Phase 3)
 * - Paillier Homomorphic Encryption + Chaum-Pedersen 0/1 & Sum-to-1 ZKPs (Phase 4)
 *
 * Uses native ES BigInt + Web Crypto SHA-256 so private vote choices never leave the browser.
 */

const MOD_2_128 = 1n << 128n;

function bitLength(n) {
  return n === 0n ? 0 : n.toString(2).length;
}

function modNorm(a, m) {
  const res = a % m;
  return res >= 0n ? res : res + m;
}

function modPow(base, exp, mod) {
  let result = 1n;
  let b = modNorm(base, mod);
  let e = exp;
  while (e > 0n) {
    if (e & 1n) result = (result * b) % mod;
    b = (b * b) % mod;
    e >>= 1n;
  }
  return result;
}

function gcd(a, b) {
  let x = a < 0n ? -a : a;
  let y = b < 0n ? -b : b;
  while (y !== 0n) {
    const t = y;
    y = x % y;
    x = t;
  }
  return x;
}

function modInv(a, m) {
  let m0 = m;
  let x0 = 0n;
  let x1 = 1n;
  let aa = modNorm(a, m);
  if (m === 1n) return 0n;
  while (aa > 1n) {
    const q = aa / m0;
    let t = m0;
    m0 = aa % m0;
    aa = t;
    t = x0;
    x0 = x1 - q * x0;
    x1 = t;
  }
  if (x1 < 0n) x1 += m;
  return x1;
}

function randomBigIntBits(bits) {
  const byteLen = Math.ceil(bits / 8);
  const bytes = new Uint8Array(byteLen);
  crypto.getRandomValues(bytes);
  let hex = "";
  for (const b of bytes) hex += b.toString(16).padStart(2, "0");
  const mask = (1n << BigInt(bits)) - 1n;
  return BigInt("0x" + hex) & mask;
}

function randomBelow(n) {
  const bits = bitLength(n);
  while (true) {
    const r = randomBigIntBits(bits);
    if (r > 0n && r < n) return r;
  }
}

function randomCoprime(n) {
  while (true) {
    const r = randomBelow(n);
    if (gcd(r, n) === 1n) return r;
  }
}

function randomHexToken(byteLen = 24) {
  const bytes = new Uint8Array(byteLen);
  crypto.getRandomValues(bytes);
  return Array.from(bytes, (b) => b.toString(16).padStart(2, "0")).join("");
}

async function sha256Bytes(str) {
  const enc = new TextEncoder().encode(str);
  const buf = await crypto.subtle.digest("SHA-256", enc);
  return new Uint8Array(buf);
}

async function hashTokenToGroup(token, n) {
  const byteLen = Math.max(16, Math.floor((bitLength(n) - 1) / 8));
  const collected = [];
  let counter = 0;
  while (collected.length < byteLen) {
    const digest = await sha256Bytes(`OVS-BLIND-V1|${token}|${counter}`);
    for (const byte of digest) collected.push(byte);
    counter += 1;
  }
  const slice = collected.slice(0, byteLen);
  let hex = "";
  for (const b of slice) hex += b.toString(16).padStart(2, "0");
  let m = BigInt("0x" + hex) % n;
  if (m <= 1n) m += 2n;
  while (gcd(m, n) !== 1n) m = (m + 1n) % n;
  return m;
}

async function fiatShamirChallenge(parts, bits = 128) {
  const joined = parts.map((p) => p.toString()).join("|") + "|";
  const digest = await sha256Bytes(joined);
  let hex = "";
  for (const b of digest) hex += b.toString(16).padStart(2, "0");
  const val = BigInt("0x" + hex);
  return val & ((1n << BigInt(bits)) - 1n);
}

// --- Chaum Blind Signature Client ---

async function clientBlindToken(blindPub, token) {
  const n = BigInt(blindPub.n);
  const e = BigInt(blindPub.e);
  const m = await hashTokenToGroup(token, n);
  let r;
  while (true) {
    r = randomCoprime(n);
    if (r > 1n) break;
  }
  const blinded = (m * modPow(r, e, n)) % n;
  return {
    token,
    blindedMessage: blinded.toString(),
    blindingFactor: r.toString(),
  };
}

function clientUnblindSignature(blindPub, blindSignatureStr, blindingFactorStr) {
  const n = BigInt(blindPub.n);
  const sPrime = BigInt(blindSignatureStr);
  const r = BigInt(blindingFactorStr);
  const rInv = modInv(r, n);
  return ((sPrime * rInv) % n).toString();
}

// --- Client-Side Paillier Encryption + ZKPs ---

async function proveBinaryChoice(n, g, n2, c, m, r) {
  const gInv = modInv(g, n2);
  const u = [c % n2, (c * gInv) % n2];
  const sim = 1 - m;

  const eSim = randomBigIntBits(128);
  const zSim = randomCoprime(n);
  const uSimInv = modInv(u[sim], n2);
  const aSim = (modPow(zSim, n, n2) * modPow(uSimInv, eSim, n2)) % n2;

  const w = randomCoprime(n);
  const aReal = modPow(w, n, n2);

  const a = [0n, 0n];
  a[sim] = aSim;
  a[m] = aReal;

  const challenge = await fiatShamirChallenge([n, g, c, a[0], a[1]], 128);
  const eReal = modNorm(challenge - eSim, MOD_2_128);
  const zReal = (w * modPow(r, eReal, n)) % n;

  const eArr = [0n, 0n];
  const zArr = [0n, 0n];
  eArr[sim] = eSim;
  eArr[m] = eReal;
  zArr[sim] = zSim;
  zArr[m] = zReal;

  return {
    a0: a[0].toString(),
    a1: a[1].toString(),
    e0: eArr[0].toString(),
    e1: eArr[1].toString(),
    z0: zArr[0].toString(),
    z1: zArr[1].toString(),
  };
}

async function proveSumOne(n, g, n2, ciphertexts, rs) {
  let cTotal = 1n;
  for (const c of ciphertexts) cTotal = (cTotal * c) % n2;

  let rProd = 1n;
  for (const r of rs) rProd = (rProd * r) % n;

  const w = randomCoprime(n);
  const a = modPow(w, n, n2);
  const e = await fiatShamirChallenge([n, g, cTotal, a], 128);
  const z = (w * modPow(rProd, e, n)) % n;
  return { a: a.toString(), e: e.toString(), z: z.toString() };
}

async function clientEncryptBallot(paillierPub, numCandidates, selectedIndex) {
  const n = BigInt(paillierPub.n);
  const g = BigInt(paillierPub.g);
  const n2 = n * n;

  const ciphertexts = [];
  const rs = [];
  const binaryProofs = [];

  for (let i = 0; i < numCandidates; i++) {
    const bit = i === selectedIndex ? 1 : 0;
    const r = randomCoprime(n);
    const c = (modPow(g, BigInt(bit), n2) * modPow(r, n, n2)) % n2;
    ciphertexts.push(c);
    rs.push(r);
    binaryProofs.push(await proveBinaryChoice(n, g, n2, c, bit, r));
  }

  const sumProof = await proveSumOne(n, g, n2, ciphertexts, rs);
  return {
    ciphertexts: ciphertexts.map((c) => c.toString()),
    binary_proofs: binaryProofs,
    sum_proof: sumProof,
  };
}

window.OVSCrypto = {
  randomHexToken,
  clientBlindToken,
  clientUnblindSignature,
  clientEncryptBallot,
};
