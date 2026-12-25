#Keeps a process at full speed on Windows. After a few seconds, Windows moves a program without a window in front to a
#power saving mode (EcoQoS) that made the engine about 4 times slower, so timed matches measured the wrong thing.
#The request is for one process and ends with it. No power setting of the computer is changed.
import ctypes
import os

POWER_THROTTLING = 4 #ProcessPowerThrottling
EXECUTION_SPEED = 1


class PowerThrottlingState(ctypes.Structure):
    _fields_ = [("version", ctypes.c_ulong), ("controlMask", ctypes.c_ulong), ("stateMask", ctypes.c_ulong)]


'''
Asks for full speed for this process, or for a subprocess.Popen. Returns whether Windows agreed.
Does nothing on other systems.
'''
def keep_full_speed(process=None):
    if os.name != "nt":
        return False
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.GetCurrentProcess.restype = ctypes.c_void_p
    kernel.SetProcessInformation.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_ulong]
    handle = kernel.GetCurrentProcess() if process is None else int(process._handle)
    #the mask says that this program decides about its speed, and the state 0 that it is not to be slowed down
    state = PowerThrottlingState(1, EXECUTION_SPEED, 0)
    return bool(kernel.SetProcessInformation(handle, POWER_THROTTLING, ctypes.byref(state), ctypes.sizeof(state)))
