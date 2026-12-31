"""Bilingual 40t01 from the two local 39t06 releases. Python 3 and GNU m68k tools."""
import argparse, csv, hashlib, json, os, re, struct, subprocess, tempfile
from pathlib import Path
from boot import SELECTOR

HERE=Path(__file__).resolve().parent
REPO=HERE.parent
BASIS=[
 ('Cyber-Cop_v39_test06.bin','f0471734dc39a974a7e53d83ca3f97e8d65057e2c676c6cd2375f7bda5ab6325','Cyber-Cop_v40_test01.bin'),
 ('Cyber-Cop_39t06_32X_06.32x','6121f1b935da459d7f1d4bd43ca37aa6d77497a2348571fe5d52eade182ddfc4','Cyber-Cop_40t01_32X_01.32x')]
CODE=0x3eee60
def sha(data): return hashlib.sha256(data).hexdigest()
def w(b,p): return int.from_bytes(b[p:p+2],'big')
def l(b,p): return int.from_bytes(b[p:p+4],'big')
def word(i): return struct.pack('>H',i)
def ptr(i): return struct.pack('>I',i)
def checksum(data): return sum(t for t, in struct.iter_unpack('>H',data[512:])) & 65535
def readcsv(p):
    with p.open(encoding='utf-8-sig',newline='') as f:return list(csv.reader(f))[1:]
def assemble(code,base,files):
    with tempfile.TemporaryDirectory() as d:
        for name,data in files.items():(Path(d)/name).write_bytes(data)
        def run(tool,*args,src=None):
            prefix=os.environ.get('M68K_PREFIX','m68k-elf-')
            return subprocess.check_output([prefix+tool,*args],input=src,text=True,cwd=d)
        run('as','-m68000','--register-prefix-optional','-o','code.o','-',src=code)
        run('ld','-Ttext',hex(base),'-e','entry','-o','code','code.o')
        run('objcopy','-j','.text','-O','binary','code','code.bin')
        symbols={f[2]:int(f[0],16) for line in run('nm','code').splitlines() if len(f:=line.split())==3}
        return (Path(d)/'code.bin').read_bytes(),symbols

def build(source,mars,private,boot_only=False):
    assert sha(source)==BASIS[mars][1]
    r=bytearray(source)
    fontdir=private/'rus2003_v2/font'
    glyphs={row[1]:int(row[0]) for row in readcsv(fontdir/'Full75.csv')}
    data=(fontdir/'Full75.4bpp').read_bytes()
    font={ch:data[i*32:i*32+32] for ch,i in glyphs.items()}
    select=b''.join(font[ch][4:]+bytes(4) for ch in 'РУС')+bytes.fromhex(
        '00000000 0000ee00 000eee00 00eeee00 00eeee00 000eee00 0000ee00 00000000')
    assert len(select)==128 and font['E'][4:]==r[0x30716+160:0x30716+188]
    code=SELECTOR
    files={'choices.bin':select}
    info={}
    if not boot_only:
        from assets import prepare
        extra,info=prepare(source,r,private,font,files)
        code+=extra
    payload,labels=assemble(code,CODE,files)
    end=CODE+len(payload)
    assert end<=0x3f0000 and r[CODE:end]==bytes.fromhex('511e')*(len(payload)//2)
    r[CODE:end]=payload
    def patch(a,exp,repl):
        old=bytes.fromhex(exp)
        assert len(old)==len(repl) and r[a:a+len(old)]==old,(hex(a),r[a:a+len(old)].hex())
        r[a:a+len(repl)]=repl
    def hook(a,exp,dest,call=False):
        patch(a,exp,word(0x4eb9 if call else 0x4ef9)+ptr(labels[dest])+word(0x4e71)*((len(bytes.fromhex(exp))-6)//2))
    loc=0x3efe00 if mars else 0
    hook(loc+0x394,'4ef9001f1a02','entry')
    hook(0x1f1a72,'41f90025601e','choose',True)
    hook(0x1f1b00,'4eb9000053a8','memorial_pad',True)
    hook(0x1f1b1c,'4eb900001612','memorial_done',True)
    if not boot_only:
        from assets import install
        install(source,r,patch,hook,labels,mars)
    patch(0x1f98ce,b'39t06'.hex(),b'40t01')
    for pos in (0x120,0x150):
        r[pos:pos+48]=(b'Cyber-Cop 40t01 32X 01' if mars else b'Cyber-Cop 40t01').ljust(48)
    assert len(r)==0x400000 and r[0x200000:0x220000]==source[0x200000:0x220000]
    assert r[0x3f0200:]==source[0x3f0200:]
    r[398:400]=word(checksum(r))
    info.update(code_bytes=len(payload),symbols=labels,sha256=sha(r),checksum=r[398:400].hex().upper())
    return bytes(r),info

def main():
    if not __debug__:raise SystemExit('Assertions must be enabled')
    p=argparse.ArgumentParser()
    p.add_argument('workspace',type=Path)
    p.add_argument('out',type=Path)
    p.add_argument('--boot-only',action='store_true')
    a=p.parse_args()
    outputs={}
    for i,(inp,h,name) in enumerate(BASIS):
        data,info=build((a.workspace/inp).read_bytes(),i,a.workspace/'private',a.boot_only)
        print(name,info['checksum'],info['sha256'],info['code_bytes'],flush=True)
        outputs[name]=(data,info)
    a.out.mkdir(parents=True,exist_ok=True)
    for name,(data,info) in outputs.items():
        dest=a.out/name
        if dest.exists() and dest.read_bytes()!=data:raise FileExistsError(dest)
        dest.write_bytes(data)
        dest.with_suffix('.json').write_text(json.dumps(info,indent=2,ensure_ascii=False),encoding='utf-8')
if __name__=='__main__':main()
