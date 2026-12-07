const pw=require('playwright');
const PAGES=[['connexion','/'],['accueil','/XXL-IMMO/accueil'],['liste locataires','/XXL-IMMO/md_locative/locataires/'],['formulaire locataire','/XXL-IMMO/md_locative/locataires/ajouter'],['liste baux','/XXL-IMMO/md_locative/baux/']];
const med=(a)=>{const s=[...a].sort((x,y)=>x-y);return s[Math.floor(s.length/2)]};
async function mesurer(base,url,connecte,N){const r={req:[],octets:[],fcp:[],lcp:[],cls:[],dcl:[],noeuds:[],tbt:[]};
 const b=await pw.chromium.launch();
 for(let i=0;i<N;i++){const c=await b.newContext({viewport:{width:1280,height:800},locale:'fr-FR'});const p=await c.newPage();
  if(connecte){await p.goto(base+'/');await p.fill('#id_email','gerant@demo.example');await p.fill('#id_password',process.env.DEMO_PASSWORD);await Promise.all([p.waitForNavigation(),p.click('button[type=submit]')]);}
  await p.addInitScript(()=>{window.__m={lcp:0,cls:0,tbt:0};new PerformanceObserver(l=>{for(const e of l.getEntries())window.__m.lcp=e.startTime}).observe({type:'largest-contentful-paint',buffered:true});
   new PerformanceObserver(l=>{for(const e of l.getEntries())if(!e.hadRecentInput)window.__m.cls+=e.value}).observe({type:'layout-shift',buffered:true});
   new PerformanceObserver(l=>{for(const e of l.getEntries())window.__m.tbt+=Math.max(0,e.duration-50)}).observe({type:'longtask',buffered:true})});
  let n=0,oct=0;const cdp=await c.newCDPSession(p);await cdp.send('Network.enable');cdp.on('Network.requestWillBeSent',()=>{n++});cdp.on('Network.loadingFinished',e=>{oct+=e.encodedDataLength});
  await p.goto(base+url,{waitUntil:'load'});await p.waitForTimeout(800);
  const m=await p.evaluate(()=>{const nav=performance.getEntriesByType('navigation')[0];const f=performance.getEntriesByName('first-contentful-paint')[0];return {fcp:f?f.startTime:0,dcl:nav.domContentLoadedEventEnd,noeuds:document.getElementsByTagName('*').length,...window.__m}});
  r.req.push(n);r.octets.push(oct);r.fcp.push(m.fcp);r.lcp.push(m.lcp);r.cls.push(m.cls);r.dcl.push(m.dcl);r.noeuds.push(m.noeuds);r.tbt.push(m.tbt);await c.close()}
 await b.close();return Object.fromEntries(Object.entries(r).map(([k,v])=>[k,med(v)]))}
(async()=>{const N=7;const out=[];
 for(const [nom,url] of PAGES){const connecte=url!=='/';const av=await mesurer((process.env.AVANT||'http://127.0.0.1:8778'),url,connecte,N);const ap=await mesurer((process.env.APRES||'http://127.0.0.1:8777'),url,connecte,N);out.push({nom,av,ap})}
 const f=(x,d=0)=>Number(x).toFixed(d);
 console.log('page'.padEnd(22),'req av→ap','ko av→ap'.padStart(14),'FCP ms'.padStart(14),'LCP ms'.padStart(14),'CLS'.padStart(13),'TBT ms'.padStart(12),'noeuds'.padStart(12));
 for(const {nom,av,ap} of out)console.log(nom.padEnd(22),`${av.req}→${ap.req}`.padEnd(9),`${f(av.octets/1024,0)}→${f(ap.octets/1024,0)}`.padStart(14),`${f(av.fcp)}→${f(ap.fcp)}`.padStart(14),`${f(av.lcp)}→${f(ap.lcp)}`.padStart(14),`${f(av.cls,3)}→${f(ap.cls,3)}`.padStart(13),`${f(av.tbt)}→${f(ap.tbt)}`.padStart(12),`${av.noeuds}→${ap.noeuds}`.padStart(12));
})();
