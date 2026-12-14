"""KiCad 10 에 들어 있는 ngspice.dll 을 ctypes 로 돌리는 최소 래퍼"""
import ctypes, os, numpy as np
BIN = r'C:\Program Files\KiCad\10.0\bin'
os.add_dll_directory(BIN)
os.environ.setdefault('SPICE_LIB_DIR', r'C:\Program Files\KiCad\10.0\share\ngspice')
_dll = ctypes.CDLL(os.path.join(BIN, 'ngspice.dll'))
LOG = []
SendChar = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_void_p)
SendStat = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_void_p)
Exit = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_int, ctypes.c_bool, ctypes.c_bool, ctypes.c_int, ctypes.c_void_p)
_cb = (SendChar(lambda s, i, p: LOG.append(s.decode(errors='replace')) or 0),
       SendStat(lambda s, i, p: 0), Exit(lambda a, b, c, i, p: 0))
_dll.ngSpice_Init(_cb[0], _cb[1], _cb[2], None, None, None, None)
_dll.ngSpice_Command.argtypes = [ctypes.c_char_p]

class VecInfo(ctypes.Structure):
    _fields_ = [('v_name', ctypes.c_char_p), ('v_type', ctypes.c_int), ('v_flags', ctypes.c_short),
                ('v_realdata', ctypes.POINTER(ctypes.c_double)), ('v_compdata', ctypes.c_void_p), ('v_length', ctypes.c_int)]
_dll.ngGet_Vec_Info.restype = ctypes.POINTER(VecInfo)
_dll.ngGet_Vec_Info.argtypes = [ctypes.c_char_p]

def cmd(c): _dll.ngSpice_Command(c.encode())

def run(netlist):
    """netlist 문자열 → 실행. 반환: 벡터 이름 → numpy"""
    LOG.clear()
    cmd('destroy all'); cmd('reset')
    lines = [l for l in netlist.strip().splitlines()]
    arr = (ctypes.c_char_p * (len(lines) + 1))(*[l.encode() for l in lines], None)
    _dll.ngSpice_Circ(arr)
    cmd('run')
    return LOG

def vec(name):
    p = _dll.ngGet_Vec_Info(name.encode())
    if not p: raise KeyError(name)
    v = p.contents
    return np.array([v.v_realdata[i] for i in range(v.v_length)])

if __name__ == '__main__':
    log = run('''* test
V1 in 0 PULSE(0 1 0 1u 1u 5u 10u)
R1 in out 1k
C1 out 0 1n
.tran 0.1u 30u
.end''')
    print(len(vec('time')), vec('v(out)').max())
