const pw=require('playwright');
(async()=>{for(const [nom,base] of [['avant',(process.env.AVANT||'http://127.0.0.1:8778')],['après',(process.env.APRES||'http://127.0.0.1:8777')]]){
 const b=await pw.chromium.launch();const p=await (await b.newContext()).newPage();await p.goto(base+'/');await p.fill('#id_email','gerant@demo.example');await p.fill('#id_password',process.env.DEMO_PASSWORD);await Promise.all([p.waitForNavigation(),p.click('button[type=submit]')]);
 await p.goto(base+'/XXL-IMMO/accueil',{waitUntil:'load'});await p.waitForTimeout(500);
 const r=await p.evaluate(()=>[...performance.getEntriesByType('resource'),performance.getEntriesByType('navigation')[0]].map(e=>[e.name.replace(location.origin,''),e.encodedBodySize,e.decodedBodySize]));
 let t=0,d=0;console.log('==',nom);for(const [n,e,dd] of r){console.log(String(e).padStart(7),String(dd).padStart(7),n);t+=e;d+=dd}console.log('TOTAL encodé',t,'décodé',d);await b.close()}})();
