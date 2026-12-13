"""Probe local accelerators without importing a runtime or spawning commands."""
import ctypes as C
from dataclasses import dataclass
import platform
import sys
from uuid import UUID


@dataclass(frozen=True)
class Device:
    kind: str
    index: int
    name: str
    driver: str
    memory: int  # MiB


_MIB = 1024 * 1024
_PROBE_ERRORS = (OSError, AttributeError, ValueError, C.ArgumentError)


def _system_dll(name):
    # Only load installed Windows components, never a DLL next to a media file.
    return C.WinDLL(name, winmode=0x800)  # LOAD_LIBRARY_SEARCH_SYSTEM32


def _cuda(lib):
    version, count = C.c_int(), C.c_int()
    if lib.cuInit(0) or lib.cuDriverGetVersion(C.byref(version)):
        return None
    if version.value < 12000 or lib.cuDeviceGetCount(C.byref(count)):
        return None
    driver = f'{version.value // 1000}.{version.value % 1000 // 10}'
    best = None
    for index in range(count.value):
        dev, major, minor = C.c_int(), C.c_int(), C.c_int()
        if lib.cuDeviceGet(C.byref(dev), index):
            continue
        if lib.cuDeviceComputeCapability(C.byref(major), C.byref(minor), dev):
            continue
        sm = 10 * major.value + minor.value
        if sm < 50:  # CUDA 12 dropped Kepler.
            continue
        kind = 'cuda13' if version.value >= 13000 and sm >= 75 else 'cuda12'
        name, size = C.create_string_buffer(256), C.c_size_t()
        if lib.cuDeviceGetName(name, len(name), dev) or lib.cuDeviceTotalMem_v2(C.byref(size), dev):
            continue
        # Prefer enough memory for speech models, then the newer architecture.
        score = (size.value, sm)
        if best is None or score > best[0]:
            best = score, Device(kind, index, name.value.decode('utf-8', 'replace'),
                                 driver, size.value // _MIB)
    return best[1] if best else None


class _AdapterDesc(C.Structure):
    # DXGI_ADAPTER_DESC1. SIZE_T is pointer-sized, including on 64-bit Windows.
    _fields_ = [('name', C.c_wchar * 128), ('vendor', C.c_uint32),
                ('device', C.c_uint32), ('subsystem', C.c_uint32), ('revision', C.c_uint32),
                ('vram', C.c_size_t), ('system', C.c_size_t), ('shared', C.c_size_t),
                ('luid', C.c_uint32 * 2), ('flags', C.c_uint32)]


def _iid(value):
    return (C.c_ubyte * 16).from_buffer_copy(UUID(value).bytes_le)


def _method(obj, slot, *args):
    table = C.cast(obj, C.POINTER(C.POINTER(C.c_void_p)))[0]
    return C.WINFUNCTYPE(C.c_int32, C.c_void_p, *args)(table[slot])


def _dml(dxgi, d3d12):
    factory_id = _iid('770aae78-f26f-4dba-a829-253c83d1b387')  # IDXGIFactory1
    device_id = _iid('189819f1-1db6-4b57-be54-1821339b85f7')   # ID3D12Device
    dxgi_device = _iid('54ec77fa-1377-44e6-8c32-88fd5f44c84c')
    factory = C.c_void_p()
    if dxgi.CreateDXGIFactory1(factory_id, C.byref(factory)) < 0 or not factory:
        return None
    best = None
    try:
        enum = _method(factory, 12, C.c_uint32, C.POINTER(C.c_void_p))  # EnumAdapters1
        index = 0
        while True:
            adapter = C.c_void_p()
            if enum(factory, index, C.byref(adapter)) < 0 or not adapter:
                break
            # DirectML indexes the original enumeration, including skipped cards.
            ordinal = index
            index += 1
            try:
                desc = _AdapterDesc()
                if _method(adapter, 10, C.POINTER(_AdapterDesc))(adapter, C.byref(desc)) < 0:
                    continue
                if desc.flags & 2 or desc.vendor not in (0x1002, 0x1022, 0x8086, 0x10de):
                    continue
                # A NULL output only tests D3D12 support. S_FALSE is success.
                if d3d12.D3D12CreateDevice(adapter, 0xb000, device_id, None) < 0:
                    continue
                raw = C.c_uint64()
                check = _method(adapter, 9, C.c_void_p, C.POINTER(C.c_uint64))
                driver = ''
                if check(adapter, dxgi_device, C.byref(raw)) >= 0:
                    driver = '.'.join(str((raw.value >> shift) & 65535) for shift in (48, 32, 16, 0))
                candidate = Device('dml', ordinal, desc.name, driver, desc.vram // _MIB)
                if best is None or candidate.memory > best.memory:
                    best = candidate
            finally:
                _method(adapter, 2)(adapter)  # IUnknown::Release
    finally:
        _method(factory, 2)(factory)
    return best


def _coreml():
    if platform.machine().lower() != 'arm64':
        return None
    sysctl = C.CDLL(None).sysctlbyname

    def read(key, output):
        size = C.c_size_t(C.sizeof(output))
        if sysctl(key, C.byref(output), C.byref(size), None, C.c_size_t(0)):
            return None
        return output.value

    name = read(b'machdep.cpu.brand_string', C.create_string_buffer(256)) or b'Apple Silicon'
    version = read(b'kern.osproductversion', C.create_string_buffer(64)) or b''
    memory = read(b'hw.memsize', C.c_uint64()) or 0
    return Device('coreml', 0, name.decode('utf-8', 'replace'), version.decode(), memory // _MIB)


def detect() -> Device | None:
    """Prefer a compatible NVIDIA driver, then the native platform provider."""
    if sys.platform in ('win32', 'linux'):
        try:
            lib = _system_dll('nvcuda.dll') if sys.platform == 'win32' else C.CDLL('libcuda.so.1')
            device = _cuda(lib)
            if device is not None:
                return device
        except _PROBE_ERRORS:
            pass
    try:
        if sys.platform == 'win32':
            return _dml(_system_dll('dxgi.dll'), _system_dll('d3d12.dll'))
        if sys.platform == 'darwin':
            return _coreml()
    except _PROBE_ERRORS:
        pass
    return None
