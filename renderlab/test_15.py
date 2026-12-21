from verify_ui import draw,machine
from pathlib import Path
import sys
import numpy as np
def slider(before,after):
    a,b=machine(before),machine(after)
    def frame(u,mouse,sel=15,state=0):
        u.mem_write(0xffff0f18,bytes([state]))
        return np.frombuffer(draw(u,0,sel,mouse),np.uint8).reshape(24,128,4)
    for state in (0,255):
        orig=frame(a,0,state=state)
        for mouse in (1,2):
            smeared=frame(a,mouse,state=state)
            fixed=frame(b,mouse,state=state)
            print('slider',state,mouse,'differences before/after',np.sum(smeared[:21]!=orig[:21]),np.sum(fixed[:21]!=orig[:21]))
            assert np.array_equal(fixed[:21],orig[:21])
        assert not np.array_equal(frame(b,2,10)[:21,112:],frame(b,1,14)[:21,112:])
    print('both states, with and without mouse; actual slider still present')
if __name__=='__main__':slider(*sys.argv[1:3])
