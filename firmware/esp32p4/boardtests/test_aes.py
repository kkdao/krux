# Runs on the board. AES in the four modes Krux uses and the hash engine,
# against published answers (NIST SP 800-38A, the GCM test cases, RFC 7914)
# and against Krux's software hashlib.
import time, binascii
import ucryptolib, uhashlib_hw, hashlib
h = binascii.unhexlify
# NIST SP 800-38A, AES-128
key = h("2b7e151628aed2a6abf7158809cf4f3c")
pt = h("6bc1bee22e409f96e93d7e117393172aae2d8a571e03ac9c9eb76fac45af8e51")
def check(name, ok, note=""):
    print("ok" if ok else "FAIL", name, note)
    assert ok, name
ecb = ucryptolib.aes(key, ucryptolib.MODE_ECB)
check("ECB known answer", ecb.encrypt(pt) == h("3ad77bb40d7a3660a89ecaf32466ef97f5d3d58503b9699de785895a96fdbaaf"))
check("ECB back", ucryptolib.aes(key, ucryptolib.MODE_ECB).decrypt(ecb.encrypt(pt)) == pt)
iv = h("000102030405060708090a0b0c0d0e0f")
cbc = ucryptolib.aes(key, ucryptolib.MODE_CBC, iv)
ct = cbc.encrypt(pt)
check("CBC known answer", ct == h("7649abac8119b246cee98e9b12e9197d5086cb9b507219ee95db113a917678b2"))
check("CBC starts again each call", cbc.encrypt(pt) == ct)
check("CBC back", ucryptolib.aes(key, ucryptolib.MODE_CBC, iv).decrypt(ct) == pt)
ctr_iv = h("f0f1f2f3f4f5f6f7f8f9fafbfcfdfeff")
ctr = ucryptolib.aes(key, ucryptolib.MODE_CTR, ctr_iv)
check("CTR known answer", ctr.encrypt(pt) == h("874d6191b620e3261bef6864990db6ce9806f66b7970fdff8617187bb9fffdff"))
check("CTR odd length", ctr.encrypt(pt[:21]) == h("874d6191b620e3261bef6864990db6ce9806f66b7970fdff8617187bb9fffdff")[:21])
ctr2 = ucryptolib.aes(key, ucryptolib.MODE_CTR, nonce=ctr_iv[:12], initial_value=0xfcfdfeff)
check("CTR nonce form", ctr2.decrypt(ctr.encrypt(pt)) == pt)
ctr3 = ucryptolib.aes(key, ucryptolib.MODE_CTR, nonce=ctr_iv[:12], initial_value=7)
check("CTR nonce form, small counter", ctr3.decrypt(ucryptolib.aes(key, ucryptolib.MODE_CTR, ctr_iv[:12] + bytes([0, 0, 0, 7])).encrypt(pt)) == pt)
# GCM, NIST test case 4 without its extra data is not listed, so test case 3:
# key feffe992..., iv cafebabefacedbaddecaf888, tag 4d5c2af327cd64a62cf35abd2ba6fab4
gkey = h("feffe9928665731c6d6a8f9467308308")
giv = h("cafebabefacedbaddecaf888")
gpt = h("d9313225f88406e5a55909c5aff5269a86a7a9531534f7da2e4c303d8a318a721c3c0c95956809532fcf0e2449a6b525b16aedf5aa0de657ba637b391aafd255")
gct = h("42831ec2217774244b7221b784d0d49ce3aa212f2c02a4e035c17e2329aca12e21d514b25466931c7d8f6a5aac84aa051ba30b396a0aac973d58e091473f5985")
g = ucryptolib.aes(gkey, ucryptolib.MODE_GCM, giv)
check("GCM known answer", g.encrypt(gpt) == gct)
check("GCM tag is the first 4 bytes", g.digest() == h("4d5c2af3"), binascii.hexlify(g.digest()))
g2 = ucryptolib.aes(gkey, ucryptolib.MODE_GCM, giv)
check("GCM back", g2.decrypt(gct) == gpt)
g2.verify(h("4d5c2af3"))
try:
    g2.verify(h("4d5c2af4")); bad = False
except ValueError:
    bad = True
check("GCM refuses a wrong tag", bad)
g3 = ucryptolib.aes(gkey, ucryptolib.MODE_GCM, giv)
g3.decrypt(gct[:-1] + bytes([gct[-1] ^ 1]))
try:
    g3.verify(h("4d5c2af3")); bad = False
except ValueError:
    bad = True
check("GCM refuses changed data", bad)
k256 = bytes(range(32))
a = ucryptolib.aes(k256, ucryptolib.MODE_GCM, giv); c = a.encrypt(b"krux on p4"); t = a.digest()
b = ucryptolib.aes(k256, ucryptolib.MODE_GCM, giv); check("GCM 256 odd length", b.decrypt(c) == b"krux on p4"); b.verify(t)
buf = bytearray(32)
r = ucryptolib.aes(key, ucryptolib.MODE_ECB).encrypt(pt, buf)
check("output buffer", r is buf and bytes(buf) == h("3ad77bb40d7a3660a89ecaf32466ef97f5d3d58503b9699de785895a96fdbaaf"))
for bad_call in (lambda: ucryptolib.aes(b"short", 3), lambda: ucryptolib.aes(key, 9), lambda: ucryptolib.aes(key, 2, b"123"), lambda: ucryptolib.aes(key, 3).encrypt(b"123"), lambda: ucryptolib.aes(key, 3).digest(), lambda: ucryptolib.aes(bytes(24), 1), lambda: ucryptolib.aes(key, ucryptolib.MODE_GCM), lambda: ucryptolib.aes(key, ucryptolib.MODE_GCM, nonce=giv), lambda: ucryptolib.aes(key, ucryptolib.MODE_GCM, giv).verify(bytes(4)), lambda: ucryptolib.aes(key, ucryptolib.MODE_GCM, giv).digest()):
    try:
        bad_call(); ok = False
    except ValueError:
        ok = True
    check("bad use refused", ok)
# hashes
check("sha256", uhashlib_hw.sha256(b"abc").digest() == hashlib.sha256(b"abc").digest())
s = uhashlib_hw.sha256(); s.update(b"a" * 1000); s.update(b"b" * 77)
check("sha256 in parts", s.digest() == hashlib.sha256(b"a" * 1000 + b"b" * 77).digest())
t0 = time.ticks_ms()
hw = uhashlib_hw.pbkdf2_hmac_sha256(b"password", b"salt", 100000)
t1 = time.ticks_ms()
sw = hashlib.pbkdf2_hmac("sha256", b"password", b"salt", 100000)
t2 = time.ticks_ms()
check("pbkdf2 100000", hw == sw, "engine %d ms, software %d ms" % (time.ticks_diff(t1, t0), time.ticks_diff(t2, t1)))
check("pbkdf2 known answer", uhashlib_hw.pbkdf2_hmac_sha256(b"password", b"salt", 2) == h("ae4d0c95af6b46d32d0adff928f06dd02a303f8ef3c251dfd6e2d85a95474c43"))
check("pbkdf2 long", uhashlib_hw.pbkdf2_hmac_sha256(b"p" * 100, b"s" * 100, 3, 70) == hashlib.pbkdf2_hmac("sha256", b"p" * 100, b"s" * 100, 3, 70))
print("PASS")
