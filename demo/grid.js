const signalLabels={exit:'只看退出码',externalBudget:'再看外加预算',counts:'再看状态数量',exitAndBudget:'退出码＋预算',exitAndTime:'退出码＋时间',both:'具名预算与时间'}
const widths={exit:117,externalBudget:117,counts:250,exitAndBudget:167,exitAndTime:214,both:270}
const tuples=db.grid.rows
const resultText={V:'违反',U:'未定',S:'满足'}
const fen=v=>v==null?'未知':(v/100).toFixed(2)
const labelFor=pair=>'预算'+resultText[pair[0]]+' · 时间'+resultText[pair[1]]
const rowLabel=r=>`预算 ${fen(r.inputs[0])} 元，首票 ${fen(r.inputs[1])}，次票 ${fen(r.inputs[2])}，开始 ${r.inputs[3]??'未知'}`
const axes=[0,1,2,3].map(i=>[...new Set(tuples.map(r=>r.inputs[i]))])
const gridIndex=inputs=>tuples.findIndex(r=>r.inputs.every((v,i)=>v===inputs[i]))
let at=gridIndex([8000,8000,1,'11:00']),mode='exit',predictions=[]
function createMatrix(){
  $('#features').innerHTML=Object.entries(signalLabels).map(([id,title])=>`<button data-feature="${id}">${title}</button>`).join('')
  let content='<div class="axis-title">预算 / 首票</div>'
  for(const price of axes[2])content+=`<div class="headcell">次票 ${fen(price)}</div>`
  tuples.forEach((r,i)=>{
    if(i%30===0)content+=`<div class="axis">${fen(r.inputs[0])}<span>/</span>${fen(r.inputs[1])}</div>`
    content+=`<button class="dot ${Math.floor(i/6)%2?'':'group'}" data-i="${i}" tabindex="-1"></button>`
  })
  $('#matrix').innerHTML=content
  $('#matrix').addEventListener('click',event=>{
    const b=event.target.closest('.dot')
    if(b)choose(Number(b.dataset.i),false)
  })
  $('#matrix').addEventListener('keydown',event=>{
    const delta={ArrowUp:-30,ArrowDown:30,ArrowLeft:-1,ArrowRight:1,Home:-at,End:269-at}[event.key]
    if(delta===undefined)return
    event.preventDefault()
    choose(Math.min(269,Math.max(0,at+delta)),true)
  })
  const titles=['预算 / 元','首票 / 元','次票 / 元','第二场开始']
  $('#selectedGrid').innerHTML=`<div class="selectors">${axes.map((list,i)=>`<label>${titles[i]}<select data-axis="${i}">${list.map((x,n)=>`<option value="${n}">${i===3?(x??'未知'):fen(x)}</option>`).join('')}</select></label>`).join('')}</div><div id="pairInfo" aria-live="polite"></div>`
  all('[data-axis]').forEach(el=>el.addEventListener('change',()=>{
    const values=all('[data-axis]').map((s,i)=>axes[i][Number(s.value)])
    choose(gridIndex(values),false)
  }))
}
function choose(index,focus){
  const dots=all('.dot')
  dots[at].setAttribute('aria-pressed','false');dots[at].tabIndex=-1
  at=index
  const selected=dots[at]
  selected.setAttribute('aria-pressed','true');selected.tabIndex=0
  if(focus)selected.focus({preventScroll:true})
  const r=tuples[at], guess=predictions[at], real=r.budget+r.time, correct=real===guess
  all('[data-axis]').forEach((s,i)=>s.value=String(axes[i].indexOf(r.inputs[i])))
  $('#pairInfo').innerHTML=`<div class="receipt-inline"><strong>退出 ${r.exit}</strong><span>实际 · ${labelFor(real)}</span><span class="${correct?'good':'wrong'}">${correct?'✓ 同组猜中':'✕ 同组会猜 '+labelFor(guess)}</span></div><div id="histogram">满足 ${r.nS} · 违反 ${r.nV} · 未定 ${r.nU} · 另有一项不适用</div>`
  $('#twin').innerHTML=(mode==='counts'&&index===gridIndex([8000,8000,0,'10:59'])?'换到超支一分钱':'换到重叠一分钟')+' <span aria-hidden="true">⇄</span>'
}
$('#twin').addEventListener('click',()=>{
  const early=gridIndex([8000,8000,0,'10:59'])
  const expense=gridIndex([8000,8000,1,'11:00'])
  const target=mode==='counts'&&at===early?expense:early
  changeSignal('counts')
  choose(target,false)
})
function changeSignal(next){
  mode=next
  const keys=db.grid.bounds[mode].fields, groups=new Map()
  const groupOf=r=>keys.map(k=>r[k]).join('|')
  for(const r of tuples){
    const where=groupOf(r), t=r.budget+r.time
    if(!groups.has(where))groups.set(where,{})
    const hist=groups.get(where)
    hist[t]=(hist[t]||0)+1
  }
  const top=new Map([...groups.entries()].map(([k,hist])=>[k,Object.keys(hist).sort((a,b)=>hist[b]-hist[a]||a.localeCompare(b))[0]]))
  predictions=tuples.map(r=>top.get(groupOf(r)))
  let score=0
  all('.dot').forEach((b,i)=>{
    const r=tuples[i],pair=r.budget+r.time, ok=predictions[i]===pair
    score+=Number(ok)
    b.classList.toggle('missed',!ok)
    const label=`${rowLabel(r)}。${labelFor(pair)}。${ok?'猜中':'猜错'}`
    b.setAttribute('aria-label',label);b.title=label
    b.setAttribute('aria-pressed',String(i===at))
  })
  if(score!==db.grid.bounds[mode].best||score!==widths[mode]) throw Error('Grid totals disagree')
  all('[data-feature]').forEach(b=>b.setAttribute('aria-pressed',String(mode===b.dataset.feature)))
  const hints={
    exit:'退出 1 不能说明哪一项违反。',
    externalBudget:'外加预算均不适用，分组没有变化。',
    counts:'有 107 份的状态数量一致，分不清是时间还是预算违反。',
    exitAndBudget:'只给预算，可能漏看同一份行程里的时间冲突。',
    exitAndTime:'时间满足也可能已经超支。',
    both:'目标就是这两项。交通仍然全部未定。'
  }
  $('#scoreboard').innerHTML=`<div class="frac">${score}<small> / 270</small></div><p>${groups.size} 组，<b>至少错 ${270-score} 份</b>。${hints[mode]}</p>`
  choose(at,false)
}
