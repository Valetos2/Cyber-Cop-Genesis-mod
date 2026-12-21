from probe import Replay
import struct
def bands(rom,snapshot):
    s=Replay(rom,snapshot)
    s.u.mem_write(0xffff0000,s.ram)
    for eye in [0,64,160,196,220,256,320,448,512]:
        for tilt in range(-120,121):
            s.write(0x2624,eye)
            s.write(0x1a8,tilt)
            s.write(0x23b0,-1)
            s.u.mem_write(0xffff2d3c,bytes([0xa5])*520)
            s.run(0x4ae8)
            strip=struct.unpack('>130I',s.u.mem_read(0xffff2d3c,520))
            assert strip[0]==strip[-1]==0xa5a5a5a5
            edges=[54-tilt-int((512-eye)/d) for d in (12,16,20,24,28)]
            edges+=[54-tilt+int(eye/d) for d in (28,24,20,16,12)]
            ramp=[0x11,0x12,0x22,0x23,0x33,0x44,0x55,0x56,0x66,0x67,0x77]
            for i,v in enumerate(strip[1:-1]):
                b=ramp[sum(i>=j for j in edges)]
                if i%2:b=((b<<4)|(b>>4))&255
                assert v==b*0x01010101,(eye,tilt,i,hex(v),hex(b))
    print('2169 strips OK; guards intact')
if __name__=='__main__':
    import sys
    bands(*sys.argv[1:])
