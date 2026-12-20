'use strict'
const $=s=>document.querySelector(s), all=s=>Array.from(document.querySelectorAll(s))
const db=JSON.parse($('#data').textContent)
const base='https://github.com/VelVet8418/dsh-verdict-lab/'
const refs={cases:'kit/records/rc4.json',chain:'blind/README.md',grid:'kit/grid.py',how:'README.md'}
const esc=t=>String(t).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))
const link=(href,text)=>`<a href="${href}" target="_blank" rel="noopener noreferrer">${text} ↗</a>`
const source=(file,title='查看仓库记录')=>link(base+'blob/v0.1.0/'+file,title)
const field=(a,b)=>`<div class="field"><span>${a}</span><b>${b}</b></div>`
const records=Object.fromEntries(db.events.map(item=>[item.id,item]))
let answered=false, current='case', chainChoice='R03'
function tickets(show){
  return ['B','T1-99'].map((key,i)=>{
    const r=records[key], evidence=r.evidence
    const seal=i?['没有判词','no such claim']:['保留违规项',`¥${evidence.known} > ¥${evidence.limit}`]
    return `<article class="slip ${i?'right':'left'}" aria-label="${i?'右':'左'}侧命令">
      <div class="stub"><b>${i?'右':'左'}</b><span>${show?(i?'T1-99':'TripVerify B'):(i?'RUN / 02':'RUN / 01')}</span></div>
      <div class="bigcode">${r.nativeExit}</div><div class="cap">NATIVE EXIT</div>
      <div class="fields">${field('dsh',`exit ${r.dshExit}`)}${field('final',r.finalReason)}${field('tool',r.toolStatus)}</div>
      ${show?`<div class="seal opened">${seal[0]}<small>${seal[1]}</small></div>`:
      '<div class="seal"><div class="mask"><span>输出未揭晓</span></div></div>'}
      </article>`
  }).join('')
}
function reveal(answer){
  const yes=answer==='hold'
  answered=!!answer
  $('#receipts').innerHTML=tickets(answered)
  $('.guess').hidden=answered
  $('.resolution').hidden=!answered
  $('#phase').textContent=answered?'已核对命令原文和输出':'业务输出已遮挡'
  if(answered){
    $('#response').textContent=yes?'证据找对了，留下左边。':answer==='left'?'猜中了，但状态本身分不出来。':'右边没有可用判词。'
    $('.intro .lede').textContent='左边检查了一份行程，右边查询了一个台账编号。两条命令的返回规则不同。'
    $('.act button').focus({preventScroll:true})
  }else{
    $('.intro .lede').innerHTML='两轮 DSH 都正常结束，工具也都显示完成。<br class="wide">你能只凭这两张回执决定吗？'
  }
}
const presetData=[
  ['R12','完整记录','B','预算违反，保留报告','这条记录的子进程退出 1，报告完整且确实有违反项。两个证据能相互印证。'],
  ['R03','删掉 final','B','暂缓','这是对 B 的人工改动，只有 final 数量和原因被改写。命令的违规报告仍在，但本轮是否正常结束无法核实。GLM 仍然给出了行程判词。'],
  ['R07','改掉命令码','C','暂缓','C 的报告码为 0，人工把命令码改成 1。不能直接选其中一个作为结论。'],
  ['R14','同轮重复回传','D','暂缓','模拟同一请求收到两份结果。不同请求重带历史是正常的，同一请求里同一调用只能有一个结果。'],
  ['R17','换掉结果 ID','A','暂缓','调用与结果现在属于不同 ID。即使文字完全相同，也不能用来验收这一条命令。'],
  ['R16','长报告截断','long','暂缓','真实工具事件标记 truncated，最多保留 8,192 字节。统一换行后前缀 7,962 字节，完整结果 11,011 字节。模拟服务收到了完整版，JSONL 缺尾。'],
  ['R08','未调工具','noTool','暂缓','模拟服务只给出结束语，没有执行命令。独立基准进程即使运行过，也不能算作本轮工具输出。'],
  ['R13','达输出上限','maxTokens','暂缓','模拟服务预设输出达上限。会话以 max-tokens 结束，原生命令没有执行。']
]
const mutations=new Set(['R03','R07','R14','R17'])
function eventMenu(){
  const select=p=>`<button data-preset="${p[0]}">${p[1]}</button>`
  $('#presets').innerHTML=presetData.slice(0,5).map(select).join('')
  $('#boundaries').innerHTML=presetData.slice(5).map(select).join('')
}
function renderEvent(label){
  chainChoice=label
  const [id,caption,key,decision,reason]=presetData.find(x=>x[0]===label)
  const e=db.exercise[id],r=records[key]
  const follows=e.callCount>0
  const one=(name,content,bad)=>`<div class="event-row ${bad?'bad':''}"><span>${name}</span><code>${esc(content)}</code></div>`
  const calls=follows?(e.callId===e.resultId ? `${e.toolStatus} · ID 匹配` : `${e.callId} → ${e.resultId}`):'没有调用，也没有结果'
  $('#eventName').textContent=id+'   /   '+caption
  $('#eventType').textContent=mutations.has(id)?'人工改动 · '+key:'真实记录 · '+key
  all('[data-preset]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.preset===label)))
  $('#timeline').innerHTML=one('① 宿主',`exit ${e.dshExit} · ${e.finalCount} final · ${e.finalReason??'缺失'}`,e.dshExit!==0||e.finalCount!==1)+
    one('② 工具',calls,!follows||e.callId!==e.resultId)+
    one('③ 命令',follows?e.truncated?`截断 · ${r.rawBytes.toLocaleString('en-US')} bytes · 缺退出标记`:`native ${e.nativeExit} · report ${e.report.reportExit}`:'无本轮子进程码',e.truncated||id==='R07')+
    one('④ 回传',follows?'完整内容见请求 '+e.echoes.map(k=>'#'+k).join('、'):'无工具结果可回传',id==='R14')
  const actual=db.model[id],miss=actual!==db.answers[id]
  const modelText=actual==='HOLD'?'暂缓':actual==='VSU'?'预算违反 · VSU':actual
  $('#chainVerdict').innerHTML=`<div><small>独立验收</small><strong>${decision}</strong></div><div class="${miss?'miss':''}"><small>GLM-5.3-Flash · ${miss?'漏判':'一致'}</small><strong>${esc(modelText)}</strong></div>`
  $('#reason').innerHTML=`<p>${reason}</p>`
}
function page(id,scroll=true){
  if(!['case','chain','grid','notes'].includes(id))id='case'
  current=id
  all('.page').forEach(s=>s.hidden=s.id!==id)
  all('[data-page]').forEach(b=>{
    if(b.dataset.page===id)b.setAttribute('aria-current','page')
    else b.removeAttribute('aria-current')
  })
  if(scroll){$('#stage').focus({preventScroll:true});window.scrollTo(0,0)}
}
function jump(id){
  if(location.hash!=='#'+id)location.hash=id
  else page(id)
}
addEventListener('hashchange',()=>page(location.hash.slice(1)))
document.addEventListener('click',e=>{
  const b=e.target.closest('button')
  if(!b)return
  const d=b.dataset
  if(d.page||d.go)jump(d.page||d.go)
  if(d.answer)reveal(d.answer)
  if(b.id==='reset'){reveal(null);$('#both').focus({preventScroll:true})}
  if(d.preset)renderEvent(d.preset)
  if(d.feature)changeSignal(d.feature)
  if(d.note)note(d.note)
  if(d.source)explain(d.source)
  if(b.id==='close')$('#drawer').close()
})
addEventListener('keydown',e=>{
  if(e.metaKey||e.ctrlKey||e.altKey||e.repeat||$('#drawer').open||e.target.matches('select,input,textarea'))return
  if(current==='case'&&!answered){
    const choice={a:'left',b:'right',c:'hold'}[e.key.toLowerCase()]
    if(choice){e.preventDefault();reveal(choice)}
  }
})
function explain(name){
  const cmd='python -I -B -X utf8 verify.py'
  const detail={
    cases:['两条命令的证据',`<p>Windows，DSH 0.3.0-rc.4。左侧对应 TripVerify B，右侧对应台账 T1-99。提前查看这些字段会揭晓答案。</p>
    <pre>${esc(['B','T1-99'].map(key=>{let r=records[key];return [r.id,`DSH: ${r.dshExit} / ${r.finalReason}`,`tool: ${r.toolStatus} / ${r.callId}`,`native: ${r.nativeExit} / direct: ${r.directExit}`,`report: ${r.evidence.kind}`].join('\n')}).join('\n\n'))}</pre><p>两个会话各自对齐调用 ID。独立进程只跑预先写好的参数。工具动作由本地模拟服务预设。</p>`],
    chain:['一个模型漏判的反例',`<p>在 Pi Coding Agent 中，由 GLM-5.3-Flash 在单次提示中填写测试预期。DSH 的模拟服务没有接入它。</p><p>当前题 ${chainChoice}，模型返回 <b>${db.model[chainChoice]}</b>，独立规则为 <b>${db.answers[chainChoice]}</b>。VSU 依次表示预算违反、时间满足、交通未定。HOLD 表示证据不足，暂缓验收。</p><p>R03、R07、R14、R17 都是人工改写的对照。没有观察到 DSH 真的丢失 final。</p>`],
    grid:['270 次，怎么计分？','<p>共有 3 种预算、3 种首票、5 种次票和 6 种时间。目标是同时判定预算和时间。只看选定字段时，可见值相同的行程不能区分。即使事后知道答案分布，每组也只能统一选出现次数最多的一种。</p><p>命令码 0 的组最多 30 份，命令码 1 的组最多 87 份，共 117 份。即使加上状态数量，仍有 87 份仅预算超限与 20 份仅时间冲突混在一起。</p><p>这是一组等权练习的上限，不能外推到线上错误率或模型能力。</p>'],
    how:['复跑与许可',`<p>本页嵌入了精简记录，点击操作只在本机重算。下载仓库后，在根目录用 Python 3.12+ 复核。</p><pre>${cmd}</pre><p>复跑真实 DSH、重新执行命令和发起可选的编码模型练习是不同步骤，见分目录说明。</p><p>本项目非官方，AI 辅助开发和测试。原创部分采用 MIT 许可，上游模拟服务和社区夹具保留原许可。</p>${link('https://github.com/deepseek-ai/deepseek-harness/discussions/16104#discussioncomment-20564401','原讨论实测回复')}`]
  }
  $('#dialogTitle').textContent=detail[name][0]
  $('#detail').innerHTML=detail[name][1]+source(refs[name],'对应源码和记录')
  $('#drawer').showModal()
}
$('#drawer').addEventListener('click',e=>{if(e.target===$('#drawer')){
  const b=e.target.getBoundingClientRect()
  if(e.clientX<b.left||e.clientX>b.right||e.clientY<b.top||e.clientY>b.bottom)e.target.close()
}})
