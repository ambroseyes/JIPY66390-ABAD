const fs=require('fs'),out='../../static/xxl-icons/'
// Une écriture qui échoue arrête la génération avec le fichier en cause, au lieu de laisser un catalogue ou un sprite à moitié écrit sans le dire.
const write=(chemin,contenu)=>{try{fs.writeFileSync(chemin,contenu)}catch(e){console.error('build.cjs : écriture impossible de '+chemin+' ('+(e.code||e.message)+')');process.exit(1)}}
const P='P',J='J',T='T',M='M',G='G',W='W',B='B'
const color={P:'#004961',J:'#00BE92',T:'#007C70',M:'#AEF3DF',G:'#FFB949',W:'#FFFFFF',B:'#062536'}
const p=(c,d)=>'<path fill="@'+c+'" fill-rule="evenodd" d="'+d+'"/>',r=(c,x,y,w,h,b=1)=>'<rect fill="@'+c+'" x="'+x+'" y="'+y+'" width="'+w+'" height="'+h+'" rx="'+b+'"/>',o=(c,x,y,n)=>'<circle fill="@'+c+'" cx="'+x+'" cy="'+y+'" r="'+n+'"/>',l=(c,d,w=1.8)=>'<path fill="none" stroke="@'+c+'" stroke-linejoin="round" stroke-linecap="round" stroke-width="'+w+'" d="'+d+'"/>'
const star=(x,y,n,c=G)=>'<g transform="translate('+x+' '+y+') scale('+n/5+')">'+p(c,'M0-5Q.8-.7 5 0Q.8.8 0 5Q-.8.8-5 0Q-.8-.8 0-5')+'</g>'
const roof=p(J,'M1 11L11 2Q12 1 13 2L23 11 21 13 12 5 3 13Z')+p(T,'M12 5V1.5L23 11 21 13Z')
const home=p(P,'M4 11L12 4 20 11V21Q20 22 19 22H5Q4 22 4 21Z')+roof
const sheet=p(P,'M4 2H14L20 8V21Q20 22 19 22H4Q3 22 3 21V3Q3 2 4 2Z')+p(J,'M14 2L20 8H15Q14 8 14 7Z')
const person=(x,y,c=P)=>o(c,x,y,3.2)+p(c,'M'+(x-5)+' '+(y+10)+'q0-6 5-6t5 6Z')
const check=(x,y)=>o(T,x,y,5.8)+l(W,'M'+(x-3)+' '+y+'l2 2 4-4',1.6)
const euro=l(W,'M15 10C9 7 9 20 15 17M9 12H13M9 15H13',1.4)
const pen=p(J,'M8 22L9 17 19 7 23 11 13 21Z')+p(G,'M8 22L9 17 13 21Z')+p(T,'M17 9L20 6 24 10 21 13Z')
const lens=o(P,10,10,8.7)+o(M,10,10,6.1)+l(P,'M16 16L21 21',4)+l(J,'M18 18L21 21',4)
const a=[
p(P,'M2 22V9L11 3V22Z')+p(J,'M12 22V1L22 7V22Z')+p(T,'M19 6L22 7V22H19Z')+r(W,5,10,3,2,.3)+r(W,5,14,3,2,.3)+r(B,14,6,3,2,.3)+r(B,14,10,3,2,.3)+p(B,'M13 22V18A3 3 0 0 1 19 18V22Z')+r(G,5,18,3,4,0),
home+p(G,'M9 22V17A3 3 0 0 1 15 17V22Z')+o(W,12,11,1.5)+r(P,17,3,3,5,.6),
r(P,2,2,20,20,2)+p(M,'M4 4H10V11H4ZM4 13H12V20H4Z')+p(J,'M12 4H20V13H14V11H12Z')+r(G,14,15,6,5,0),
p(M,'M1 7L12 1 23 7 12 13Z')+p(J,'M1 7L12 13V23L1 17Z')+p(P,'M23 7L12 13V23L23 17Z')+p(T,'M6 10L17 4 20 5.5 9 11.5Z')+p(G,'M15 14L20 11V14L15 17Z'),
p(P,'M4 22V10A8 8 0 0 1 20 10V22Z')+p(M,'M7 22V10A5 5 0 0 1 17 10V22Z')+p(J,'M7 22V10L15 7V22Z')+o(G,13,15,1.2)+r(B,2,21,20,2),
p(P,'M12 23Q3 16 3 10A9 9 0 1 1 21 10Q21 16 12 23Z')+p(J,'M12 23V1A9 9 0 0 1 21 10Q21 16 12 23Z')+p(W,'M6 10L12 5 18 10H16V14H8V10Z')+r(P,11,11,2,3,0),
p(J,'M5 20Q-3 4 21 2Q24 24 5 20Z')+p(T,'M5 20L21 2Q24 24 5 20Z')+p(W,'M16 5L8 13H12L8 19 17 10H13Z')+l(P,'M2 22L6 18',2.5),
p(P,'M10 11A7 7 0 0 1 17 2L13 6 14 10 18 11 22 7A7 7 0 0 1 13 15L6 22Q1 24 1 19Z')+p(J,'M9 12L12 16 6 22Q1 24 1 19Z')+o(W,5,19,1.3)+star(5,5,3),
p(P,'M2 17L12 7 17 12 13 16H10V19H7V22H2Z')+o(J,15,9,8)+p(B,'M10 9L15 5 20 9H18V13H12V9Z')+r(G,14,10,2,3,0),
sheet+l(M,'M7 7H11M7 11H13M7 15H9',1.5)+pen,
home+person(12,11,M)+o(G,12,11,3),
person(8,8)+p(J,'M11 16L17 11 23 16H22V22H12V16Z')+r(B,16,18,2,4,0)+star(18,5,3),
person(5.5,10,T)+person(18.5,10,J)+o(W,12,7,4.5)+person(12,7)+p(P,'M5 22Q5 14 12 14T19 22Z')+o(G,12,7,3),
r(P,3,4,17,18,2)+r(M,6,7,11,12)+r(J,7,2,9,6,2)+o(P,11.5,4.5,1)+check(17,17),
p(P,'M2 9H9L20 3V19L9 14H2Z')+p(J,'M9 9L20 3V19L9 14Z')+p(T,'M4 15H8L10 21H6Z')+r(P,18,2,3,18,1.5)+star(5,4,3),
r(P,2,4,20,18,3)+r(J,2,4,20,6,2)+r(B,6,1,2.5,6)+r(B,15,1,2.5,6)+r(M,6,13,4,2)+r(M,6,17,4,2)+star(16,16,4),
p(P,'M1 8L12 1 23 8V10H1Z')+o(G,12,6,1.7)+r(J,4,11,3,8)+r(T,10.5,11,3,8)+r(J,17,11,3,8)+r(P,2,20,20,2),
home+euro,
r(P,1,5,22,15,3)+r(J,1,8,22,4,0)+r(G,4,14,5,3)+r(M,15,15,5,1.5),
p(P,'M4 2H19V22L15 20 12 22 8 20 4 22Z')+l(M,'M8 7H15M8 11H12')+check(17,17),
r(P,4,1,16,22,3)+r(M,6.5,4,11,5)+[8,12,16].map(x=>[12,16,20].map(y=>o(x===16?G:J,x,y,1.3)).join('')).join(''),
p(P,'M10 3A10 10 0 1 0 21 14H10Z')+p(J,'M12 1V12H23A11 11 0 0 0 12 1Z')+p(G,'M10 14L4 20Q7 23 14 22Z'),
p(P,'M2 10Q2 5 7 5H15V1L23 7 15 13V9H7Q4 9 2 12Z')+p(J,'M22 14Q22 19 17 19H9V23L1 17 9 11V15H17Q20 15 22 12Z'),
r(P,1,4,19,15,3)+r(J,1,7,19,3,0)+r(M,4,13,4,2)+p(G,'M16 10L23 22H9Z')+l(B,'M16 15V17M16 19.5h.1',1.6),
p(P,'M2 20V4H9L12 7H21V20Z')+r(M,5,9,14,8)+p(J,'M1 20L5 11H23L20 21H2Z')+p(T,'M2 21L20 18V21Z'),
sheet+l(M,'M7 12H16M7 16H13')+r(G,7,6,4,2),
r(P,3,7,18,14,2)+r(J,1,3,22,6,2)+r(M,8,12,8,2)+r(G,16,16,3,3),
l(P,'M2 17Q8-3 9 5T4 19Q4 24 10 15')+pen,
p(P,'M12 1L22 5Q22 19 12 23Q2 19 2 5Z')+p(J,'M12 1L22 5Q22 19 12 23Z')+l(W,'M7 12L11 16 17 9',2.4),
r(P,4,2,17,20,3)+person(13,9,M)+[6,12,18].map(y=>r(J,1,y,6,2)).join(''),
r(P,1,6,22,15,3)+p(P,'M6 6L8 3H16L18 6Z')+o(J,12,13,6)+o(B,12,13,3.7)+o(W,13,12,1.2)+o(G,20,9,1),
r(P,2,15,5,7)+r(T,9.5,11,5,11)+r(J,17,7,5,15)+l(P,'M2 11L9 4H5M9 4V8')+star(17,3,2.6),
r(P,2,2,9,12,2)+r(J,13,2,9,7,2)+r(T,2,16,9,6,2)+r(P,13,11,9,11,2)+star(17.5,16.5,3,G),
lens+l(T,'M5.5 12L9 9 11 11 14 7'),
r(P,2,3,17,13,4)+p(P,'M4 14V20L10 15Z')+r(J,9,10,14,10,3)+p(J,'M16 19L21 23V19Z')+l(M,'M6 7H13')+l(B,'M13 15H19'),
o(G,12,20,3)+p(P,'M2 18Q5 15 5 10A7 7 0 0 1 19 10Q19 15 22 18Z')+o(J,18,6,5)+o(W,18,6,2),
r(P,1,3,22,15,3)+r(T,10,17,4,4)+r(P,6,20,12,2)+p(J,'M5 11L12 5 19 11H17V15H7V11Z')+r(W,11,11,2,4,0),
star(10,13,11,P)+star(10,13,5,M)+star(18,5,5,J)+star(20,19,3),
l(T,'M6 6H18V18H6V6',2.5)+r(P,1,1,10,10,3)+r(J,13,13,10,10,3)+o(G,18,6,2.5)+o(P,6,18,2.5),
l(T,'M7 12V8A5 5 0 0 1 17 8V12',3)+r(P,3,10,18,12,3)+o(M,12,15,2)+r(M,11,15,2,4),
]
const extra={
'utilisateur':o(P,12,7.5,4.5)+p(P,'M3 22Q3 13 12 13T21 22Z')+p(J,'M12 13Q21 13 21 22H12Z')+o(G,19,4,1.8),
'equipe':person(8,8,P)+person(17,10,J)+o(G,20,3.5,1.6),
'agence':p(P,'M3 10H21V21Q21 22 20 22H4Q3 22 3 21Z')+p(J,'M1 10L3 3H21L23 10Z')+p(T,'M8 3L7 10H11L12 3ZM16 3L15 10H19L20 3Z')+p(M,'M9 22V16A3 3 0 0 1 15 16V22Z')+r(G,16.5,13,2.5,3,0),
'changer-agence':p(P,'M3 3.5H16V1.5L21 4.5 16 7.5V5.5H3Z')+p(J,'M21 20.5H8V22.5L3 19.5 8 16.5V18.5H21Z')+p(P,'M8 16V10H16V16Z')+p(T,'M7 10L8 8H16L17 10Z')+r(G,11,12,2,2.5,0),
'types-travaux':p(P,'M2 3Q2 2 3 2H12L22 12Q23 13 22 14L14 22Q13 23 12 22L2 12Z')+p(J,'M12 2L22 12Q23 13 22 14L14 22Q13 23 12 22Z')+o(W,7,7,1.8)+star(15,15,3.2),
}
const items=[],acc=['M18 18L21 21','M12 4V20','M5 19L19 5','M9 18L21 5','M14 5L19 10','M3 6H21','M3 16V21H21V16','M3 16V21H21V16','M3 12H17','M11 4L3 12 11 20','M13 4L21 12 13 20','M3 4H21','M3 7H7M17 17H21','M12 7V12L16 14','M15 12a3 3 0 1 1-6 0a3 3 0 1 1 6 0','M9 9C9 5 16 5 15 10Q15 11 12 13V14']
const rows=fs.readFileSync('icons.txt','utf8').trim().split(/\r?\n/),ids=rows.filter(r=>!r.startsWith('#')).map(r=>r.split('|')[0])
// Association PAR IDENTIFIANT (les 40 premiers = ordre historique du kit, 40..55 = pictos de trait avec accent).
const A={},ACC={};ids.slice(0,40).forEach((id,k)=>A[id]=a[k]);ids.slice(40,56).forEach((id,k)=>ACC[id]=acc[k])
Object.assign(A,extra);ACC['reduire']='M19 6L13 12 19 18'
const count={};let fam0;for(const r of rows){if(r.startsWith('#')){fam0=r.slice(1);count[fam0]=0}else count[fam0]++}
const famY={};let H=155;for(const f in count){famY[f]=H;H+=Math.ceil(count[f]/8)*154+30}
const fi={}
let cat,sprite='',board='<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="'+H+'"><rect width="1200" height="'+H+'" fill="white"/><rect width="1200" height="135" fill="#062536"/><g transform="translate(46 45) scale(.22)">'+fs.readFileSync('marque.svg','utf8').split('</title>')[1].split('</svg>')[0]+'</g><text x="742" y="77" font-family="Inter" font-size="21" fill="#20DBAE">COLLECTION   /   FAÇADES     •     02</text>'
for(let row of rows){
if(row.startsWith('#')){cat=row.slice(1);continue}
let [id,name,d]=row.split('|'),i=items.length,k=fi[cat]=(fi[cat]??-1)+1,x=46+k%8*140,y=famY[cat]+Math.floor(k/8)*154
if(!/^[a-z]+(-[a-z]+)*$/.test(id)||items.some(z=>z.id===id))throw Error('identifiant invalide ou en double : '+id)
const shape=A[id]||l(P,d,2.15)+l(T,ACC[id],2.15)
let variants={}
for(let [v,c] of [['clair',color],['sombre',{P:'#EAFBFF',T:'#58E9C6',J:'#00BE92',W:'#062536',M:'#13657A',G:'#FFC565',B:'#062536'}],['mono',color]]){
let inner=v==='mono'?l('P',d).replace('@P','currentColor'):shape.replace(/@([A-Z])/g,(_,k)=>c[k])
variants[v]='<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24">'+inner+'</svg>'
write(out+v+'/'+id+'.svg',variants[v])
if(v==='mono')sprite+='<symbol id="xxl-'+id+'" viewBox="0 0 24 24">'+inner+'</symbol>'
if(v==='clair'){
if(k===0)board+='<text x="48" y="'+(y+18)+'" font-size="20" fill="#006B54" font-family="Inter" font-weight="600">'+cat+'</text><path d="M250 '+(y+12)+'h900" stroke="#d0e0e0"/>'
board+='<g transform="translate('+(x+34)+' '+(y+36)+') scale(2.6)">'+inner+'</g><text x="'+(x+65)+'" y="'+(y+125)+'" font-family="Inter" font-size="14" text-anchor="middle" fill="#062536">'+name+'</text>'
}}
items.push({id,name,cat,variants})}
write('catalogue.json',JSON.stringify(items.map(({id,name,cat})=>({id,name,cat})),null,2));write('planche.svg',board+'</svg>');write(out+'sprite.svg','<svg xmlns="http://www.w3.org/2000/svg">'+sprite+'</svg>')
write('Galerie.html',fs.readFileSync('modele.html','utf8').replace('/*DATA*/',JSON.stringify(items)).replace('HERO',fs.readFileSync('architecture.png').toString('base64')).replace('LOGOTYPE',fs.readFileSync('marque.svg','utf8')))
