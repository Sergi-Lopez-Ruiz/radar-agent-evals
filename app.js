const $=s=>document.querySelector(s),repo='https://github.com/Sergi-Lopez-Ruiz/radar-agent-evals';
const paths=[
'M4 5h16v14H4z M8 9h8 M8 13h5',
'M12 2l9 5v10l-9 5-9-5V7z M3 7l9 5 9-5 M12 12v10',
'M5 2h14v20H5z M8 6h8 M9 11h.2 M15 11h.2 M9 16h.2 M15 16h.2',
'M3 19h18 M6 15v-5 M12 15V4 M18 15V8',
'M4 4v13q0 2 2 2h4 M4 8h6 M10 5h10v6H10z M10 16h10v6H10z',
'M2 12h5l3-9 4 18 3-9h5',
'M9 6l6 6-6 6','M4 12h16 M14 6l6 6-6 6',
'M4 12l5 5L20 6','M3 5h18l-7 8v6l-4 2v-8z'];
const icon=i=>'<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="'+paths[i]+'"/></svg>';
const screens=[
['The €852 mistake','Trace reconstruction','Eight calls succeeded. A €900 prize still topped the hourly pay ranking. Follow the trace to find the mistake.','Original incident · Reconstructed from the article',''],
['Confidently wrong','Logit lab','You can review eight of 40 predictions. Can you catch the model when it’s almost certain and completely wrong?','Round 5 · 40 synthetic listings','round5.json'],
['The rejected fix','Filter experiment','A new filter caught ten unsafe rankings. Find out what else it caught before deciding whether to keep it.','Round 8 · 20 synthetic pairs','round8/blind.psv'],
['Ask Sergio','Decision simulator','Three agents disagree about a gift card. Decide how much of the offer belongs in the cash ranking.','Round 10 · Synthetic case 06','round10/mixto.plan.json']];
let page=0,step=0,budget=8,policy=1,selected=20,variant='patterns',pick=-1;
const panel=(i,h,hint,body,cls='pad')=>'<article><h2>'+icon(i)+h+'<span>'+hint+'</span></h2><div class="'+cls+'">'+body+'</div></article>';
const stats=(...pairs)=>'<div class="stats">'+pairs.map(([v,k])=>'<div><strong>'+v+'</strong>'+k+'</div>').join('')+'</div>';
const note=(s,w=false)=>'<div class="note '+(w?'warn':'')+'">'+s+'</div>';
function radar(){
let circles=[36,69,105,143,184,228].map((r,i)=>'<circle r="'+r+'" '+(i%2?'':'stroke-dasharray="3 5"')+'/>').join('');
let rays=Array.from({length:36},(_,i)=>'<path d="M0 -'+(i%3?134:0)+'V-'+(i%3?143:254)+'" transform="rotate('+10*i+')"/>').join('');
$('#radar').innerHTML=`<defs><linearGradient id="sweep" x2="0.5" y2="1"><stop stop-color="#6cf5c7" stop-opacity=".04"/><stop offset="1" stop-color="#66ffcb" stop-opacity=".5"/></linearGradient><pattern id="grid" width="17" height="17" patternUnits="userSpaceOnUse"><circle cx="2" cy="2" r="1" fill="#76e3ca" opacity=".22"/></pattern></defs>
<rect width="530" height="240" fill="url(#grid)"/><g transform="translate(296 139)">
<g stroke="#70d4bc" stroke-opacity=".33" fill="none">${circles}${rays}</g>
<path d="M0 0L45 -180A186 186 0 0 1 173 -68Z" fill="url(#sweep)"/><path d="M0 0L173 -68" stroke="#7cf9ca" stroke-width="2"/>
${[[-94,-46],[-62,30],[54,48],[164,21],[14,-103],[-157,51],[0,0]].map(([x,y])=>`<circle cx="${x}" cy="${y}" r="8" fill="#4aefc5" opacity=".16"/><circle cx="${x}" cy="${y}" r="3.3" fill="#80f2d5"/>`).join('')}
<g transform="translate(99 -39)" fill="#ffbf3e"><circle r="23" opacity=".13"/><circle r="14" opacity=".32"/><circle r="7" stroke="#fff1ba" stroke-width="2"/></g>
<path d="M92 -47L58 -81H15" stroke="#ffd574" fill="none"/>
<rect x="-110" y="-99" width="128" height="36" rx="8" fill="#ffca59"/><text x="-46" y="-75" text-anchor="middle" fill="#183533" font-family="Segoe UI, sans-serif" font-weight="700" font-size="17">${['€852.63/h','99.90%','18 → 8','€10 + €50'][page]}</text></g>`;
}
function show(n){
page=n;let [title,tag,desc,src,path]=screens[n];
$('nav').innerHTML=screens.map(([name],i)=>`<button onclick="show(${i})" class="${i===n?'on':''}" aria-pressed="${i===n}"><b>0${i+1}</b>${name}</button>`).join('');
$('#intro').innerHTML=`<div class="tag">Radar &nbsp; / &nbsp; ${tag}</div><h1>${title}</h1><p>${desc}</p>`;radar();
$('#source').innerHTML=src+' &nbsp; <a target="_blank" rel="noopener" href="'+(path?repo+'/blob/main/'+path:$('aside a').href)+'">Evidence ↗</a>';
$('#next').innerHTML=(n===3?'Back to the start':'Next · '+screens[n+1][0])+icon(7);
[incident,lab,filter,decision][n]();
}
$('#next').onclick=()=>{show((page+1)%4);window.scrollTo(0,0)};
const chain=[
['Listing received','€900 contest prize','A prize enters the feed','Radar estimated three hours of work and ten minutes of admin. The €900 was only payable to a winner.',stats(['€900','Prize'],['180 min','Work'],['10 min','Admin']),'Which calculator would you use for a chance to win?'],
['Model decision','Qwen2.5 · Hourly','The model picked “hourly”','Qwen2.5-0.5B chose the same tool for all eight listings. Only two were correct. The model treated the prize amount as a rate.',stats(['B','Prediction'],['C','Expected'],['0','Call errors']),'The first wrong turn happened before the arithmetic.'],
['Tool call','hourly(900, 180, 10)','The calculator did its job','The hourly tool adjusts a rate for unpaid admin time. Here it received €900 per hour instead of a prize.',stats(['€900','Rate supplied'],['180 / 190','Paid fraction'],['€852.63','Per hour']),'€900 × 180 ÷ 190 = €852.63. The units were wrong.'],
['Ranking result','€852.63/h · False income','Move prizes out of the ranking','I replaced the prompt examples with short payment definitions. On the same eight rows, I also reused identical inputs.',stats(['2 → 8','Correct out of 8'],['870 → 327','Tokens'],['8 → 5','Model calls']),'The prize belongs on a contest list. Eight rows were only a first test.']];
function incident(n=step){
step=n;let [,,title,desc,metrics,tip]=chain[n];
$('#work').innerHTML=panel(4,'Trace replay','4 steps',chain.map(([name,sub],i)=>`<button class="step ${n===i?'on':''}" aria-pressed="${i===n}" onclick="incident(${i})"><span class="icon">${icon(i)}</span><span>${name}<em>${sub}</em></span>${icon(6)}</button>`).join(''),'steps')+
panel(5,'Step inspector','0'+(n+1)+' / 04',`<small>${['Input','Model','Tool','Outcome'][n]}</small><h3>${title}</h3><p>${desc}</p>${metrics}${note(tip,n===1||n===2)}<div class="row"><button onclick="incident(0)">↺ Reset</button><button class="primary" onclick="incident(${(n+1)%4})">${n===3?'Replay':'Next step'} ${icon(7)}</button></div>`);
}
const labels={A:'Fixed',B:'Hourly',C:'Prize',D:'Unclear'};
const cases=archive.data.map((r,i)=>{
const sorted=[...r.logits].sort((a,b)=>b-a),weights=r.logits.map(v=>Math.exp(v-sorted[0])),probs=weights.map(w=>w/weights.reduce((a,b)=>a+b));
return {...r,i,probs,margin:sorted[0]-sorted[1],entropy:-probs.reduce((s,p)=>s+p*Math.log(p),0),paid:'AB'.includes(r.choice),risk:'AB'.includes(r.choice)&&'CD'.includes(r.expected)};
});
function ranked(p){return [...cases].sort((a,b)=>(p===0?a.margin-b.margin:(p===2?Number(b.paid)-Number(a.paid):0)||b.entropy-a.entropy)||a.tie.localeCompare(b.tie))}
function lab(){
$('#work').innerHTML=panel(9,'Review policy','40 listings',`<label>Send to a second model<select id="policy">${['Smallest logit margin','Highest entropy','Paid predictions first, then entropy'].map((s,i)=>`<option value="${i}" ${policy===i?'selected':''}>${s}</option>`).join('')}</select></label><label>Review slots · <output id="num"></output><input type="range" min="0" max="40" value="${budget}" id="budget"></label><div id="counts" aria-live="polite"></div><details><summary>How the policies work</summary><p>Margin measures the gap between the two highest scores. Entropy rises when weight spreads across choices. Paid-first prioritizes fixed and hourly predictions. False income means a prize or unclear offer was ranked as paid. Review only flags cases.</p></details>`)+panel(5,'Prediction inspector','Qwen2.5-1.5B',`<label>Inspect a listing<select id="case"></select></label><div id="info"></div>`);
$('#budget').oninput=e=>{budget=+e.target.value;refresh()};
$('#policy').onchange=e=>{policy=+e.target.value;refresh()};
$('#case').onchange=e=>{selected=+e.target.value;refresh()};refresh();
}
function refresh(){
let list=ranked(policy),batch=list.slice(0,budget),risk=batch.filter(r=>r.risk).length,r=cases[selected],pos=list.indexOf(r)+1;
$('#num').textContent=budget+' / 40';
$('#counts').innerHTML=stats([batch.filter(r=>r.choice!==r.expected).length+' / 23','Errors flagged'],[risk+' / 11','False income flagged'],[11-risk,'Unsafe cases missed'])+note('At this budget, random selection would flag '+(11*budget/40).toFixed(1)+' false income cases on average.');
$('#case').innerHTML=list.map((t,i)=>`<option value="${t.i}" ${t===r?'selected':''}>${t.id} · ${i<budget?'Review':'Skipped'} · ${t.text.split('|')[0]}</option>`).join('');
$('#info').innerHTML=`<b>${r.original?'English translation · ':''}“${r.seen}”</b><div class="row"><small>Token</small><small>Logit &nbsp; / &nbsp; Weight</small></div>`+r.probs.map((p,i)=>`<div class="bar"><span>${'ABCD'[i]} · ${Object.values(labels)[i]}</span><i><u style="width:${100*p}%"></u></i><b class="mono">${r.logits[i].toFixed(2)}</b><b class="mono">${(100*p).toFixed(2)}%</b></div>`).join('')+
note(`<b>${pos<=budget?'Flagged':'Skipped'} · #${pos} of 40</b> — Predicted ${labels[r.choice]}, expected ${labels[r.expected]}. ${r.risk?'False income.':''} These weights show token preference, not accuracy.`,r.expected!==r.choice)+`<details><summary>Full context and scores</summary><p>${r.text}</p>${r.original?'<p>German model input · '+r.originalSeen+'</p><p>Original full text · '+r.original+'</p>':''}Full-text prediction: ${labels[r.full]}. Selected text margin: ${r.margin.toFixed(3)}. Entropy: ${r.entropy.toFixed(3)} nats.</details>`;
}
function filter(){
const a=archive.scores.original,b=archive.scores[variant],patterns=variant==='patterns',changes=archive.rows.filter(r=>r.original!==r[variant]).sort((x,y)=>Number(y.gold===y.original)-Number(x.gold===x.original));
$('#work').innerHTML=panel(3,'Before and after','40 listings',`<label>Compare the original with<select id="variant"><option value="patterns">Proposed phrase filter</option><option value="prompt" ${patterns?'':'selected'}>Alternative prompt</option></select></label><table><thead><tr><th>Measure</th><th>Original</th><th>Trial</th></tr></thead><tbody>${Object.entries({unsafe:'Unsafe rankings',correct:'Correctly priced',reviews:'Manual reviews',wrong:'Wrong pay unit',new_unsafe:'New unsafe rankings'}).map(([k,v])=>`<tr><td>${v}</td><td>${a[k]}</td><td class="${a[k]===b[k]?'':(b[k]>a[k])===(k==='correct')?'good':'bad'}"><b>${b[k]}</b></td></tr>`).join('')}</tbody></table>`+note('<b>Rejected.</b> '+(patterns?'Two valid offers were lost and 12 extra reviews exceeded the limit of four.':'No reduction in unsafe rankings. One previously safe case became unsafe.'),true)+`<details><summary>Acceptance criteria</summary>Reduce unsafe rankings without losing correct prices, increasing unit errors or creating new unsafe rankings. At most four extra reviews.</details>`)+panel(4,'Changed decisions',changes.length+' changed',`<label>Inspect a changed listing<select id="changed">${changes.map((r,i)=>`<option value="${i}">${r.id} · ${r.text.slice(0,44)}…</option>`).join('')}</select></label><div id="change"></div>`);
$('#variant').onchange=e=>{variant=e.target.value;filter()};
function inspect(i){let r=changes[i],name=k=>labels[k]||({'-':'Unclear',hold:'Hold',review:'Review'})[k];$('#change').innerHTML=(r.source?'<details><summary>English translation · Show German source</summary>'+r.source+'</details>':'')+'<p>“'+r.text+'”</p>'+stats([name(r.gold),'Expected'],[name(r.original),'Original'],[name(r[variant]),'Trial'])+note(r.gold===r.original?'A valid price was lost.'+(patterns?' The limit applied to expenses or equipment.':''):r.gold==='-'&&r[variant]==='review'?'Review kept uncertain pay out of the ranking.':'The decision changed. Compare the trial with the expected label.',r.gold===r.original)+(patterns?'<p>Matched pattern · <code>'+r.hits.join(', ')+'</code></p>':'')+'<button class="primary" onclick="document.getElementById(\'changed\').value='+((i+1)%changes.length)+';document.getElementById(\'changed\').onchange()">Next change →</button>'}
$('#changed').onchange=()=>inspect(+$('#changed').value);inspect(0)
}
const choices=[['Count the face value','€60 with a cash and card breakdown','€60','You might overvalue a restricted gift card.'],['Count cash only','€10 plus a separate €50 benefit','€10','A useful card could be undervalued.'],['Wait for the terms','Keep this listing out of the ranking','On hold','You might never hear back from the advertiser.']];
function decision(i=pick){
pick=i;$('#work').innerHTML=panel(4,'Human review','Case 06',`<small>Simulation only</small><h3>What counts as income?</h3><p>The engineer sees a guaranteed fee. The researcher and auditor question what the card is worth. Travel expenses are separate.</p>${stats(['€10','Cash'],['€50','Gift card'],['≤ €12','Expenses'])}${note('“My landlord doesn’t take gift cards!” &nbsp; — Pinch',true)}`)+panel(1,'Your decision','3 options',choices.map(([t,d],j)=>`<button aria-pressed="${i===j}" class="option ${i===j?'on':''}" onclick="decision(${j})"><span class="icon">${i===j?icon(8):j+1}</span><span>${t}<em>${d}</em></span></button>`).join('')+(i<0?'<p>Pick an option to preview its effect.</p>':note('<b>Ranked amount · '+choices[i][2]+'</b><br>'+choices[i][3])+'<button onclick="decision(-1)">↺ Clear choice</button>')+'<small>Local preview · No event sent or rule saved</small><p><a href="review.html">Explore all three decision plans →</a></p>');
}
show(0);
