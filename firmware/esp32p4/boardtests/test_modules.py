# Runs on the board. Calls every name Krux uses in the small C modules
# taken from MaixPy (base32, base43, qrcode, shannon, uUR) and in deflate,
# against known answers.
#
# The PSBT and the UR parts are the ones Krux's own host test uses
# (tests/test_qr.py). The base32 answers come from Python's base64 and the
# base43 ones from Krux's pure Python encoder.
import io

import base32
import base43
import deflate
import qrcode
import shannon
from uUR import (
    UR,
    DECODER_ERR_INVALID_CHECKSUM,
    DECODER_NO_RESULT,
    DECODER_OK,
    Types,
    URDecoder,
    UREncoder,
)


def check(name, ok, detail=""):
    if not ok:
        raise AssertionError("%s %s" % (name, detail))
    print("ok", name)


PSBT = b'psbt\xff\x01\x00q\x02\x00\x00\x00\x01\xcf<X\xc3)\x82\xae P\x88\xd9\xbdI\xeb\x9b\x02\xac\xdfM=\xaev\xa5\x16\xc6\xb3\x06\xb1]\xe3\xa1N\x00\x00\x00\x00\x00\xfd\xff\xff\xff\x02|?]\x05\x00\x00\x00\x00\x16\x00\x14/4\xaa\x1c\xf0\nS\xb0U\xa2\x91\xa0:}E\xf0\xa6\x98\x8bR\x80\x96\x98\x00\x00\x00\x00\x00\x16\x00\x14\xe6j\xfe\xff\xc3\x83\x8eq\xf0\xa2{\x07\xe3\xb0\x0e\xdej\xe8\xe1`\x00\x00\x00\x00\x00\x01\x01\x1f\x00\xe1\xf5\x05\x00\x00\x00\x00\x16\x00\x14\xd0\xc4\xa3\xef\t\xe9\x97\xb6\xe9\x9e9~Q\x8f\xe3\xe4\x1a\x11\x8c\xa1"\x06\x02\xe7\xab%7\xb5\xd4\x9e\x97\x03\t\xaa\xe0n\x9eI\xf3l\xe1\xc9\xfe\xbb\xd4N\xc8\xe0\xd1\xcc\xa0\xb4\xf9\xc3\x19\x18s\xc5\xda\nT\x00\x00\x80\x01\x00\x00\x80\x00\x00\x00\x80\x00\x00\x00\x00\x00\x00\x00\x00\x00"\x02\x03]I\xec\xcdT\xd0\t\x9eCgbw\xc7\xa6\xd4b]a\x1d\xa8\x8a]\xf4\x9b\xf9Qzw\x91\xa7w\xa5\x18s\xc5\xda\nT\x00\x00\x80\x01\x00\x00\x80\x00\x00\x00\x80\x01\x00\x00\x00\x00\x00\x00\x00\x00\x00'

B32 = [(b'hello world', 'NBSWY3DPEB3W64TMMQ', 'NBSWY3DPEB3W64TMMQ======'), (b'\x00\x00krux', 'AAAGW4TVPA', 'AAAGW4TVPA======'), (b'psbt\xff\x01\x00q\x02\x00\x00\x00\x01\xcf<X\xc3)\x82\xae P\x88\xd9\xbdI\xeb\x9b\x02\xac\xdfM=\xaev\xa5\x16\xc6\xb3\x06', 'OBZWE5H7AEAHCAQAAAAADTZ4LDBSTAVOEBIIRWN5JHVZWAVM35GT3LTWUULMNMYG', 'OBZWE5H7AEAHCAQAAAAADTZ4LDBSTAVOEBIIRWN5JHVZWAVM35GT3LTWUULMNMYG')]

B43 = [(b'hello world', '-V6IR149FGZJH+5K'), (b'krux\x00\x00', 'A4Q+ZWW98'), (b'psbt\xff\x01\x00q\x02\x00\x00\x00\x01\xcf<X\xc3)\x82\xae P\x88\xd9\xbdI\xeb\x9b\x02\xac\xdfM=\xaev\xa5\x16\xc6\xb3\x06', 'H17Z5R6H4ZRENF6-WWRT:PG$-V9Q8LZO-8VTDSIX:$TK++DM*4BX1HWSDA-')]

