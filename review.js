const plans=[
[['06'],'Cash and a gift card','The task guarantees €10 in cash and a €50 card. The listing gives no redemption terms. Travel reimbursement of up to €12 is separate.',0,'Both components are guaranteed. Show the breakdown so the reader can judge how useful the card is.',[
['Count the face value','Show a fixed €60 fee with separate cash and card amounts.','The card may have restrictions.'],
['Count only the cash','Rank €10 as fixed pay and list the €50 card separately.','A useful offer may fall below a minimum pay filter.'],
['Check the card terms','Hold the listing until the redemption rules are clear.','The advertiser may never reply.']]],
[['01','05'],'Hourly pay for a fixed time','Case 01 books 90 minutes at €36 per hour worked. That comes to €54 if the full session is paid. Case 05 guarantees all four hours at €29 per hour, or €116.',2,'A booking alone does not guarantee payment. Only case 05 explicitly pays for the full time.',[
['Use the calculated total','Treat both bookings as fixed fees of €54 and €116.','An early finish may reduce the first payment.'],
['Use the advertised rate','Classify both as hourly and show the totals alongside.','Someone filtering for fixed pay could miss the guaranteed €116.'],
['Require guaranteed hours','Mark 01 as hourly and 05 as fixed.','Some fully paid bookings may omit the guarantee.']]],
[['02'],'Pay per time block','Each 90-minute block pays €48, equivalent to €32 per hour. The number of blocks and payment for partial blocks are unknown.',1,'The number of complete blocks changes the total. The treatment of a partial block can change the rate.',[
['Convert full blocks','Use €32 per hour if no rounding or unpaid work is specified.','A partial block could change the effective rate.'],
['Check partial blocks','Confirm full blocks or proportional pay before accepting €32 per hour. Mark a variable rate as unclear.','Waiting for an answer may delay the decision.'],
['Require explicit terms','Mark as unclear unless full blocks or proportional pay are guaranteed in writing.','This may exclude jobs that always use full blocks.']]]];
const q=s=>document.querySelector(s),answers=new Map(),labels={A:'Fixed',B:'Hourly',C:'Prize',D:'Unclear','?':'Ask'};
const planFor=id=>plans.findIndex(p=>p[0].includes(id));
function counts(){
const n=3-answers.size;
q('#badge').textContent=n;
q('#subtitle').textContent=q('#team').hidden? n+' of 3 plans pending · '+plans.reduce((a,p,i)=>a+(answers.has(i)?0:p[0].length),0)+' cases awaiting review · 20 in agreement':'3 agents · 24 synthetic cases · 20 in agreement · 4 sent for review';
}
function route(){
let team=location.hash==='#team';
q('#team').hidden=!team;q('#desk').hidden=team;
q('#teamLink').classList.toggle('current',team);q('#deskLink').classList.toggle('current',!team);
q('#title').textContent=team?'Agent team':'Decision desk';counts();
const target=document.getElementById(location.hash.slice(1));
if(target?.tagName==='ARTICLE')target.scrollIntoView();else window.scrollTo(0,0)
}
function votes(r){return r.slice(2).map((v,i)=>['Engineer','Researcher','Auditor'][i]+' · '+labels[v]).join(' &nbsp; / &nbsp; ')}
plans.forEach(([ids,name,finding,rec,why,choices],i)=>{
let cases=(ids.length===1?'Case ':'Cases ')+ids.join(' & ');
q('.deck').insertAdjacentHTML('beforeend',`<a href="#plan${i}"><small>${cases} <span id="status${i}"></span></small><b>${name}</b></a>`);
q('#plans').insertAdjacentHTML('beforeend',`<article id="plan${i}"><small>${cases}</small><h2>${name}</h2><p>${finding}</p><details><summary>Listings and agent votes</summary>${teamRows.filter(r=>ids.includes(r[0])).map(r=>'<p>'+r[0]+' · '+r[1]+'<br><b>'+votes(r)+'</b></p>').join('')}</details><form><section>${choices.map(([t,a,r],j)=>`<label><header><input type="radio" name="choice" value="${j}" required>OPTION ${j+1}${j===rec?'<span>Recommended</span>':''}</header><b>${t}</b><p>${a}</p><p><b>Risk</b> · ${r}</p></label>`).join('')}</section><p><b>Why option ${rec+1}?</b> ${why}</p><details><summary>Can we estimate confidence?</summary>One or two selected cases without validated labels cannot support an accuracy interval. Each option needs an independent sample, human labels and separate counts of correct and unresolved cases.</details><p role="status">Simulation only. This affects the selected cases in this preview.</p><button>Simulate decision</button><button type="reset">Reset</button></form></article>`);
let form=q('#plan'+i+' form');
function update(j){if(j===null)answers.delete(i);else answers.set(i,j);counts();q('#status'+i).textContent=j===null?'':'· Reviewed';form.querySelector('[role=status]').textContent=j===null?'Simulation only. No choice recorded.':'Preview only · '+choices[j][0]+' — '+choices[j][1]}
form.onsubmit=e=>{e.preventDefault();update(+form.elements.choice.value)};
form.onreset=form.onchange=()=>update(null);
});
q('#view').onchange=()=>{let mode=q('#view').selectedIndex;q('tbody').innerHTML=teamRows.filter(([id])=>!mode||(planFor(id)>=0)===(mode===1)).map(([id,t,...v])=>'<tr><td>'+(planFor(id)>=0?'<a href="#plan'+planFor(id)+'">'+id+' ↗</a>':id)+'</td><td>'+t+'</td>'+v.map(x=>'<td>'+labels[x]+'</td>').join('')+'</tr>').join('')};
q('#view').onchange();window.onhashchange=route;route();
