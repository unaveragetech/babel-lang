from typing import Any

def _babel_join(*parts):
    return ''.join(str(part) for part in parts)

def MEM_NEW(size):
    return [0 for _ in range(int(size))]

def MEM_GET(buf, idx):
    return buf[int(idx)]

def MEM_SET(buf, idx, value):
    buf[int(idx)] = value
    return value

def MEM_LEN(buf):
    return len(buf)

buf = MEM_NEW(4)
MEM_SET(buf, 0, 11)
MEM_SET(buf, 1, 29)
print(_babel_join("len=", MEM_LEN(buf)))
print(_babel_join("v1=", MEM_GET(buf, 1)))
