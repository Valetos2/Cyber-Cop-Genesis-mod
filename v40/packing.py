"""Codec for the word-stream reader already present in both 39t06 games."""
from collections import defaultdict, deque
from struct import pack, unpack, iter_unpack

def unpack_stream(data):
    src = iter(x for x, in iter_unpack('>H',data))
    out = []
    for op in src:
        if not op:
            break
        if op < 0x4000:
            out.extend(next(src) for _ in range(op))
        elif op < 0x8000:
            start = next(src)
            step = -1 if op & 0x2000 else 1
            out.extend((start+i*step) & 65535 for i in range((op&8191)+1))
        else:
            offset = (next(src)-65536)//2
            assert -16384 <= offset < 0
            for _ in range((op & 32767)+1):
                out.append(out[offset])
    return pack('>%dH'%len(out), *out)

def compress(data):
    words = unpack('>%dH'%(len(data)//2),data)
    n = len(words)
    index = defaultdict(lambda:deque(maxlen=50))
    codes, literal = [], []
    def flush():
        if literal:
            codes.append(len(literal))
            codes.extend(literal)
            literal.clear()
    i = 0
    while i < n:
        run = 1
        limit = min(8192,n-i)
        if limit>2:
            slope = words[i+1]-words[i]
            if abs(slope)==1:
                count=2
                while count<limit and words[i+count]==words[i]+count*slope:
                    count+=1
                if count>2:
                    run,op,arg=count,0x4000 if slope==1 else 0x6000,words[i]
            for j in reversed(index[words[i:i+2]]):
                if i-j>16384 or run==limit:break
                if words[i+run]!=words[j+run]:continue
                count=2
                while count<limit and words[i+count]==words[j+count]:count+=1
                if count>max(2,run):
                    run,op,arg=count,0x8000,2*(j-i)&65535
        if run>1:
            flush()
            codes.extend((op+run-1,arg))
        else:
            literal.append(words[i])
            if len(literal)==0x3fff:flush()
        for j in range(i,i+run):
            index[words[j:j+2]].append(j)
        i+=run
    flush()
    codes.append(0)
    out=pack('>%dH'%len(codes),*codes)
    assert unpack_stream(out)==data
    return out
