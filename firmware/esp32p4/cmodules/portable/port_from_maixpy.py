#!/usr/bin/env python3
"""Writes the MicroPython bindings for secp256k1, hashlib, hmac, qrcode,
shannon, base32 and base43 in the form current MicroPython needs, from the
copies Krux's MaixPy builds for K210 boards (MicroPython 1.11).

Only the binding files are rewritten. The libraries under them, bitcoin-core
secp256k1, uhashlib's crypto folder and qrcodegen, are compiled straight
from the MaixPy submodule, and so is uUR, whose binding already builds on
both MicroPythons. Every change made here is mechanical, a renamed call or a
type declared the new way, so both families of boards keep the same code. The
one exception is two faults of qrcode.c, see port().

Run it again after the MaixPy pin moves:
    python3 firmware/esp32p4/cmodules/portable/port_from_maixpy.py
"""
import os
import re
import subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
MAIXPY = os.path.normpath(os.path.join(HERE, "..", "..", "..", "MaixPy"))
SRC = os.path.join(MAIXPY, "components", "micropython", "port", "src")

FILES = [
    ("secp256k1/libsecp256k1.c", "secp256k1/libsecp256k1.c"),
    ("secp256k1/ext_callbacks.c", "secp256k1/ext_callbacks.c"),
    ("uhashlib/hashlib.c", "uhashlib/hashlib.c"),
    ("uhashlib/uhmac.c", "uhashlib/uhmac.c"),
    ("qrcode/qrcode.c", "qrcode/qrcode.c"),
    ("shannon/shannon.c", "shannon/shannon.c"),
    ("base32/base32.c", "base32/base32.c"),
    ("base43/base43.c", "base43/base43.c"),
]

TYPE = re.compile(
    r"static const mp_obj_type_t (\w+) = \{\s*"
    r"\{ &mp_type_type \},\s*"
    r"\.name = (\w+),\s*"
    r"\.make_new = (\w+),\s*"
    r"\.locals_dict = \(void\*\)&(\w+),\s*"
    r"\};"
)


def port(text):
    text = re.sub(r"\bSTATIC\b", "static", text)
    text = re.sub(
        r"mp_obj_new_str_from_vstr\(&mp_type_bytes, ", "mp_obj_new_bytes_from_vstr(", text
    )
    # a str from a vstr no longer names its type
    text = text.replace("mp_obj_new_str_from_vstr(&mp_type_str, ", "mp_obj_new_str_from_vstr(")
    # OSError takes an error number, 1.11 let a text through
    if 'mp_raise_OSError("Not enough memory");' in text:
        text = text.replace(
            'mp_raise_OSError("Not enough memory");', "mp_raise_OSError(MP_ENOMEM);"
        )
        text = text.replace(
            '#include "py/runtime.h"\n', '#include "py/runtime.h"\n#include "py/mperrno.h"\n', 1
        )
    # shannon.c brings its own log2 and leans on headers MaixPy pulled in.
    # The C library here has a log2 too, so the module's own gets a name of
    # its own and the result stays the one the K210 boards compute.
    if "double log2(double n) {" in text:
        text = text.replace("double log2(double n) {", "static double shannon_log2(double n) {")
        text = text.replace("* log2(probability)", "* shannon_log2(probability)")
        text = text.replace(
            '#include "py/obj.h"\n',
            '#include <math.h>\n#include <stdlib.h>\n#include <string.h>\n#include "py/obj.h"\n',
            1,
        )
    # qrcode.c copies its input into a buffer on the stack. More than that
    # buffer holds can never be a QR code, and the last byte of the code was
    # left out of what it returns.
    copy = "    memcpy(tempBuffer, bufinfo.buf, bufinfo.len);\n"
    if copy in text:
        text = text.replace(
            copy,
            "    if (bufinfo.len > sizeof(tempBuffer)) {\n"
            '        mp_raise_ValueError("Failed to encode");\n'
            "    }\n" + copy,
        )
        text = text.replace("i < bufsize - 1; ++i", "i < bufsize; ++i")
    # the field that holds the variable part is named now
    text = re.sub(r"m_new_obj_var\((\w+), char, ", r"m_new_obj_var(\1, state, char, ", text)
    # error texts are compressed, so a plain literal needs the wrapper
    text = re.sub(
        r'(mp_raise_ValueError)\(("[^"]*")\)', r"\1(MP_ERROR_TEXT(\2))", text
    )
    # texts that only exist at run time go through the format call
    text = text.replace(
        "mp_raise_ValueError(str);",
        'mp_raise_msg_varg(&mp_type_ValueError, MP_ERROR_TEXT("%s"), str);',
    )
    text = text.replace(
        "mp_raise_msg(&mp_type_RuntimeError, str);",
        'mp_raise_msg_varg(&mp_type_RuntimeError, MP_ERROR_TEXT("%s"), str);',
    )
    text, _ = TYPE.subn(
        r"static MP_DEFINE_CONST_OBJ_TYPE(\n    \1,\n    \2,\n    MP_TYPE_FLAG_NONE,\n"
        r"    make_new, \3,\n    locals_dict, &\4\n    );",
        text,
    )
    # the third argument, the build switch, is gone
    text = re.sub(r"(MP_REGISTER_MODULE\(\w+, \w+), \w+\);", r"\1);", text)
    return text


def main():
    commit = subprocess.check_output(
        ["git", "-C", MAIXPY, "rev-parse", "HEAD"], text=True
    ).strip()
    for src, dst in FILES:
        with open(os.path.join(SRC, src)) as f:
            text = port(f.read())
        for old in ("STATIC", "mp_obj_new_str_from_vstr(&mp_type", "{ &mp_type_type }", "log2(n)"):
            assert old not in text, (src, old)
        head = (
            "// Written by port_from_maixpy.py from\n"
            "// components/micropython/port/src/%s\n"
            "// of selfcustody/MaixPy at %s. Do not edit by hand.\n\n" % (src, commit)
        )
        out = os.path.join(HERE, dst)
        os.makedirs(os.path.dirname(out), exist_ok=True)
        with open(out, "w") as f:
            f.write(head + text)
        print("wrote", os.path.relpath(out, HERE))


if __name__ == "__main__":
    main()
