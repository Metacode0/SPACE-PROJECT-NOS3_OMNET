"""Check the packet codec exported by the actual self-test shared object before boot."""
import ctypes
import hashlib
import json
import os
from pathlib import Path
import sys


def check(out):
    binary = out/"st_check.so"
    lib = ctypes.CDLL(str(binary), mode=os.RTLD_LAZY | os.RTLD_LOCAL)
    reply = lib.SelftestMakeReply
    reply.argtypes = [ctypes.c_char_p, ctypes.c_size_t, ctypes.c_void_p]
    reply.restype = ctypes.c_int
    token = bytes(range(16))
    results = []
    for name, data, expected in (("valid", b"STQ1"+token, b"STR1"+token),
                                 ("short", b"STQ1", None), ("wrong_type", b"OTHER"+token[1:], None)):
        dst = ctypes.create_string_buffer(20)
        produced = reply(data,len(data),dst)
        actual = dst.raw if produced else None
        results.append(dict(case=name, passed=actual==expected, produced=bool(produced)))
    report = dict(module_sha256=hashlib.sha256(binary.read_bytes()).hexdigest(), checks=results)
    (out/"selftest-dt.json").write_text(json.dumps(report,indent=2)+"\n")
    if not all(r["passed"] for r in results):
        raise ValueError("self-test message codec failed DT")


if __name__ == "__main__":
    check(Path(sys.argv[1]).resolve())
