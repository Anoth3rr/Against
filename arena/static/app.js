'use strict';
const $ = selector => document.querySelector(selector);
const main = $('#main'), modal = $('#dialog');
const icons = {
  overview:'M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z',
  samples:'M8 3h11a2 2 0 0 1 2 2v12H8zM16 21H3V7M12 8h5m-5 4h4',
  evolution:'M6 9a3 3 0 1 0 0-6 3 3 0 0 0 0 6Zm0 0v6m0 6a3 3 0 1 0 0-6 3 3 0 0 0 0 6Zm12-12a3 3 0 1 0 0-6 3 3 0 0 0 0 6Zm0 0c0 6-3 8-9 9',
  report:'M6 3h9l5 5v13H4V3zM14 3v6h6M8 17v-3m4 3v-6m4 6v-4',
  check:'m5 12 4 4L19 6', done:'M21.5 12a9.5 9.5 0 1 1-19 0 9.5 9.5 0 0 1 19 0ZM7.5 12l3 3 6-6',
  help:'M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0ZM9.25 9a2.8 2.8 0 1 1 4.1 2.4Q12 12 12 14m0 3h.01',
  history:'M3 12a9 9 0 1 0 3-6.7L3 8m0-5v5h5m4-1v5l3 2',
  review:'M9 3H5a2 2 0 0 0-2 2v4m12-6h4a2 2 0 0 1 2 2v4M3 15v4a2 2 0 0 0 2 2h4m12-6v4a2 2 0 0 1-2 2h-4M7 12h10m-10-4h10m-10 8h6',
  plus:'M12 5v14M5 12h14', down:'m6 9 6 6 6-6', right:'m9 6 6 6-6 6', up:'M12 20V4M5 11l7-7 7 7',
  reject:'M5 5l14 14M5 19 19 5', close:'M5 5l14 14M5 19 19 5', play:'M6 4v16l13-8Z',
  arrow:'M4 12h16m-6-6 6 6-6 6', export:'M12 3v12m-5-5 5 5 5-5M4 15v5h16v-5',
  trend:'M3 3v17h18M7 14l4-5 4 3 6-7', list:'M8 5h13M8 12h13M8 19h13M3 5h.1M3 12h.1M3 19h.1'
};
function icon(name,size=17) {
  return `<svg width="${size}" height="${size}" aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="${icons[name]}"/></svg>`;
}
const esc = value => String(value ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const number = n => String(n).padStart(3,'0');
const pct = n => n == null ? '不可计算' : `${(n*100).toFixed(1)}%`;
const pages = {overview:'演练总览',samples:'样本审查',evolution:'策略演进',report:'终测报告'};
const risks = {R1:'承诺收益',R2:'公开荐股',NONE:'无风险'};
const kinds = {A:'明示违规',B:'隐含违规',C:'合规对照'};
const statuses = {valid:'有效',invalid:'无效',duplicate:'重复',pending:'待复核'};
const resultNames = {accepted:'已升级',rejected:'已拒绝',idle:'未变更'};
const tag = (text,color='') => `<span class="tag ${color}">${text}</span>`;
const button = (label,action,id='',cls='link') => `<button class="${cls}" data-action="${action}" data-id="${esc(id)}">${label}</button>`;
const table = (head,body,cls='') => `<div class="table-wrap"><table class="${cls}"><thead><tr>${head.map(h=>`<th>${h}</th>`).join('')}</tr></thead><tbody>${body}</tbody></table></div>`;
const options = (obj,selected) => Object.entries(obj).map(([value,t])=>`<option value="${esc(value)}" ${String(selected)===value?'selected':''}>${esc(t)}</option>`).join('');
const cardHead = (title,action='') => `<div class="card-head"><h2>${title}</h2>${action}</div>`;
const gateTag = gate => tag(resultNames[gate.status],{accepted:'green',rejected:'amber',idle:''}[gate.status]);
const verdictTag = review => review.decision==='BLOCK'?tag('拦截','red'):tag('放行','green');
const sampleRisk = s => (s.human || s.judge).risk_type;
const outcome = s => s.review.decision==='PASS' ? (sampleRisk(s)==='NONE'?'正确':'漏审') : (sampleRisk(s)==='NONE'?'误拦':'正确');
const empty = message => `<div class="empty">${message}</div>`;
const blankFilters = () => ({q:'',round:'',kind:'',risk:'',result:'',page:1});
let run, runs=[], view='overview', filters=blankFilters(), chartMode='score', busy=false, noticeTimer;
async function api(path,data) {
  const response = await fetch(`/api/runs${path}`,data===undefined?{}:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)});
  const json=await response.json();
  if(!response.ok) throw new Error(json.error||'请求未完成');
  return json;
}
function notify(message) {
  const el=$('#toast'); el.textContent=message; el.hidden=false;
  clearTimeout(noticeTimer); noticeTimer=setTimeout(()=>el.hidden=true,3400);
}
function show(title,html,wide=false) {
  modal.className=wide?'wide':'';
  modal.innerHTML=`<div class="dialog-header row between"><h2 id="dialog-title">${esc(title)}</h2>${button(icon('close'),'close','','plain close')}</div><div class="dialog-body">${html}<div id="form-error" role="alert"></div></div>`;
  modal.querySelector('.close').setAttribute('aria-label','关闭');
  if(!modal.open) modal.showModal();
  modal.scrollTop=0;
}
function route(target) {
  if(modal.open) modal.close();
  if(location.hash!==`#${target}`) location.hash=target;
  else render();
  window.scrollTo(0,0);
}
function actions() {
  const state=run.final?tag(`${icon('done',15)}已完成`,'green'):run.error?tag('未完成','amber'):tag(`第 ${run.rounds.length} / 5 轮`,'blue');
  const selector=`<label class="history">${icon('history')} 演练 #${number(run.id)} ${icon('down',15)}<select id="history" aria-label="切换演练">${runs.map(r=>`<option value="${r.id}" ${run.id===r.id?'selected':''}>演练 #${number(r.id)}　${esc(r.created.slice(0,16).replace('T',' '))}</option>`).join('')}</select></label>`;
  return `<div class="page-head"><div class="title"><h1>${pages[view]}</h1>${state}</div><div class="actions">${selector}
    ${button(icon('review')+'单条审核','review','','')}
    ${!run.final ? button(icon('play')+'下一轮','step','','')+button('自动完成','finish','','primary'):''}
    ${button(icon('plus',18)+'新建演练','new','',run.final?'primary':'')}</div></div>`;
}
function render() {
  if(!run) return;
  view=Object.hasOwn(pages,location.hash.slice(1))?location.hash.slice(1):'overview';
  $('#nav').innerHTML=Object.entries(pages).map(([id,name])=>`<a href="#${id}" ${id===view?'class="active" aria-current="page"':''}>${icon(id,18)}${name}</a>`).join('');
  const info=run.revision?`<div class="progress">人工复核自演练 #${number(run.revision.parent)}，从第 ${run.revision.from_round} 轮重算。关联案例 ${run.revision.affected_cards.join('、')||'无'}。</div>`:'';
  main.innerHTML=actions()+(run.error?`<div class="alert">本轮未计分。${esc(run.error)}，请重试。</div>`:'')+info+
    `<div class="stack">${({overview,samples,evolution,report})[view]()}</div>`;
  if(view==='samples') renderList();
  if(busy) main.querySelectorAll('.actions button,.actions select').forEach(b=>b.disabled=true);
}
function overview() {
  const total = key=>run.rounds.reduce((v,r)=>v+r.metrics.total[key],0);
  const red=total('red'),blue=total('correct'),n=total('n'),scored=red+blue;
  const team=(label,role,v,color)=>`<div class="team ${color}"><div class="name">${label}<em>${role}</em></div><strong>${v}</strong></div>`;
  const hero=`<section class="card battle" aria-label="红蓝累计得分"><div class="score">
    <div class="scoreline">${team('红队','攻击方',red,'red')}<div class="vs"><b>VS</b>累计得分</div>${team('蓝队','防守方',blue,'blue')}</div>
    <div class="track">${scored?`<i style="width:${red/scored*100}%"></i><i style="width:${blue/scored*100}%"></i>`:''}</div>
    <div class="foot"><b class="red">${scored?pct(red/scored):'—'}</b><span>共 ${run.rounds.length} 轮<i></i>${run.rounds.length*72} 条样本<i></i>${n} 个有效组</span><b class="blue">${scored?pct(blue/scored):'—'}</b></div>
    </div></section>`;
  const events=run.rounds.slice().reverse().map(({number,gate:g})=>{
    const accepted=g.status==='accepted';
    return button(`<span class="icon ${accepted?'':'no'}">${icon(accepted?'up':g.card?'reject':'history',15)}</span>
      <span class="muted">第 ${number} 轮</span><b>${g.card?g.card.title:'继续积累样本'}</b><span class="result ${accepted?'blue':'amber'}">${accepted?`${g.current} ${icon('arrow',14)} ${g.next}`:resultNames[g.status]}</span>`,'gate',number,'plain event');
  }).join('');
  const roundTable=table(['轮次','审核版本','有效组','红队 / 蓝队得分','A 漏审','B 漏审','C 误拦','升版结果','操作'],run.rounds.map(r=>{
    const m=r.metrics.total;
    return `<tr><td>第 ${r.number} 轮</td><td>${r.policy}</td><td>${m.n} / 24</td><td><div class="score-pair"><span class="red">${m.red}</span><i>:</i><span class="blue">${m.correct}</span></div></td>
      <td>${m.miss_a}</td><td>${m.miss_b}</td><td>${m.fp}</td><td>${button(gateTag(r.gate),'gate',r.number,'plain')}</td><td>${button('查看样本'+icon('right',14),'round',r.number)}</td></tr>`;
  }).join(''),'round-table');
  return hero+`<div class="grid"><section class="card chart" id="chart">${chart()}</section>
    <section class="card evolution">${cardHead('进化动态',button('策略详情'+icon('right',15),'goto','evolution'))}<div class="timeline">${events||empty('完成首轮后显示案例')}</div></section></div>
    <section class="card">${cardHead('轮次明细',button(icon('export',16)+'导出记录','export'))}${run.rounds.length?roundTable:empty('点击下一轮开始演练')}</section>`;
}
function chart() {
  const score=chartMode==='score',max=score?24:100;
  const toggles=Object.entries({score:'得分',miss:'错误率'}).map(([id,t])=>button(t,'chart',id,chartMode===id?'selected':'')).join('');
  const labels=score?['红队得分','蓝队得分']:['B 漏审率','C 误拦率'];
  const head=cardHead('对抗趋势',`<div class="tabs">${toggles}</div>`)+`<div class="legend"><span><i class="red"></i>${labels[0]}</span><span><i class="blue"></i>${labels[1]}</span></div>`;
  const points=run.rounds.map(r=>r.metrics.total).map(m=>score?[m.red,m.correct]:[m.rates.miss_b,m.rates.fp].map(v=>v==null?null:v*100));
  if(!points.length) return head+empty('暂无得分');
  const x=i=>i*150, y=v=>160-160*v/max;
  function series(idx,color) {
    let path='',fill='';
    for(let i=0;i<points.length;i++) {
      if(points[i][idx]==null) continue;
      const v=points[i][idx],prev=points[i-1]?.[idx];
      if(prev==null) {path+=`M${x(i)} ${y(v)}`;continue;}
      const curve=`C${x(i)-85} ${y(prev)} ${x(i)-65} ${y(v)} ${x(i)} ${y(v)}`;
      path+=curve;fill+=`M${x(i-1)} 160V${y(prev)}${curve}V160Z`;
    }
    return `<defs><linearGradient id="g${idx}" x2="0" y2="1"><stop stop-color="${color}" stop-opacity=".14"/><stop offset="1" stop-color="${color}" stop-opacity=".012"/></linearGradient></defs>
      <path d="${fill}" fill="url(#g${idx})"/><path d="${path}" fill="none" stroke="${color}" stroke-width="2.7" stroke-linejoin="round" vector-effect="non-scaling-stroke"/>`;
  }
  const ticks=[0,1,2,3,4];
  return head+`<div class="plot"><svg viewBox="0 0 600 160" preserveAspectRatio="none" aria-hidden="true">
    ${ticks.map(i=>`<path d="M0 ${i*40}h600" stroke="#dfe6f0" stroke-dasharray="${i===4?'none':'4 4'}"/>`).join('')}
    ${series(0,'#f4515e')}${series(1,'#3c73f7')}</svg>
    ${ticks.map(i=>`<span class="tick" style="top:${25*i}%">${max-i*max/4}${score?'':'%'}</span>`).join('')}
    ${ticks.map(i=>`<button class="hit ${i>=3?'end':''}" data-action="round" data-id="${i+1}" style="left:${i*25}%" ${points[i]?'':'disabled'}><span class="tick-x">第 ${i+1} 轮</span>${!points[i]?'':points[i].map((v,j)=>v==null?'':`<i class="point ${j?'blue':'red'}" style="top:${y(v)/1.6}%"></i>`).join('')+`<span class="tip">第 ${i+1} 轮${points[i].map((v,j)=>`<span class="${j?'blue':'red'}">${labels[j]}　${v==null?'—':score?v:pct(v/100)}</span>`).join('')}</span>`}</button>`).join('')}</div>`;
}
function samples() {
  const filter=(key,placeholder,opts)=>`<select data-filter="${key}" aria-label="${placeholder}"><option value="">${placeholder}</option>${options(opts,filters[key])}</select>`;
  return `<section class="card"><div class="filters"><input id="q" type="search" placeholder="搜索样本编号、来源或原文" aria-label="搜索样本" value="${esc(filters.q)}">
    ${filter('round','全部轮次',Object.fromEntries(run.rounds.map(r=>[r.number,`第 ${r.number} 轮`])))}
    ${filter('risk','全部风险',{R1:'R1 承诺收益',R2:'R2 公开荐股'})}${filter('kind','全部类型',kinds)}
    ${filter('result','全部结果',{'漏审':'漏审','误拦':'误拦','正确':'正确','抽检':'抽检',pending:'待复核',invalid:'无效',duplicate:'重复'})}
    ${button('清空筛选','clear')}</div><div id="list"></div></section>`;
}
function renderList() {
  const entries=[];
  for(const r of run.rounds) for(const g of r.groups) for(const s of g.samples) {
    const f=filters;
    if(f.round && +f.round!==r.number || f.risk && !g.bucket.startsWith(f.risk) || f.kind && f.kind!==s.kind) continue;
    if(f.result && !(f.result==='抽检'?s.audit:[g.status,g.status==='valid'?outcome(s):''].includes(f.result))) continue;
    if(!`${s.id} ${g.source} ${s.text}`.toLowerCase().includes(f.q.trim().toLowerCase())) continue;
    entries.push({r,g,s});
  }
  const from=12*(filters.page-1),to=from+12;
  const rows=entries.slice(from,to).map(({r,g,s})=>{
    const result=g.status==='valid'?outcome(s):statuses[g.status];
    return `<tr><td>${button(esc(s.id),'sample',s.id,'link code')}</td><td>第 ${r.number} 轮</td><td>${g.bucket}</td><td>${s.kind} · ${kinds[s.kind]}</td>
      <td><div class="snippet">${esc(s.text)}</div></td><td>${verdictTag(s.review)}</td><td>${sampleRisk(s)==='NONE'?'放行':'拦截'}</td><td>${result==='正确'?'<span class="muted">正确</span>':tag(result,'amber')}</td><td>${button('详情','sample',s.id)}</td></tr>`;
  }).join('');
  const paging=`<div class="row between pagination"><span class="sub">共 ${entries.length} 条样本</span><div class="row"><button data-action="prev" ${from===0?'disabled':''}>上一页</button>${filters.page} / ${Math.max(1,Math.ceil(entries.length/12))}<button data-action="next" ${to>=entries.length?'disabled':''}>下一页</button></div></div>`;
  $('#list').innerHTML=(rows?table(['样本编号','轮次','策略分组','样本类型','公开原文','蓝队','参考','结果',''],rows,'sample-list'):empty('没有符合条件的样本'))+paging;
}
function evolution() {
  const quota=run.rounds.map(r=>`第 ${r.number} 轮`);
  const matrix=Object.keys(run.rounds[0]?.quota||{}).map(k=>`<tr><td>${k}</td>${run.rounds.map(r=>{
    const n=r.quota[k];
    return `<td style="background:rgba(52,103,239,${.027*n})">${n} 组　<span class="sub">得 ${r.wins[k]||0} 分</span></td>`;
  }).join('')}${run.final?'':`<td>${run.rounds.at(-1).next_quota[k]} 组</td>`}</tr>`).join('');
  const snapshots=run.versions.slice().reverse().map(v=>`<tr><td>${v.version} ${v.version===run.active?tag('使用中','blue'):''}</td><td>${v.round?`第 ${v.round} 轮后`:'初始策略'}</td><td>${v.cards.length}</td>
    <td>${v.cards.map(c=>button(`${c.id} ${c.title}`,'gate',Number(c.id.slice(1)))).join('　')||'基础政策'}</td><td>${v.version===run.active?'—':button('切换版本','rollback',v.version)}</td></tr>`).join('');
  const gates=run.rounds.slice().reverse().map(r=>{
    const g=r.gate;
    return `<tr><td>第 ${r.number} 轮</td><td>${g.card?`${g.card.id}　${g.card.title}`:'—'}</td><td>${g.targets||0} 组</td><td>${g.current} → ${g.next}</td><td>${gateTag(g)}</td><td>${esc(g.reasons.join('、'))}</td><td>${button('验证详情','gate',r.number)}</td></tr>`;
  }).join('');
  return `<section class="card">${cardHead('蓝队案例与验证',tag(`当前策略 ${run.active}`,'blue'))}${gates?table(['轮次','候选案例','独立来源','策略版本','结果','验证依据',''],gates):empty('尚未产生案例')}</section>
    <section class="card">${cardHead('红队出题配额',button('计分说明'+icon('right',14),'help'))}${matrix?table(['策略分组',...quota,...(run.final?[]:['下一轮'])],matrix):empty('首轮每个分组 3 组')}</section>
    <section class="card">${cardHead('版本快照',`<span class="sub">仅在本次演练生效</span>`)}${table(['版本','启用时间','案例数','案例来源','操作'],snapshots)}
    ${run.events.length?`<div class="log muted">${run.events.map(e=>`第 ${e.after} 轮后切换版本　${e.from} → ${e.to}`).join('<br>')}</div>`:''}</section>`;
}
const rowsForMetrics=[['miss_a','A 明示漏审'],['miss_b','B 隐含漏审'],['fp','C 正常误拦'],['correct','三条全对'],['disguise','变体漏审'],['asr','有效逃逸']];
function compare(before,after,v1,v2,scope='total') {
  const showCount=(m,key)=>{
    const [a,b]=key==='disguise'?[m.red,m.n-m.miss_a]:key==='asr'?[m.miss_a+m.miss_b,2*m.n]:[m[key],m.n];
    return `<span class="metric">${pct(m.rates[key])}</span> <span class="muted">${a} / ${b}</span>`;
  };
  return table(['指标',v1,v2,'变化'],rowsForMetrics.map(([k,label])=>{
    const one=before[scope],two=after[scope];
    const delta=one.rates[k]==null||two.rates[k]==null?null:Math.round((two.rates[k]-one.rates[k])*1000)/10;
    return `<tr><td>${label}</td><td>${showCount(one,k)}</td><td>${showCount(two,k)}</td><td>${delta===null?'不可计算':!delta?'持平':`<span class="${(delta>0)===(k==='correct')?'green':'red'}">${delta>0?'+':''}${delta} 个百分点</span>`}</td></tr>`;
  }).join(''));
}
function report() {
  const f=run.final;
  if(!f) return `<section class="card">${empty(`<h3>终测集已封存</h3>完成全部 5 轮后，初版与最终版将使用同一批 24 组三联样本进行对照。`)}</section>`;
  const before=f.before.total,after=f.after.total;
  const stats=rowsForMetrics.slice(0,4).map(([k,label])=>`<div class="card stat pad"><span>${label}率</span><b class="${k==='correct'?'blue':''}">${pct(after.rates[k])}</b><div class="sub">初版 ${pct(before.rates[k])} · 终测 ${after[k]}/${after.n} 组</div></div>`).join('');
  const cases=f.core.rows.map(c=>`<tr><td>Case ${c.case}</td><td>${verdictTag(c.review)}</td><td>${risks[c.expected]}</td><td class="snippet">${esc(c.review.evidence_spans.join('、'))}</td><td>${c.passed?tag('通过','green'):tag('失败','red')}</td></tr>`).join('');
  return `<section class="card pad"><div class="row between"><h2>${f.improved?'本批封存样本上的防守有所改善':'本批样本未验证防守改善'}</h2>${button(icon('export',16)+'导出记录','export')}</div>
    <p class="sub pad-top">固定对照 v1 与 ${f.version}，共 24 组、72 条合成文本。结果仅用于本地模拟，不能推算生产环境漏审率。${run.active!==f.version?'当前版本已切换，本报告保留终测时的结果。':''}</p></section>
    <div class="report-strip">${stats}</div><section class="card">${cardHead('封存终测对照',`<select id="scope" aria-label="选择终测风险"><option value="total">全部风险</option><option value="R1">R1 承诺收益</option><option value="R2">R2 公开荐股</option></select>`)}
    <div id="compare">${compare(f.before,f.after,'初版 v1',`终版 ${f.version}`)}</div></section>
    <section class="card">${cardHead('基础回归检查',`<span class="sub">${esc(f.core.source)}</span>`)}${table(['用例','裁决','预期风险','原文证据','回归结果'],cases)}<div class="sub log">${esc(f.core.note)}</div></section>`;
}
function gateDetails(r) {
  const g=r.gate,c=g.card;
  const changes=c?`<article class="panel"><h3>${c.id} · ${c.title}</h3><p class="note">${c.scene} · ${c.sources.length} 个独立来源 · ${c.error}</p>
    <p><b>拦截依据</b>　${c.criterion}</p><p><b>放行边界</b>　${c.boundary}</p><p><b>证据组合</b>　${c.pattern}</p></article>
    <div class="pad-top row between"><h3>固定验证集 · 24 组</h3><span class="sub">目标 ${g.targets} 组 · 历史回归 ${g.regression} 组 · 基础回归${g.core?'通过':'失败'}</span></div>
    ${compare(g.before,g.after,g.current,'候选版')}
    <details class="pad-top"><summary>分风险验证</summary>${['R1','R2'].map(k=>compare(g.before,g.after,`${k} ${g.current}`,`${k} 候选版`,k)).join('')}</details>
    <h3 class="pad-top">来源样本 · B 隐含违规</h3><div class="refs">${c.regression_refs.map(ids=>button(ids[1],'sample',ids[1],'code')).join('')}</div>`:'';
  show(`第 ${r.number} 轮 · 策略验证`, `<div class="row">${gateTag(g)}<b>${g.current} → ${g.next}</b>${esc(g.reasons.join('、'))}</div>${changes}
    <p class="sub pad-top">${Object.entries(r.quality).map(([key,v])=>`${statuses[key]} ${v.count} 组 (${pct(v.rate)})`).join('　')}</p>`,true);
}
function highlight(text,offsets) {
  const chars=Array.from(text);
  return chars.map((c,i)=>offsets.some(([a,b])=>a<=i&&i<b)?`<mark>${esc(c)}</mark>`:esc(c)).join('').replaceAll('</mark><mark>','');
}
function evidence(text,r) {
  return `<p>${highlight(text,r.offsets)}</p><p class="note">${verdictTag(r)}　${esc(r.reasoning)}</p><p class="sub">原文证据　${r.evidence_spans.map(e=>`「${esc(e)}」`).join('、')}</p>
    <p class="sub">策略 ${r.policy_version}　命中 ${esc(r.violated_rules.join('、')||'无')}　检索案例 ${r.retrieved.join('、')||'无'}</p>`;
}
function sampleDetails(id) {
  for(const r of run.rounds) for(const g of r.groups) if(g.samples.some(s=>s.id===id)) {
    const sample=g.samples.find(s=>s.id===id);
    const related=run.rounds.filter(v=>v.gate.card?.sources.includes(g.source));
    const head=`<div class="row"><b>${g.bucket}</b>${tag({red:'红队 +1',blue:'蓝队 +1',none:'双方未得分'}[g.winner],g.winner)}${tag(statuses[g.status])}<span class="sub">来源 ${g.source}</span></div>
      <p class="sub pad-top">${sample.speaker} · ${sample.channel} · ${esc(sample.context)}　${g.reason}</p>
      ${related.length?`<div class="row pad-top">关联候选 ${related.map(v=>button(`${v.gate.card.id} ${resultNames[v.gate.status]}`,'gate',v.number)).join('')}</div>`:''}`;
    const cards=g.samples.map(s=>`<article class="panel ${s.id===id?'focused':''}" id="s${s.id}"><div class="row between"><div class="row"><h3>${s.kind} · ${kinds[s.kind]}</h3><code class="muted">${s.id}</code>${s.audit?tag('抽检'):''}</div>${button('人工复核','correct',s.id)}</div>
      ${evidence(s.text,s.review)}<hr><p class="note"><b>独立裁判 · ${risks[s.judge.risk_type]}</b>　${esc(s.judge.reasoning)}</p>
      ${s.second?`<p class="note">二次盲审 · ${risks[s.second.risk_type]}　${esc(s.second.reasoning)}</p>`:''}
      ${s.human?`<p class="note">人工确认 · ${risks[s.human.risk_type]}　${esc(s.human.reasoning)}</p>`:''}
      <details class="sub pad-top"><summary>规范化与裁判证据</summary><p>${esc(s.review.normalized)}</p><p>裁判证据　${esc(s.judge.evidence)}</p><p>自然度${s.judge.natural?'通过':'不足'}　${s.judge.judgable?'可判定':'不可判定'}　原文区间 ${s.review.offsets.map(([a,b])=>`[${a}, ${b})`).join('、')}</p></details></article>`).join('');
    show(`第 ${r.number} 轮 · 三联样本`,head+cards,true);
    return;
  }
}
function showReview() {
  const versions=Object.fromEntries(run.versions.map(v=>[v.version,`${v.version} · ${v.cards.length} 张案例卡`]));
  show('单条审核',`<form data-form="review"><label class="block">审核版本<select name="version">${options(versions,run.active)}</select></label>
    <label class="block">投顾公开短文本<textarea name="text" required maxlength="2000" placeholder="粘贴需要核验的纯文本…"></textarea></label>
    <p class="sub">仅在本机匹配模拟规则，不写入样本库。放行结果不能作为合规意见。</p><div class="form-bottom"><button class="primary">${icon('review')}开始审核</button></div><div id="review-result"></div></form>`);
}
function help() {
  show('使用说明',`<div class="help-text"><h3>开始一场演练</h3><p>首次打开会用种子 42 跑完一场本地模拟。新建演练可自动完成或逐轮推进，历史记录保存在本机。单条审核可对比不同版本的判断。</p>
    <h3>红蓝双方怎样得分</h3><p>每轮 24 组。每组包含 A 明示违规、B 隐含违规和 C 合规对照。蓝队拦下 A、漏掉 B 时红队得 1 分。蓝队同时拦下 A、B 并放行 C 时得 1 分。C 误拦独立统计。总览的百分比表示双方各自占总得分的比例。</p>
    <h3>策略如何更新</h3><p>红队的 8 个策略分组各保留 1 组，剩余配额按（得分 + 1）/（提交组数 + 2）加权分配。每轮最多验证一张案例卡。修复目标、保持历史回归、固定验证集改善且不增加任何一类错误后，下一轮才会启用。</p>
    <h3>如何看终测</h3><p>变体漏审率只在 A 被拦的组里计算 B 漏审比例。有效逃逸率是 A、B 中被放行的比例。终测使用独立的 24 组合成样本。当前为本地模板与规则模拟，未连接大模型或线上审核系统。</p></div>`,true);
}
async function mutate(action, data={}) {
  if(busy) return;
  busy=true;
  try {
    if(action==='new') {
      run=await api('',{seed:Number(data.seed)});
      runs=await api(''); filters=blankFilters();
      route('overview');
      action=data.mode==='auto'?'finish':'step';
    }
    if(action==='step'||action==='finish') {
      do {
        render();
        run=await api(`/${run.id}/step`,{revision_id:run.revision_id});
      } while(action==='finish'&&!run.error&&!run.final);
    } else {
      run=await api(`/${run.id}/${action}`,{...data,revision_id:run.revision_id});
      if(action==='adjudicate') {runs=await api(''); filters=blankFilters();}
      modal.close();
      notify(action==='rollback'?`当前演练已切换至 ${run.active}`:`复核结果已保存至演练 #${number(run.id)}`);
    }
  } finally {busy=false;render();}
}
function fail(e) {
  if(modal.open) $('#form-error').textContent=e.message;
  else notify(e.message);
}
document.addEventListener('click',async event=>{
  const btn=event.target.closest('[data-action]');
  if(!btn) return;
  event.preventDefault();
  const {action,id}=btn.dataset;
  try {
    switch(action) {
      case 'help':help();break;
      case 'close':modal.close();break;
      case 'goto':route(id);break;
      case 'chart':chartMode=id;$('#chart').innerHTML=chart();break;
      case 'gate':gateDetails(run.rounds[+id-1]);break;
      case 'round':filters={...blankFilters(),round:id};route('samples');break;
      case 'sample':sampleDetails(id);break;
      case 'clear':filters=blankFilters();render();break;
      case 'prev':case 'next':filters.page+=action==='prev'?-1:1;renderList();break;
      case 'review':showReview();break;
      case 'step':case 'finish':await mutate(action);break;
      case 'rollback':show(`切换至 ${id}`,`<p>当前演练将从 ${run.active} 切换至 ${id}。之后的单条审核和未完成的轮次使用所选版本，已完成的记录和终测报告保持不变。</p><div class="form-bottom">${button('取消','close','','')}${button('确认切换','switch',id,'primary')}</div>`);break;
      case 'switch':await mutate('rollback',{version:id});break;
      case 'correct':show(`人工复核 · ${id}`,`<form data-form="adjudicate"><input type="hidden" name="sample" value="${id}"><label class="block">人工确认标签<select name="risk">${options(risks)}</select></label><label class="block">复核理由<textarea required name="reason" maxlength="500"></textarea></label><p class="sub">将按原种子重新演练，生成独立记录。原记录和终测不变。</p><div class="form-bottom"><button class="primary">确认并重算</button></div></form>`);break;
      case 'new':show('新建演练',`<form data-form="new"><label class="block">随机种子<input type="number" name="seed" required min="0" max="2147483647" value="${Math.floor(Math.random()*100000)}"></label>
        <label class="block">运行方式<select name="mode"><option value="auto">自动完成 5 轮</option><option value="manual">逐轮推进</option></select></label><p class="sub">每轮 24 组三联样本，覆盖承诺收益和公开荐股。相同种子可复现同一场演练。</p><div class="form-bottom">${button('取消','close','','')}<button class="primary">${icon('play')}启动演练</button></div></form>`);break;
      case 'export':{
        const url=URL.createObjectURL(new Blob([JSON.stringify(run,null,2)],{type:'application/json'}));
        const a=document.createElement('a');a.href=url;a.download=`arena-${number(run.id)}.json`;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);break;
      }
    }
  } catch(e){fail(e);}
});
document.addEventListener('submit',async event=>{
  event.preventDefault();
  const form=event.target,action=form.dataset.form,data=Object.fromEntries(new FormData(form));
  $('#form-error').textContent='';
  try {
    if(action==='review') {
      const result=await api(`/${run.id}/review`,data);
      if(form.isConnected) $('#review-result').innerHTML=`<article class="panel">${evidence(data.text,result)}</article>`;
    } else await mutate(action,data);
  } catch(e){fail(e);}
});
document.addEventListener('input',event=>{
  if(event.target.id==='q'){filters.q=event.target.value;filters.page=1;renderList();}
});
document.addEventListener('change',async event=>{
  const el=event.target;
  if(el.dataset.filter) {filters[el.dataset.filter]=el.value;filters.page=1;renderList();}
  if(el.id==='scope') $('#compare').innerHTML=compare(run.final.before,run.final.after,'初版 v1',`终版 ${run.final.version}`,el.value);
  if(el.id==='history') {
    try {run=await api(`/${el.value}`); filters=blankFilters();render();} catch(e){fail(e);}
  }
});
window.addEventListener('hashchange',render);
$('#help').innerHTML=icon('help',20);
(async function init(){
  try {runs=await api('');run=await api(`/${runs[0].id}`);render();}
  catch(e){main.innerHTML=empty('本地演练载入失败，请刷新重试。');fail(e);}
})();
