"""Private high-fidelity decoder. Input and output use local, anonymous pipes."""
from pathlib import Path
import io
import os
import site
import struct
import sys


def session(ort,model,kind,index,limit):
    opts=ort.SessionOptions()
    opts.intra_op_num_threads=min(3,os.cpu_count() or 2)
    opts.inter_op_num_threads=1
    opts.enable_cpu_mem_arena=False
    opts.log_severity_level=3
    if kind.startswith('cuda'):
        name='CUDAExecutionProvider'
        settings={'device_id':index,'gpu_mem_limit':limit*1024**2,
                  'arena_extend_strategy':'kSameAsRequested','cudnn_conv_algo_search':'HEURISTIC',
                  'cudnn_conv_use_max_workspace':'0','do_copy_in_default_stream':'1','use_tf32':'0'}
    elif kind=='dml':
        name='DmlExecutionProvider'
        opts.enable_mem_pattern=False
        opts.execution_mode=ort.ExecutionMode.ORT_SEQUENTIAL
        settings={'device_id':index}
    elif kind=='coreml':
        name='CoreMLExecutionProvider'
        settings={'MLComputeUnits':'CPUAndGPU','ModelFormat':'MLProgram',
                  'RequireStaticInputShapes':'0'}
    else:raise ValueError('Unknown accelerator')
    if name not in ort.get_available_providers():
        raise RuntimeError('No driver for this backend')
    decoder=ort.InferenceSession(str(model),sess_options=opts,
                                providers=[(name,settings),'CPUExecutionProvider'])
    decoder.disable_fallback()
    if decoder.get_providers()[0]!=name:
        raise RuntimeError('Runtime reverted to CPU')
    return decoder


def main():
    root,model,kind,index,limit=sys.argv[1:]
    source,sink=sys.stdin.buffer,sys.stdout.buffer
    # Keep diagnostic prints from the runtime out of the binary pipe.
    sys.stdout=sys.stderr
    # Use only the selected wheel set. The main process always keeps CPU ORT.
    site.addsitedir(root)
    if os.name=='nt' and kind.startswith('cuda'):
        bins=sorted({f.parent for f in (Path(root)/'nvidia').rglob('*.dll')})
        handles=[os.add_dll_directory(str(d)) for d in bins]
        os.environ['PATH']=os.pathsep.join(map(str,bins))+os.pathsep+os.environ.get('PATH','')
    import numpy as np
    import onnxruntime as ort
    if kind.startswith('cuda'):ort.preload_dlls(directory='')
    decoder=session(ort,model,kind,int(index),int(limit))
    while True:
        header=source.read(4)
        if not header:return
        size,=struct.unpack('<I',header)
        if not 0<size<=8*1024**2:raise ValueError('Invalid input length')
        with np.load(io.BytesIO(source.read(size)),allow_pickle=False) as arrays:
            samples=decoder.run(None,dict(arrays))[0].reshape(-1)
        raw=np.ascontiguousarray(samples,dtype='<f4').tobytes()
        sink.write(struct.pack('<I',len(raw)))
        sink.write(raw)
        sink.flush()


if __name__=='__main__':main()