PACKED_ELSEWHERE = b'+(N*\xf9\xcf\xc8P\xc8\xc4\xc0\xc0\xc0x\xde&\xe2\xb0f\xd3:\x85\x80\x8e\x9b{=_\xcffZs\xdf\xd7v]\xd9R\xb1c\x9b\xd96\xc6>^\xe8\xc7\x00\x02\x7f\xff\xff\xff\xcfTc\x1f\xcb\n\xe2\x881\x88\xe8\x9b\xac\x92\xf9\xc0\x15\xbc!t\xd1\xc4\x05V\xb5\xae\x1f\x96\xcd\xe8\x0ej\x986\x83\x01*\xfd,\xeb\xdf\xff\xc3\xcd}\x85\x1f\x16U\xb3?\xde\xc0w/\xeb\xc5\xc3\x04\xb0\x1c#\xa3<\xc3\xc3\xaf0S.\x1cY\xfc\x9e\xf3\xe5\xf4m/\xe7Y\xd6\x05\xf6?~"%\xd8\xb3P\x89\x8d\xe9\xf9jU\xf3\xadW\xe6Mg\xe6\\\xf5 o\x9e\xe7\xe7\x9c\x87\'\xff\xed\xbe\xe2w\xe2\xc1\xc53\x0b\xb6\xfc<,)Q|\xf4\x16W\x08\x03C\x03#\x103@0\x04(11\xc7z\xbe9\x1br\x81s\x9eszR\xf9\xf1eW\x92b\x13eWt\xc5~\x99\xfd3\xb0\xaa|\xe2\xf2\xf2\xa5\x18\x9a\x19\xe1\xba\x01'

ZEROS_50K = b'\xed\xc11\x01\x00\x00\x00\xc2\xa0\xf5Om\x0b/\xa0\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\xe0o'

ZEROS_200K = b'\xed\xc1\x01\r\x00\x00\x00\xc2\xa0\xf7Om\x0f\x07\x14\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00O\x06'

SINGLE_UR = ['ur:crypto-psbt/hkadchjojkidjyzmadaejsaoaeaeaeadtkfnhdsrdtlfplcxgdlotarygawmndaopsurgtfsplkooncmswqdampahlvloyglaeaeaeaeaezczmzmzmaokefhhlahaeaeaeaecmaebbdleepkcewtbkgupfgooemenbftkifewtolmklugmlamtmkaeaeaeaeaecmaebbvaimzezmsrlsmnjswtoekgatvlpfbaueimvsvyhnaeaeaeaeaeadadctaevyykahaeaeaeaecmaebbtissotwsaswlmsrpwlnneskbgymyvlvecybylkoycpamaovdpydaemretynnmsaxaspkvtjtnngawfjzvysozerktyglspvtttsfnbqzytsrcfcsjksktnbkghaeaelaadaeaelaaeaeaelaaeaeaeaeaeaeaeaeaecpaoaxhlgawpsnghtiasnnfxioidktstoltyidhlhscapdlehlwkndytgyknktmeosktoncsjksktnbkghaeaelaadaeaelaaeaeaelaadaeaeaeaeaeaeaeaeaeamgrmswl']

MULTI_UR = ['ur:crypto-psbt/2-8/lpaoaycfadcycyamgrmswlhddkplkooncmswqdampahlvloyglaeaeaeaeaezczmzmzmaokefhhlahaeaeaeaecmaebbdleepktpcpnyde', 'ur:crypto-psbt/1-8/lpadaycfadcycyamgrmswlhddkhkadchjojkidjyzmadaejsaoaeaeaeadtkfnhdsrdtlfplcxgdlotarygawmndaopsurgtfswmwkinva', 'ur:crypto-psbt/3-8/lpaxaycfadcycyamgrmswlhddkcewtbkgupfgooemenbftkifewtolmklugmlamtmkaeaeaeaeaecmaebbvaimzezmsrlsmnjseylanegy', 'ur:crypto-psbt/4-8/lpaaaycfadcycyamgrmswlhddkwtoekgatvlpfbaueimvsvyhnaeaeaeaeaeadadctaevyykahaeaeaeaecmaebbtissotwsaskeisuold', 'ur:crypto-psbt/5-8/lpahaycfadcycyamgrmswlhddkwlmsrpwlnneskbgymyvlvecybylkoycpamaovdpydaemretynnmsaxaspkvtjtnngawfjzvychtbfxax', 'ur:crypto-psbt/6-8/lpamaycfadcycyamgrmswlhddksozerktyglspvtttsfnbqzytsrcfcsjksktnbkghaeaelaadaeaelaaeaeaelaaeaeaeaeaestwncstl', 'ur:crypto-psbt/7-8/lpataycfadcycyamgrmswlhddkaeaeaeaecpaoaxhlgawpsnghtiasnnfxioidktstoltyidhlhscapdlehlwkndytgyknktmevltdqzhn', 'ur:crypto-psbt/8-8/lpayaycfadcycyamgrmswlhddkosktoncsjksktnbkghaeaelaadaeaelaaeaeaelaadaeaeaeaeaeaeaeaeaeaeaeaeaeaeaefxktbtbb']

for raw, plain, padded in B32:
    check("base32 encode", base32.encode(raw, False) == plain, base32.encode(raw, False))
    check("base32 encode padded", base32.encode(raw, True) == padded)
    check("base32 decode", base32.decode(plain) == raw)
    check("base32 decode padded", base32.decode(padded) == raw)
try:
    base32.decode("A1======")
    bad = False
