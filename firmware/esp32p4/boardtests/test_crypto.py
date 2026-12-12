# Runs on the board. Checks the C modules embit and Krux sign with:
# hashlib, hmac and secp256k1, against known answers.
#
# The mnemonic, fingerprint, xpub, hash and signature are the ones Krux's
# own host test uses (tests/test_key.py, test_sign).
from binascii import hexlify, unhexlify

import hashlib
import hmac
import secp256k1


def check(name, got, want):
    if isinstance(got, (bytes, bytearray)):
        got = hexlify(got).decode()
    if got != want:
        raise AssertionError("%s: got %s, want %s" % (name, got, want))
    print("ok", name)


# hashlib, one shot and in pieces
check("sha1", hashlib.sha1(b"abc").digest(), "a9993e364706816aba3e25717850c26c9cd0d89d")
check(
    "sha256",
    hashlib.sha256(b"abc").digest(),
    "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad",
)
h = hashlib.sha256()
h.update(b"a")
h.update(b"bc")
check(
    "sha256 update",
    h.digest(),
    "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad",
)
check(
    "sha512",
    hashlib.sha512(b"abc").digest(),
    "ddaf35a193617abacc417349ae20413112e6fa4e89a97ea20a9eeee64b55d39a"
    "2192992a274fc1a836ba3c23a3feebbd454d4423643ce80e2a9ac94fa54ca49f",
)
check(
    "ripemd160",
    hashlib.ripemd160(b"abc").digest(),
    "8eb208f7e05d987a9b044a8e98c6b087f15a0bfc",
)
check(
    "new ripemd160",
    hashlib.new("ripemd160", b"abc").digest(),
    "8eb208f7e05d987a9b044a8e98c6b087f15a0bfc",
)
check(
    "pbkdf2_hmac sha256",
    hashlib.pbkdf2_hmac("sha256", b"password", b"salt", 2, 32),
    "ae4d0c95af6b46d32d0adff928f06dd02a303f8ef3c251dfd6e2d85a95474c43",
)

# hmac, the way embit calls it
msg = b"The quick brown fox jumps over the lazy dog"
check(
    "hmac sha256",
    hmac.new(b"key", msg, digestmod="sha256").digest(),
    "f7bc83f430538424b13298e6aa6fb143ef4d59a14946175997479dbc2d1a3cd8",
)
check(
    "hmac sha512",
    hmac.new(b"key", msg, digestmod="sha512").digest(),
    "b42af09057bac1e2d41708e48a902e09b5ff7f12ab428a4fe86653c73dd248fb"
    "82f948a549f7b791a5b41915ee4d1ec3935357e4e2317250d0372afa2ebeeb3a",
)

# embit on top: 12 seed words to master key, fingerprint, account key
from embit import bip32, bip39, ec
from embit.networks import NETWORKS

MNEMONIC = "olympic term tissue route sense program under choose bean emerge velvet absurd"
XPUB = (
    "tpubDCDuqu5HtBX2aD7wxvnHcj1DgFN1UVgzLkA1Ms4Va4P7TpJ3jDknkPLwWT2Sqr"
    "KXNNAtJBCPcbJ8Tcpm6nLxgFapCZyhKgqwcEGv1BVpD7s"
)
HASH = unhexlify("1af9487b14714080ce5556b4455fd06c4e0a5f719d8c0ea2b5a884e5ebfc6de7")
SIG = (
    "3044022050655d5880d719680a445bc4dbf31971869a37cc30d874480d740ee82407f431"
    "02202352f1e779e2de5a63dd90dc210db6ff80544ec0cf7410e8ffda1d2d4f002740"
)

net = NETWORKS["test"]
root = bip32.HDKey.from_seed(bip39.mnemonic_to_seed(MNEMONIC), version=net["xprv"])
check("fingerprint", root.child(0).fingerprint, "55f8fc5d")
account = root.derive("m/84h/1h/0h")
check("xpub", account.to_public().to_base58(net["xpub"]), XPUB)

# ECDSA, the call Krux's Key.sign makes
sig = account.sign(HASH)
check("ecdsa signature", sig.serialize(), SIG)
if not account.to_public().key.verify(sig, HASH):
    raise AssertionError("ecdsa verify")
print("ok ecdsa verify")

# the recoverable form Krux's Key.sign_at uses for signed messages
rec = secp256k1.ecdsa_sign_recoverable(HASH, account.key._secret)
if len(rec) != 65 or rec[64] > 3:
    raise AssertionError("recoverable signature shape")
rec_sig = ec.Signature(rec[:64])
if len(secp256k1.ecdsa_signature_serialize_compact(rec_sig._sig)) != 64:
    raise AssertionError("compact signature length")
if not account.to_public().key.verify(rec_sig, HASH):
    raise AssertionError("recoverable signature verify")
print("ok recoverable signature")

# Schnorr, sign and verify
ssig = account.key.schnorr_sign(HASH)
if not account.key.schnorr_verify(ssig, HASH):
    raise AssertionError("schnorr verify")
print("ok schnorr sign and verify")

# a tampered hash must not verify
bad = bytes([HASH[0] ^ 1]) + HASH[1:]
if account.to_public().key.verify(sig, bad):
    raise AssertionError("ecdsa verified a different hash")
if account.key.schnorr_verify(ssig, bad):
    raise AssertionError("schnorr verified a different hash")
print("ok tampered hash refused")

print("PASS")
