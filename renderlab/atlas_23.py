"""Add interactive psionics to the two private Atlas 41 pages, keeping all map data."""
from pathlib import Path
import base64, json, struct, sys, zipfile

def eyes(rom):
    assert rom[0x1f98ce:0x1f98d3]==b'38t23'
    # Extract the three states of each eye. Respect VDP tile flips.
    def pixel(x,y,state):
        m=0x1fab74+288*13*state
        t=struct.unpack_from('>H',rom,m+2*(8*(y//8)+x//8))[0]
        if t & 2048:x^=7
        if t & 4096:y^=7
        n=t&2047
        if not n:return 0
        tile=n-0x491 if n<0x698 else 111+n-0x698
        assert 0<=tile<149
        value=rom[0x1f98d4+tile*32+(y%8)*4+(x%8)//2]
        return (value>>(0 if x&1 else 4))&15
    values=bytes(pixel(x,y,s) for s in range(3) for y in range(32,64) for x in range(16,48))
    assert max(values)<8
    colors=['#' + ''.join('%02x'%(((w>>b)&14)*255//14) for b in (0,4,8))
            for w in struct.unpack_from('>8H',rom,0x2870)]
    return json.dumps([base64.b64encode(values).decode(),colors])

RU=[
 ('Левитация','Удерживает высоту в воздухе. Вниз отключает левитацию.'),
 ('Лечение','Лечит повреждённые части тела. Бионические конечности пропускаются.'),
 ('Броня +1','Повышает класс брони на единицу, максимум до 4.'),
 ('Броня −1','Снижает класс брони на единицу, минимум до 0.'),
 ('Паника','Сбивает противникам направление движения и мешает атаковать. Синяя вспышка как у Stun Bomb.'),
 ('Medical +1','Повышает навык лечения на единицу, максимум до 9.'),
 ('Medical −1','Снижает навык лечения на единицу, минимум до 0.'),
 ('Eye','Бьёт по области с зелёной вспышкой. Использует пси-заряд, сохраняет предмет и энергию костюма.')]
EN=[
 ('Levitation','Holds your height in mid-air. Press Down to cancel levitation.'),
 ('Healing','Heals injured body parts. Skips bionic limbs.'),
 ('Armour +1','Raises your armour rating by one, up to 4.'),
 ('Armour −1','Lowers your armour rating by one, down to 0.'),
 ('Panic','Confuses enemy movement and impairs attacks. A blue flash matches the Stun Bomb.'),
 ('Medical +1','Raises your healing skill by one, up to 9.'),
 ('Medical −1','Lowers your healing skill by one, down to 0.'),
 ('Eye','Area attack with a green flash. Uses PSI charge and preserves the item and suit power.')]
CSS="""
#psiBtn{color:#a7f5e8;border-color:#487e81;background:#153b43}
#psionics{box-sizing:border-box;background:#101c29;color:#e6edf6;width:min(910px,96vw);max-height:92dvh;border:1px solid #477386;padding:0;border-radius:12px;line-height:1.45;overscroll-behavior:contain}
#psionics::backdrop{background:#010710d9}
#psionics button:focus-visible{outline:2px solid #ffd78d;outline-offset:2px}
#psionics h2,#psionics h3,#psionics p{margin:0}
#psionics h2{font-size:21px}
#psionics h3,#psionics strong{color:#95e6db;font-size:16px}
#psionics button{font:inherit;text-align:left}
#psionics canvas{display:block;image-rendering:pixelated;background:#000;flex:none}
.psiHead{display:flex;align-items:center;justify-content:space-between;padding:12px 18px;position:sticky;top:0;z-index:2;background:#142739;border-bottom:1px solid #37526a}
.psiHead button{padding:2px 12px}
.psiWrap{padding:18px}
.psiWrap p,.psiList span{font-size:14px;color:#c5d3e2}
.psiInput{display:flex;align-items:center;gap:18px;margin:16px 0;background:#0a131d;border:1px solid #33495b;padding:14px;border-radius:8px}
.psiInput .triad{position:relative;width:128px;height:128px;flex:none}
.psiInput canvas{width:128px;height:128px}
#psionics .triad button{position:absolute;background:transparent;border:0;padding:0;height:50%;width:50%;left:0;bottom:0}
#psionics .triad button:first-of-type{width:100%;top:0}
#psionics .triad button:last-child{left:50%}
#psionics .triad button:hover{outline:1px solid #a7f5e8;outline-offset:-1px}
#psionics .psiReset{margin-top:10px;padding:4px 10px;font-size:13px}
.psiList{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px;margin:12px 0}
#psionics .psiList button{display:flex;align-items:center;gap:12px;background:#182b3d;padding:11px;border-color:#324b62}
#psionics .psiList button[aria-pressed=true],#psionics .psiList button:hover{background:#123a43;border-color:#79dcd3}
.psiList canvas{width:64px;height:64px}
.psiList span{display:block}
@media(max-width:700px){.psiList{grid-template-columns:1fr}.psiWrap{padding:10px}.psiInput{gap:12px;padding:10px}.psiInput canvas,.psiInput .triad{width:96px;height:96px}}
"""
JS="""
;(()=>{
const q=id=>document.getElementById(id), modal=q('psionics'), labels=LABELS, info=TEXTS, [data,colors]=TILES, px=atob(data);
const edit=[...modal.querySelectorAll('.triad button')], cards=[...modal.querySelectorAll('.psiList button')];
let state=[0,0,0];
const code=i=>[1+(i&1),1+((i>>1)&1),1+((i>>2)&1)];
function drawEyes(c,s){
 c.width=c.height=32;
 const ctx=c.getContext('2d');
 for(let y=0;y<32;y++)for(let x=0;x<32;x++){
   const k=y<16?0:x<16?1:2;
   ctx.fillStyle=colors[px.charCodeAt(1024*s[k]+32*y+x)];ctx.fillRect(x,y,1,1);
 }
}
function refresh(){
 drawEyes(q('psiEye'),state);
 let index=state.includes(0)?-1:state[0]-1+2*(state[1]-1)+4*(state[2]-1);
 q('psiName').textContent=index<0?labels[0]:info[index][0];
 q('psiInfo').textContent=index<0?labels[1]:info[index][1];
 cards.forEach((b,i)=>b.setAttribute('aria-pressed',String(i===index)));
 edit.forEach((b,i)=>b.setAttribute('aria-label',labels[i+2]+' · '+labels[5+state[i]]));
}
cards.forEach((b,i)=>{
 drawEyes(b.querySelector('canvas'),code(i));
 b.onclick=()=>{state=code(i);refresh();q('psiTop').scrollIntoView({block:'nearest'});};
});
edit.forEach((b,i)=>b.onclick=()=>{state[i]=(state[i]+1)%3;refresh()});
q('psiClear').onclick=()=>{state=[0,0,0];refresh()};
q('psiBtn').onclick=e=>{e.stopPropagation();modal.showModal();modal.scrollTop=0};
q('psiClose').onclick=()=>modal.close();
modal.onclick=e=>e.stopPropagation();
refresh();
})();
"""
def page(s,tiles,en):
    def loc(ru,eng):return eng if en else ru
    title=loc('Пси-способности','Psionics')
    labels=loc(['Выбери три глаза','Щёлкай по глазам или выбери готовую комбинацию ниже. Закрытый глаз отменяет действие.','Верхний','Левый','Правый','закрыт','приоткрыт','открыт'],
               ['Choose three eyes','Click the eyes or select a combination below. A closed eye cancels the action.','Top','Left','Right','closed','half open','open'])
    info=loc(RU,EN)
    intro=loc('В игре нажми B на голове человека. Каждое нажатие меняет глаз по кругу от закрытого к приоткрытому, затем к открытому. Для применения нажми треугольник. Стрелка вниз от верхнего глаза переводит курсор на правый.',
              'In the game, press B on a human agent’s head. Each eye cycles through closed, half open and open. Select the triangle to activate. Down from the top eye moves to the right eye.')
    note=loc('Нужно хотя бы 30 из 32 единиц PSI. Срабатывание обнуляет заряд даже на пределе характеристики, если не включён Infinite PSI. С закрытым глазом комбинация не сработает. Сон ускоряет восстановление.',
             'Requires at least 30 of 32 PSI points. A successful cast drains the meter even at a stat limit unless Infinite PSI is on. A closed eye cancels the cast. Sleep speeds recovery.')
    cards=''.join(f'<button type="button"><canvas aria-hidden="true"></canvas><span><strong>{a}</strong><span>{b}</span></span></button>' for a,b in info)
    html=f"""
<dialog id="psionics" aria-labelledby="psiTitle">
<div class="psiHead"><h2 id="psiTitle">{title} · 38t23</h2><button id="psiClose" aria-label="{loc('Закрыть','Close')}">×</button></div>
<div class="psiWrap"><p>{intro}</p>
<div class="psiInput"><div class="triad"><canvas id="psiEye" aria-hidden="true"></canvas><button id="psiTop"></button><button></button><button></button></div>
<div><div aria-live="polite"><h3 id="psiName"></h3><p id="psiInfo"></p></div><button id="psiClear" class="psiReset">{loc('Сбросить','Reset')}</button></div></div>
<div class="psiList">{cards}</div><p>{note}</p></div></dialog>
"""
    js=JS.replace('LABELS',json.dumps(labels,ensure_ascii=False)).replace('TEXTS',json.dumps(info,ensure_ascii=False)).replace('TILES',tiles)
    assert s.count('</script>')==1 and s.count('<button id="langEn"')==1
    return (s.replace('Atlas 41 · v37','Atlas 42 · PSI 38t23').replace('</style>',CSS+'</style>')
             .replace('<button id="langEn"',f'<button id="psiBtn" aria-haspopup="dialog">{title}</button> <button id="langEn"')
             .replace('<script>',html+'<script>').replace('</script>',js+'</script>'))

def atlas(src,rom,dst):
    tiles=eyes(Path(rom).read_bytes())
    with zipfile.ZipFile(src) as z,zipfile.ZipFile(dst,'w',zipfile.ZIP_DEFLATED,compresslevel=9) as out:
        for name in z.namelist():
            data=z.read(name)
            if name in ('Cyber-Cop_Atlas.html','Cyber-Cop_Atlas_en.html'):
                data=page(data.decode(),tiles,name.endswith('_en.html')).encode()
            if name=='README_RU.md':
                data=('# Atlas 42 · PSI · 22.12.2026\n\nОткройте Cyber-Cop_Atlas.html и нажмите «Пси-способности». Оба языка работают локально. Глаза взяты из 38t23. Карты, легенды, таблицы и спрайты уровней сохранены из Atlas 41.\n\n').encode()+data
            out.writestr(name,data)
if __name__=='__main__':atlas(*sys.argv[1:4])
