const fs=require('fs'),out='../../static/xxl-icons/',write=fs.writeFileSync,items=[]
let cat,sprite='',board=''
const rows=fs.readFileSync('icons.txt','utf8').trim().split(/\r?\n/),count={};let fam;for(let r of rows){if(r.startsWith('#')){fam=r.slice(1);count[fam]=0}else count[fam]++}
const famY={};let H=135;for(let f in count){famY[f]=H;H+=Math.ceil(count[f]/8)*154+30}
const fi={}
board='<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 '+H+'" width="1200" height="'+H+'"><rect width="1200" height="'+H+'" fill="#fff"/><rect width="1200" height="110" fill="#062536"/><text x="48" y="68" font-family="Inter" font-size="34" font-weight="700" fill="white">XXL-Lockimmo</text><text x="860" y="66" font-family="Inter" font-size="22" fill="#20DBAE">PICTOGRAMMES   /   01</text>'
for(let row of rows){
if(row.startsWith('#')){cat=row.slice(1);continue}
let [id,name,d,f]=row.split('|'),i=items.length,k=fi[cat]=(fi[cat]??-1)+1,x=46+k%8*140,y=famY[cat]+Math.floor(k/8)*154
if(!/^[a-z-]+$/.test(id)||items.some(a=>a.id===id))throw Error(id)
let deco=!['Actions','Navigation'].includes(cat)
let body=(color,accent)=> (f&&deco?'<path fill="'+accent+'" opacity=".14" d="'+f+'"/>':'')+'<path fill="none" stroke="'+color+'" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" d="'+d+'"/>'+(deco?'<path fill="'+accent+'" d="M14 1h4l5 5v4Z"/>':'')
let variants={}
for(let [v,col,ac] of [['clair','#004961','#00BE92'],['sombre','#FFFFFF','#20DBAE'],['mono','currentColor',null]]){
fs.mkdirSync(out+v,{recursive:true})
let inner=ac?body(col,ac):body(col,col).match(/<path fill="none"[^>]*>/)[0]
variants[v]='<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24">'+inner+'</svg>'
write(out+v+'/'+id+'.svg',variants[v])
if(v==='mono')sprite+='<symbol id="xxl-'+id+'" viewBox="0 0 24 24">'+inner+'</symbol>'
}
items.push({id,name,cat,variants})
if(k===0)board+='<text x="48" y="'+(y+18)+'" font-size="20" fill="#006B54" font-family="Inter" font-weight="600">'+cat+'</text><path d="M250 '+(y+12)+'h900" stroke="#d0e0e0"/>'
board+='<g transform="translate('+(x+34)+' '+(y+36)+') scale(2.6)">'+body('#004961','#00BE92')+'</g><text x="'+(x+65)+'" y="'+(y+125)+'" font-family="Inter" font-size="14" text-anchor="middle" fill="#062536">'+name+'</text>'
}
write('planche.svg',board+'</svg>');write(out+'sprite.svg','<svg xmlns="http://www.w3.org/2000/svg">'+sprite+'</svg>')
write('catalogue.json',JSON.stringify(items.map(({id,name,cat})=>({id,name,cat})),null,2))
write('Galerie.html',fs.readFileSync('modele.html','utf8').replace('/*DATA*/',JSON.stringify(items)))
