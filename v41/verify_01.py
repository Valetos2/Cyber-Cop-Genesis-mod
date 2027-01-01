"""Private PicoDrive x86 A/B harness for the 41t01 wall experiment."""
import argparse
import csv
from concurrent.futures import ThreadPoolExecutor
from itertools import groupby
import json
import os
from pathlib import Path
from struct import pack_into, unpack_from
import subprocess
from build_01 import build, digest, finish, pair, require, HERE, GATE, MD, NAME
from verify import LAB, output, pose, floor_data, suite
from test_04 import word

SLOTS = (0x4dd0,0x4e26)
# Stop at the queue subroutine. Calling $2126 falls through to the rest of
# the game tick, including one draw, before the next explicit draw in LAB.
ONE = LAB.replace("jsr 0x2126","jsr 0x3f0a00")


def gated(cart, asm):
    a = bytearray(cart)
    code = pair.assemble(asm)
    require(len(code) <= 0x200 and a[GATE:GATE+len(code)] == bytes.fromhex('511f')*(len(code)//2), 'Gate space')
    require(a[0x2106:0x2110].hex() == '4eba1a3e4a39ffff270a', 'View entry')
    a[0x2106:0x210c] = pair.jmp(GATE)
    a[GATE:GATE+len(code)] = code
    return finish(a)


def encounter(cart,n=2,hit=48):
    # Load Original G once in the normal game. Keep both active robots
    # at a controlled distance until their own damage callback runs.
    code = """
    cmpi.w #0x4741,0xfffffa20
    beq.w tick
    move.w #0x4741,0xfffffa20
    clr.w 0xfffffa22
    move.w #5,0xffff2606
    jsr 0x4832
    st 0xffff0106
    move.w #7384,0xffff441a
    move.w #9988,0xffff441e
    move.w #256,0xffff443a
    move.w #0x2000,0xffff0f0c
    move.w #0x2000,0xffff0f12
    move.w #2,0xffff0f00
    clr.w 0xffff01a8
    clr.w 0xffff01aa
    move.w #70,0xffff01c0
    clr.b 0xffff0f16
    clr.b 0xffff0108
    clr.b 0xffff0f18
tick:
    addq.w #1,0xfffffa22
    movem.l d0-d7/a0-a6,-(sp)
"""
    for j,k in enumerate(SLOTS[:n]):
        code += f"""
    lea 0xffff{k:04x},a1
    cmpi.w #0x8006,2(a1)
    bne.w skip{j}
    move.w #8136,8(a1)
    move.w #{10008+((-124,124)[j] if n==2 else 0)},12(a1)
    cmpi.w #{hit},0xfffffa22
    bne.w skip{j}
    move.w #0x7fff,d4
    movea.l 74(a1),a0
    jsr (a0)
skip{j}:
"""
    return gated(cart, code + """
    movem.l (sp)+,d0-d7/a0-a6
    jsr 0x3b46
    tst.b 0xffff270a
    jmp 0x2110
""")


FIELDS = dict(world=0xf04,floor=0x2606,view=0x26ba,lang=0x8a0,lab=0xfa22,x=0x441a,z=0x441e,
              angle=0x443a,heading=0x260c,cx=0x2622,cy=0x2624,cz=0x2626,step=0x221a,
              pitch=0x1a8,range=0xf0c,pMiss=0xfa30,pHit=0xfa32,wMiss=0xfa34,wHit=0xfa36)
for j,k in enumerate(SLOTS):
    for name,p in [('kind',2),('x',8),('z',12),('stage',50),('art',32),('ai',60)]:
        FIELDS[name+str(j)] = k+p

def compile_probe(out):
    start = (HERE.parent/'corridor/Probe.cs').read_text('utf-8').split(' // Long run:')[0]
    sub = (HERE/'ProbeGame.cs').read_text('utf-8')
    main = start + sub.split('   int camp=int.Parse')[0] + """
   Step(40);Step(10,136);Step(810);Press(3,125);
   Press(0,100);Press(0,200);
   if(args[4]=="batch")Batch(args[5]);
   else{
     using(var f=new StreamWriter("log.csv")){
       f.WriteLine("video,@fields");
       int last=-1;
       foreach(string row in File.ReadAllLines(args[5])){
         if(row.Length==0)continue;
         string[] s=row.Split(' ');
         if(s[0]=="snap"){Save(current);File.WriteAllBytes(s[1]+".ram",ReadRam());continue;}
         for(int i=0;i<int.Parse(s[0]);i++){
           Step(1,int.Parse(s[1]));
           f.WriteLine(String.Join(",",current,@values));
           int tick=Word(0xf04);
           if(args[4]=="fight" && tick!=last){
             int t=Word(0xfa22);
             if(t==24 || (t>=46 && t<=54)){
               File.WriteAllBytes("tick"+t+".bin",ReadRam());
               Save(current);
             }
           }
           last=tick;
         }
       }
     }
   }
""" + sub[sub.index('   // PicoDrive undoes'):]
    main = main.replace('@fields',','.join(FIELDS)).replace('@values',','.join(f'Word(0x{v:x})' for v in FIELDS.values()))
    src,exe = out/'Probe.cs',out/'Lab.exe'
    src.write_text(main,encoding='utf-8')
    compiler = Path(os.environ['WINDIR'])/'Microsoft.NET/Framework/v4.0.30319/csc.exe'
    subprocess.run([compiler,'/nologo','/platform:x86','/out:'+str(exe),src],check=True)
    return exe


def launch(exe,folder,cart,mode,region='US',drc='disabled'):
    name = 'game.32x' if cart[0x100:0x110].startswith(b'SEGA 32X') else 'game.bin'
    (folder/name).write_bytes(cart)
    subprocess.run([exe,name,region,drc,'0',mode,'input'],cwd=folder,check=True,timeout=420)


def play(exe,where,cart,script='1060 0',mode='fight',**kw):
    where.mkdir()
    (where/'input').write_text(script,'ascii')
    launch(exe,where,cart,mode,**kw)
    with (where/'log.csv').open() as f:
        return [{k:int(v) for k,v in row.items()} for row in csv.DictReader(f)]
