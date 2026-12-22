"""Upgrade the two offline pages in the private Atlas 42 to 43."""
from pathlib import Path
import sys
import zipfile

CSS="""
.psiHead{gap:8px}
.psiHead h2{flex:1}
#psionics #psiLang{color:#a7f5e8;white-space:nowrap;min-height:32px}
@media(max-width:500px){
 .psiHead{padding:9px 10px;gap:6px}
 #psionics .psiHead h2{font-size:16px;line-height:1.15}
 .psiHead button{padding:5px 9px}
}
"""
TRANSFER="""
q('psiLang').onclick=e=>{
 e.stopPropagation();
 const dest=document.documentElement.lang==='ru'?'en':'ru';
 setLanguage(dest,{eyes:state.slice(),scroll:modal.scrollTop});
};
function reopenPsi(){
 try{
  if(!location.hash.startsWith('#view='))return;
  const {psi}=JSON.parse(decodeURIComponent(location.hash.slice(6)));
  if(!psi||!Array.isArray(psi.eyes)||psi.eyes.length!==3||
     !psi.eyes.every(n=>Number.isInteger(n)&&n>=0&&n<=2))return;
  state=psi.eyes.slice();
  refresh();
  modal.showModal();
  q('psiLang').focus({preventScroll:true});
  if(Number.isFinite(psi.scroll)&&psi.scroll>=0)requestAnimationFrame(()=>{
    if(modal.open)modal.scrollTop=Math.min(psi.scroll,modal.scrollHeight);
  });
 }catch(e){}
}
reopenPsi();
"""

def render(page,en):
    def loc(ru,eng):return eng if en else ru
    def change(a,b):
        nonlocal page
        assert page.count(a)==1,(a,page.count(a))
        page=page.replace(a,b)
    change('</style>',CSS+'</style>')
    change('<button id="psiClose"', '<button type="button" id="psiLang" lang="'+loc('en','ru')+'" aria-label="'+
           loc('Переключить на английский','Switch to Russian')+'">'+loc('EN','RU')+'</button><button id="psiClose"')
    change('function setLanguage(lang){','function setLanguage(lang,psi){')
    change('JSON.stringify(viewState())','JSON.stringify({...viewState(),psi})')
    change('modal.onclick=e=>e.stopPropagation();','modal.onclick=e=>e.stopPropagation();'+TRANSFER)
    page=page.replace('38t23','38t24').replace('Atlas 42','Atlas 43')
    page=page.replace('Удерживает высоту в воздухе.','Поднимает персонажа в воздух и удерживает высоту.').replace('Holds your height in mid-air.', 'Lifts you into the air and holds your height.')
    page=page.replace('Лечит повреждённые части тела.', 'Лечит повреждённые части тела. Светлая вспышка.').replace('Heals injured body parts.', 'Heals injured body parts with a white flash.')
    return page

def atlas(src,dst):
    with zipfile.ZipFile(src) as z,zipfile.ZipFile(dst,'w',zipfile.ZIP_DEFLATED,compresslevel=9) as out:
        for name in z.namelist():
            data=z.read(name)
            if name in ('Cyber-Cop_Atlas.html','Cyber-Cop_Atlas_en.html'):
                data=render(data.decode(),name.endswith('_en.html')).encode()
            if name=='README_RU.md':
                data=('# Atlas 43 · 38t24 · 22.12.2026\n\nКнопка EN или RU в заголовке окна «Пси-способности» меняет язык, сохраняя состояние глаз и карты. Распакуйте обе страницы в одну папку.\n\n').encode()+data
            info=zipfile.ZipInfo(name,(2026,12,22,0,0,0))
            out.writestr(info,data,compress_type=zipfile.ZIP_DEFLATED,compresslevel=9)
if __name__=='__main__':atlas(*sys.argv[1:3])
