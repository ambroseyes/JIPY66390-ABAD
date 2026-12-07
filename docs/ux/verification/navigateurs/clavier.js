const pw=require('playwright');
const PAGES=['/','/XXL-IMMO/accueil','/XXL-IMMO/md_locative/locataires/','/XXL-IMMO/md_locative/locataires/ajouter','/XXL-IMMO/md_locative/baux/','/XXL-IMMO/md_locative/baux/ajouter','/XXL-IMMO/md_reg/mandat/ajouter','/XXL-IMMO/md_conformite/echeances/','/XXL-IMMO/md_finance/prets/','/XXL-IMMO/equipe/','/XXL-IMMO/mon-compte/','/XXL-IMMO/aide/'];
(async()=>{const b=await pw[process.argv[2]||'chromium'].launch();const c=await b.newContext({viewport:{width:1280,height:900}});const p=await c.newPage();
const sortie=[];
async function parcourir(url){await p.goto((process.env.APRES||'http://127.0.0.1:8777')+url);await p.evaluate(()=>document.activeElement&&document.activeElement.blur());
 const vus=new Set();let premier=null,sansIndicateur=[],tours=0,piege=false;
 for(let i=0;i<120;i++){await p.keyboard.press('Tab');
  const e=await p.evaluate(()=>{const a=document.activeElement;if(!a||a===document.body)return null;const s=getComputedStyle(a);const r=a.getBoundingClientRect();
   const vis=r.width>0&&r.height>0;const ind=(parseFloat(s.outlineWidth)>0&&s.outlineStyle!=='none')||(s.boxShadow&&s.boxShadow!=='none');
   return {cle:a.tagName+'|'+a.className+'|'+(a.id||a.getAttribute('href')||a.name||'')+'|'+a.textContent.trim().slice(0,20)+'|'+[...document.querySelectorAll('*')].indexOf(a),texte:(a.textContent||'').trim().slice(0,25),vis,ind}});
  if(!e){continue}
  if(premier===null)premier=e.texte;
  if(vus.has(e.cle)){tours++;break}
  vus.add(e.cle);if(e.vis&&!e.ind)sansIndicateur.push(e.cle)}
 sortie.push({url,arrets:vus.size,premier,cycle:tours>0,sansIndicateur})}
 const login=await p.goto((process.env.APRES||'http://127.0.0.1:8777')+'/');
 await parcourir('/');
 await p.fill('#id_email','gerant@demo.example');await p.fill('#id_password',process.env.DEMO_PASSWORD);await Promise.all([p.waitForNavigation(),p.click('button[type=submit]')]);
 for(const u of PAGES.slice(1))await parcourir(u);
 for(const r of sortie)console.log(r.url.padEnd(46),'arrêts',String(r.arrets).padStart(3),'premier=',JSON.stringify(r.premier).padEnd(24),r.cycle?'cycle-ok':'PAS DE CYCLE','sans indicateur:',r.sansIndicateur.length?r.sansIndicateur.join(', '):'0');
 await b.close()})();