except ValueError:
    bad = True
check("base32 refuses a bad character", bad)

for raw, text in B43:
    check("base43 encode", base43.encode(raw, False) == text, base43.encode(raw, False))
    check("base43 decode", base43.decode(text) == raw)
# MaixPy's base43 leaves out leading zero bytes, in both directions. Krux's
# pure Python one, which the simulator uses, keeps them as "0". The board
# does what a K210 Krux does.
check("base43 leading zero bytes", base43.encode(b"\x00\x00krux", False) == "CBC0P2")
check("base43 leading zeros decode", base43.decode("00CBC0P2") == b"krux")
try:
    base43.decode("abc")
    bad = False
except ValueError:
    bad = True
check("base43 refuses a bad character", bad)

# qrcode: a 21 module code is 56 bytes, one bit a module, low bit first. The
# top left finder pattern starts with seven dark modules and a light one.
code = qrcode.encode("krux")
check("qrcode size", len(code) == (21 * 21 + 7) // 8, "%d bytes" % len(code))
check("qrcode finder pattern", code[0] == 0x7F, hex(code[0]))
check("qrcode is repeatable", qrcode.encode("krux") == code)
check("qrcode binary input", len(qrcode.encode(PSBT)) > len(code))

# shannon: bits needed for a pixel, by how often each 16 bit value shows up
check("shannon one value", shannon.entropy_img16b(b"\x12\x34" * 1000) == 0)
two = shannon.entropy_img16b(b"\x12\x34\x56\x78" * 500)
check("shannon two values", abs(two - 1.0) < 0.001, two)
four = shannon.entropy_img16b(b"\x00\x01\x00\x02\x00\x03\x00\x04" * 250)
check("shannon four values", abs(four - 2.0) < 0.001, four)

# deflate, the way kef.py writes and reads: a stream with no header and a
# 10 bit window, which is what Krux's MicroPython on the K210 boards makes
stream = io.BytesIO()
with deflate.DeflateIO(stream) as d:
    d.write(PSBT)
packed = stream.getvalue()
check("deflate made it smaller", 0 < len(packed) < len(PSBT), "%d to %d" % (len(PSBT), len(packed)))
with deflate.DeflateIO(io.BytesIO(packed)) as d:
    check("deflate round trip", d.read() == PSBT)
with deflate.DeflateIO(io.BytesIO(packed), deflate.RAW, 10) as d:
    check("deflate wrote no header, 10 bit window", d.read() == PSBT)
# the same PSBT packed on the Mac with zlib, no header, 10 bit window
with deflate.DeflateIO(io.BytesIO(PACKED_ELSEWHERE)) as d:
    check("deflate reads a stream made elsewhere", d.read() == PSBT)
# Krux's limit: one stream never unpacks to more than 100 KB
with deflate.DeflateIO(io.BytesIO(ZEROS_50K)) as d:
    check("deflate 50 KB", d.read() == bytes(50 * 1024))
try:
    with deflate.DeflateIO(io.BytesIO(ZEROS_200K)) as d:
        d.read()
    bad = False
except ValueError:
    bad = True
check("deflate refuses 200 KB", bad)

# uUR: the parts Krux's host test holds, in the order it holds them
decoder = URDecoder()
check("UR single part", decoder.receive_part(SINGLE_UR[0]) == DECODER_OK)
check("UR single part state", decoder.state == DECODER_OK)
result = decoder.result
check("UR type", result.type == "crypto-psbt", result.type)
check("UR single part payload", Types.psbt_from_cbor(result.cbor) == PSBT)

decoder = URDecoder()
for part in MULTI_UR:
    decoder.receive_part(part)
check("UR multi part state", decoder.state == DECODER_OK)
check("UR multi part payload", Types.psbt_from_cbor(decoder.result.cbor) == PSBT)

# a part that cannot be read is refused and the decoder keeps waiting,
# which is what Krux's own host test expects of this state
import uUR

check("UR bad part", URDecoder().receive_part("ur:crypto-psbt/zzzz") == uUR.DECODER_ERR_INVALID_FRAGMENT)
check("UR not a UR", URDecoder().receive_part("garbage") == uUR.DECODER_ERR_INVALID_SCHEME)

# and what this board encodes, another decoder reads back
ur = UR(Types.CRYPTO_PSBT_TYPE, Types.psbt_to_cbor(PSBT))
encoder = UREncoder(ur, 40, 0)
count = encoder.fountain_encoder.seq_len()
check("UR encoder splits", count > 1, "%d parts" % count)
decoder = URDecoder()
for _ in range(count * 3):
    decoder.receive_part(encoder.next_part())
    if decoder.state == DECODER_OK:
        break
check("UR encode then decode", decoder.state == DECODER_OK)
check("UR encode then decode payload", Types.psbt_from_cbor(decoder.result.cbor) == PSBT)

print("PASS")
