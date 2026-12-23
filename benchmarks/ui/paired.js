function paired() {
  const pack = data.paired[pairHost]
  const summary = pack.summary
  const w = pairHost==='win32'
  const metric = summary[pairField]
  const size = pairField==='storedBytes'
  const short = x=>size?n(x/1024,1):n(x/1000,3)
  const unit = size?'KiB':'s'
  const label = {
    turnsMs:t('执行时间','Execution'),totalMs:t('全程','End to end'),storedBytes:t('落盘大小','Stored size')
  }
  const smaller = metric.reductionPct>0
  const desc = size ? t('文件增幅','increase in stored size') : pairField==='turnsMs' ?
    t('执行降幅','drop in execution time') : t('全程降幅','drop in total time')
  const pairs = []
  for (let i=0;i<16;i+=2) {
    const order=pack.compare.slice(i,i+2)
    const [a,b]=order[0].variant==='before'?order:[order[1],order[0]]
    pairs.push({id:a.pair,order:a===order[0]?'AB':'BA',a,b,x:a.report?.[pairField],y:b.report?.[pairField]})
  }
  const values=pairs.flatMap(r=>[r.x,r.y]).filter(Number.isFinite)
  const scale=size?1024:1000
  const low=Math.floor(Math.min(...values)/scale*10)/10*scale
  const high=(Math.floor(Math.max(...values)/scale*10)+1)/10*scale
  const xp=v=>pct(v-low,high-low)
  const plot=pairs.map(r=>{
    const complete=r.a.report&&r.b.report
    const lower=complete&&r.y<r.x
    const ax=complete?xp(r.x):'', bx=xp(r.y)
    let line='<span class="pair-scale">'
    if(complete) line+='<i class="connector" style="left:'+xp(Math.min(r.x,r.y))+';width:'+pct(Math.abs(r.x-r.y),high-low)+'"></i><i class="dot-old" style="left:'+ax+'"></i>'
    else line+='<span class="unmatched">'+tag(r.a.status)+'</span>'
    line+='<i class="dot-new" style="left:'+bx+'"></i></span>'
    return '<button data-pair="'+r.id+'" type="button" class="pair-line grid-row '+(complete?(lower?'good':'warn'):'neutral')+
      '" aria-pressed="'+(chosen===r.id)+'"><span>'+numbered(r.id)+' <small>'+r.order+'</small></span>'+
      '<span>'+(complete?short(r.x):'—')+'</span>'+line+'<span>'+short(r.y)+'</span><strong>'+
      (complete?(lower?'−':'+')+n(Math.abs(100*(r.y-r.x)/r.x),size?3:2)+'%':t('缺对','Partial'))+'</strong></button>'
  }).join('')
  const phase = metric.saved
  const winNotes = t('A 在第 5 对触发 40 秒场景上限，第 8 对触发 15 秒初始化超时。两次 B 的完成值仍在图中，均未纳入配对变化。','A hit the 40 s profile limit in pair 5 and the 15 s initialization limit in pair 8. Both B results are visible but excluded from paired changes.')
  const linuxNotes = t('16 个进程都完成了 100 轮、800 次读取。两种顺序的执行时间都在 4 对中有 4 对更短。','All 16 workers completed 100 turns and 800 reads. Execution was shorter in all four pairs in each order.')
  const intro = t('把不超过 8 KiB 的会话帧改为同步压缩，原版 A 和候选 B 都开启帧校验，沿用相同的落盘步骤和路径解析候选。两边使用同一套本地脚本模型。',
    'B encodes session frames of at most 8 KiB synchronously. A uses the original encoder. Both enable checksums and use the same durability steps, resolver candidate and local scripted model.')
  const value='<em>'+n(Math.abs(metric.reductionPct),size?3:2)+'%</em>'
  page.innerHTML='<div class="toolbar">'+pairTopics(false)+buttonGroup('pair-host',t('配对机器','Pair host'),machines,pairHost)+
    '<span class="label">'+t('独立诊断 · 不参与计分','Diagnostic only · separate from scores')+'</span></div>'+
    '<h1 class="title">'+t('小帧压缩，'+desc+'中位数 '+value,value+' median '+desc)+'</h1>'+
    '<p class="intro">'+intro+'</p><div class="topline">'+buttonGroup('pair-field',t('比较指标','Metric'),Object.entries(label),pairField)+
    '<div class="legend"><span><i class="dot-old"></i>A '+t('异步压缩','Async')+'</span><span><i class="dot-new"></i>B '+t('候选','Candidate')+'</span></div></div>'+
    '<div class="pair-caption"><strong>'+summary.complete+'/8 '+t('完整配对','complete pairs')+'</strong><span>'+metric.lower+'/'+summary.complete+' '+(size?t('更小','smaller'):t('更快','faster'))+
    '</span><span>'+t('差值中位数 B − A ','Median B − A ')+(smaller?'−':'+')+n(Math.abs(phase),size?1:2)+(size?' B':' ms')+'</span></div>'+
    '<div class="pair-plot"><div class="pair-line pair-axis"><span>'+t('顺序','Order')+'</span><span>A / '+unit+'</span><span><b>'+short(low)+'</b><b>'+short(high)+'</b></span><span>B / '+unit+'</span><span>'+t('变化','Change')+'</span></div>'+
    plot+'</div><div id="pair-focus" aria-live="polite"></div>'+
    '<p class="foot">'+(w?winNotes:linuxNotes)+' '+t('横轴局部放大。图中为 B 相对 A 的变化，每对先求百分比，再取中位数。选择任一行查看明细。','The axis is zoomed. Changes are (B − A) / A, then summarized by their median. Select a row for detail.')+'</p>'+
    '<div class="lab-note risk">'+t('在两个环境中，同步压缩都增加了 32 路突发请求的回调等待中位数。继续使用原默认值。',
      'In both environments, median callback delay rose during 32-way bursts. Keep the original default.')+
      ' '+jump('benchmarks/replay',t('方案和复跑命令','Plan & replay'))+'</div>'+
    '<section class="section">'+stagesView(pack)+'</section>'+
    '<section class="section">'+lagView(pack)+'</section>'+
    '<section class="section" id="bursts">'+burstView()+'</section>'+
    '<p class="foot"><a href="#history">'+t('重开历史的两组独立实验','Two separate history replays')+'</a></p>'+
    '<p class="foot"><a href="#boot">'+t('另看路径解析与 SDK 启动对照','Explore resolver and SDK launch trials')+'</a></p>'
  bind('pair-host',v=>{pairHost=v;paired()})
  bind('pair-field',v=>{pairField=v;paired()})
  function renderBurstWidth() {
    bind('burst-width',v=>{
      burstWidth=Number(v)
      by('bursts').innerHTML=burstView()
      renderBurstWidth()
    })
  }
  renderBurstWidth()
  function focus(id) {
    chosen=id
    const r=pairs[id-1]
    page.querySelectorAll('[data-pair]').forEach(b=>b.setAttribute('aria-pressed',String(Number(b.dataset.pair)===id)))
    const rows=[r.a,r.b].map((x,i)=>{
      const s=x.report
      return ['AB'[i],...(s ? [n(s.bootMs),n(s.turnsMs),n(s.closeMs),n(s.totalMs),s.storedBytes] :
        ['—',tag(x.status),'—','—','—'])]
    })
    const list = [r.a,r.b].filter(x=>x.report)
    const max = Math.max(...list.flatMap(x=>x.report.turnMs))
    const bars = list.map(x=>'<div class="run-stripe"><b>'+(x===r.a?'A':'B')+'</b><div class="stripe">'+
      x.report.turnMs.map((v,i)=>'<i style="height:'+pct(v,max)+'" title="'+(i+1)+' · '+n(v)+' ms"></i>').join('')+'</div></div>').join('')
    by('pair-focus').innerHTML='<p><strong>'+t('第 '+id+' 对 · 毫秒','Pair '+id+' · ms')+'</strong> · '+(r.order==='AB'?t('原版先跑','A first'):t('候选先跑','B first'))+'</p>'+
      table(['',t('启动','Boot'),t('执行','Run'),t('关闭','Close'),t('全程','Total'),t('字节','Bytes')],rows)+
      '<details class="fold"><summary>'+t('分解 100 轮 · 最高 ','Inspect 100 turns · max ')+n(max)+' ms</summary>'+bars+
      table([t('轮次','Turn'),'A · ms','B · ms'],Array.from({length:100},(_,i)=>[i+1,n(r.a.report?.turnMs[i]),n(r.b.report?.turnMs[i])]))+'</details>'
  }
  page.querySelectorAll('[data-pair]').forEach(b=>b.onclick=()=>focus(Number(b.dataset.pair)))
  focus(chosen)
}

function stagesView(pack) {
  const complete=pack.trace.filter(r=>r.report)
  const failed=pack.trace.filter(r=>r.status==='init_timeout').length
  let out='<h2>'+t('另开 4 对进程，追踪写入阶段','Four separate pairs trace append stages')+'</h2>'
  if (!complete.length) out+='<p class="lab-note risk">'+t('没有可比较的阶段。'+failed+' 次初始化超时后，第 6 个进程触及 60 秒外层上限，余下 2 个未执行。没有用预试或 Linux 数字补齐。',
    'No comparable stages. '+failed+' initialization timeouts were followed by the 60 s parent timeout. The last two workers never ran. No pilot or Linux values were substituted.')+'</p>'
  else {
    const labels=[t('编码','Encode'),t('打开','Open'),t('取状态','Stat'),t('写入','Write'),t('同步到磁盘','Sync'),t('关闭','Close')]
    const rows=labels.map((k,i)=>{
      const [a,b]=['before','after'].map(v=>med(complete.filter(r=>r.variant===v).map(r=>r.report.frames.toolStagesMs[i])))
      return [k,n(a),n(b),'<span class="'+(b<a?'good':'warn')+'">'+(b>a?'+':'')+n(b-a)+'</span>']
    })
    out+='<p class="subtle">'+t('8 次进程均完成。按进程累加 800 次以工具调用结尾的写入，再按版本取中位数。每个进程有 1,203 次压缩，均在阈值内。时间含调度等待。',
      'All eight workers finished. Each had 1,203 compressions under the limit. Sum 800 appends ending with a tool call per worker, then take each variant’s median. Times include scheduling.')+
      '</p>'+table([t('阶段','Stage'),'A · ms','B · ms',t('中位数差','B − A')],rows)
  }
  const info=data.frames.portable
  return out+'<details class="fold"><summary>'+t('查看预试和校验结果','Pilots and correctness checks')+'</summary>'+
    table([t('排除的预试','Excluded pilot'),'A','B'],pack.pilots.map((pair,i)=>[i+1,...pair.map(x=>tag(x.status))]))+
    '<p class="foot">'+t('每次完成后解压文件，核对 2,706 行、事件连续性、800 条读取结果和正文摘要。原有 51 项压缩测试全部通过，新增分支检查由 5/9 变为 9/9。便携检查中 ',
      'After each completed run the decoder verified all 2,706 lines, contiguous events, 800 results and their body digest. All 51 existing tests passed. New routing checks went from 5/9 to 9/9. ')+
      info.differentEncodings+'/'+info.inputs+t(' 对编码字节不同，解压逐字节一致。',' pairs had different encoded bytes and identical decoded output.')+
      ' '+jump('benchmarks/frames',t('检查校验和与截断','Checksums & truncation'))+'</p></details>'
}

function lagView(pack) {
  const rows=[1,32].flatMap(count=>['before','after'].map((v,i)=>{
    const values=pack.latency.filter(x=>x.count===count&&x.variant===v)
    return [count+' × '+'AB'[i],...['medianLag','p95Lag','medianWall'].map(k=>n(med(values.map(x=>x[k])),4))]
  }))
  return '<h2>'+t('完成得快，回调也更快吗？','Do faster batches mean earlier callbacks?')+'</h2>'+
    '<p class="subtle">'+t('仅测编码。每次突发前排入一个 setImmediate 回调。每种设置有 6 个进程，每个进程预热 5 次后测 41 次。先在每个进程取中位数或第 95 百分位，再取 6 个进程的中位数。单位为毫秒。',
    'Encoder only. Schedule setImmediate just before a burst. Each configuration has six workers, with five warm-ups and 41 observations each. Values in ms are medians of per-worker medians or p95s.')+'</p>'+
    table([t('并发 × 版本','Width × arm'),t('回调中位数','Median delay'),t('回调 p95','p95 delay'),t('整批中位数','Median batch')],rows)+
    '<p class="foot">'+t('一次回调只探测最早调度机会。这里没有文件读写和 SDK，不能推算用户等待时间。','This probes only the first scheduling opportunity. No I/O or SDK was included. It cannot estimate interactive latency.')+'</p>'
}
function burstView() {
  const rows=data.burst[pairHost].slice(1).filter(x=>x.n===burstWidth)
  const ms=['A','S','G'].map(arm=>{
    const subset=rows.filter(x=>x.arm===arm)
    return [arm,...[['lagMs','median'],['lagMs','p95'],['wallMs','median'],['wallMs','p95']].map(([k,s])=>med(subset.map(x=>x.result[k][s])))]
  })
  const labels=['A · '+t('异步','Async'),'S · '+t('小帧同步','Small sync'),'G · '+t('首帧同步','First sync')]
  const chart=([metric,title])=>{
    const max=Math.max(...ms.map(x=>x[metric]))
    return '<div class="mini-chart"><strong>'+title+' · ms</strong>'+
       ms.map((row,i)=>'<div><span>'+labels[i]+'</span><span><b style="width:'+pct(row[metric],max)+'"></b></span><b>'+n(row[metric],4)+'</b></div>').join('')+'</div>'
  }
  return '<div class="topline"><h2>'+t('只让首帧同步，能减少阻塞吗？','What if only the first frame runs synchronously?')+'</h2>'+
    buttonGroup('burst-width',t('突发并发度','Burst width'),[['1',t('1 路','1 frame')],['32',t('32 路','32 frames')]],String(burstWidth))+'</div>'+
    '<p class="subtle">'+t('单独重测三种策略。G 只有一次同步名额，等下一个 setImmediate 回调再恢复。6 种顺序都跑一遍，和上表分开比较。','Fresh three-arm test. G grants one synchronous call until the next setImmediate reset. All six orders were measured. These samples are separate from the two-arm results.')+'</p>'+
    '<div class="mini-pair">'+chart([2,t('回调等待 p95','Callback p95')])+chart([3,t('整批完成中位数','Median batch time')])+'</div>'+
    '<p class="lab-note risk">'+t('32 路时，G 相对 S 的回调等待 p95 在 Linux 下降，Windows 上升。两边的整批中位数都明显增加。暂不采纳 G。','At width 32, G lowered callback p95 relative to S on Linux and raised it on Windows. Median batch time rose on both. Keep G experimental.')+
    ' '+jump('benchmarks/burst',t('全部 72 个进程','All 72 processes'))+'</p>'+
    '<details class="fold"><summary>'+t('三种策略完整数值 · 毫秒','All three policies in ms')+'</summary>'+
    table([t('策略','Policy'),t('回调','Delay'),t('回调 p95','Delay p95'),t('整批','Batch'),t('整批 p95','Batch p95')],ms.map(row=>[row[0],...row.slice(1).map(x=>n(x,4))]))+'</details>'
}
function resolverView() {
  const d=data.diagnostics
  const matrix=data.matrix
  const micro=d.micro.map(r=>[r.originalMs,r.candidateMs])
  const inside=d.inside.map(r=>[r.original.observedMs,r.candidate.observedMs])
  const change=xs=>n(med(xs.map(([a,b])=>100*(a-b)/a)))
  const launch=['first-request','agent-continuation'].map(k=>d.launch[k].filter(x=>x.complete).length)
  return '<div class="topline"><h2>'+t('安装路径只解析一次','Resolve each installation directory once')+'</h2><span class="label">Windows · 646 '+t('条目','entries')+'</span></div>'+
    '<p class="subtle">'+t('每次编译内复用同一条目的实际目录，下次调用重新读取。下表比较未改路径解析和候选路径解析，两种计时口径分开统计。',
      'Reuse the real directory within one compilation. Read it again on the next call. This experiment changes the resolver only, separately from the launch comparison.')+'</p>'+
    '<div class="count-bars">'+[[t('原版','Original'),d.calls.original],[t('候选','Candidate'),d.calls.candidate]].map(([k,v])=>
       '<div><span>'+k+'</span><b style="width:'+pct(v,d.calls.original)+'"></b><strong>'+v+'</strong></div>').join('')+'</div>'+
    '<p class="foot">canonicalPath · '+t('调用次数，npm 发布版也为 ','invocations. Published npm build also recorded ')+d.calls.published+'</p>'+
    table([t('场景','Scope'),t('完整配对','Complete pairs'),t('时间降幅中位数','Median reduction')],[
      [t('独立函数','Isolated function'),'6/6',change(micro)+'%'],
      [t('应用内函数','In-app function'),'6/6',change(inside)+'%'],
      ['sdk · '+t('启动','boot'),launch[0]+'/6','—'],['sdk-minimal · '+t('启动','boot'),launch[1]+'/6','—']])+
    '<p class="lab-note">'+t('函数完成后，初始化仍可能超时。两种完整启动都没有凑足预设的 4 对，不能由函数降幅推算启动提速。',
    'Initialization may time out after the function returns. Neither launch test met its four-pair minimum. Function timings cannot estimate startup gains.')+'</p>'+
    '<details class="fold"><summary>'+t('逐对查看函数与启动计时 · 毫秒','Function and boot pairs in ms')+'</summary>'+
    table([t('配对','Pair'),t('独立原版','Micro A'),t('独立候选','Micro B'),t('应用内原版','In app A'),t('应用内候选','In app B')],
      micro.map((v,i)=>[i+1,...[...v,...inside[i]].map(x=>n(x))]))+
    table([t('配对','Pair'),'sdk A','sdk B','min A','min B'],micro.map((_,i)=>[i+1,...Object.values(d.launch).flatMap(rows=>
      ['original','candidate'].map(side=>n(rows[i][side].bootMs)))]))+
    '<p class="foot">'+t('破折号表示没有可用的启动时间。','A dash indicates missing boot time.')+'</p></details>'+
    '<h3>'+t('Linux 全量链接解析矩阵','Full Linux linked-resolution matrix')+'</h3>'+
    table([t('实现','Variant'),t('原有专项','Focused'),t('链接矩阵','Matrix'),t('新增回归','Regression')],
      ['before','after'].map((key,i)=>{const r=matrix.runs[key];return [i?t('候选','Candidate'):t('原版','Original'),r.focusPassed+'/247',r.matrixPassed+'/4800',
        r.regression==='passed'?t('通过','Pass'):t('失败','Fail')]}))+
    '<p class="foot">'+t('两版均通过严格类型检查。Windows 文件符号链接用例受权限限制，两版均为 246/247，另有 144 项分层抽样通过。',
      'Both versions passed strict type checks. File symlink permissions limited Windows to 246/247 on both versions. A separate stratified sample of 144 passed.')+
    ' '+jump('benchmarks/matrix',t('复核矩阵','Matrix'))+' '+jump('benchmarks/resolver',t('局部补丁','Patch'))+'</p>'
}

function retryView() {
  const results=data.retry.runs
  const rows=Array.from({length:7},(_,i)=>{
    const pair=results.filter(r=>r.pair===i)
    const [a,b]=['A','B'].map(k=>pair.find(r=>r.side===k))
    return {order:pair.map(x=>x.side).join(''),a,b,delta:b.medianMs-a.medianMs}
  })
  const [pilot,...tests]=rows
  const mid=med(tests.map(x=>x.delta))
  const sign=(x,d=1)=>(x<0?'−':'+')+n(Math.abs(x),d)
  return '<div class="topline"><h2>'+t('重试索引，6 对中有 3 对更快','Retry index · faster in three of six pairs')+'</h2><span class="label">Linux · 250 ms</span></div>'+
    '<p class="subtle">'+t('在同一份含 20,000 条重试事件的日志上，按重试编号查找数组，减少键序列化。每边用 5 个新进程取中位数。两版只改变索引方式，与上方行校验候选分开复测。',
      'Look up ordered attempts by retry ID instead of serializing a key for each event. The fixture has 20,000 retry events. Five fresh workers per arm. This separate test changes only the index.')+'</p>'+
    '<div class="diff-chart"><div class="diff-row diff-labels"><span>'+t('顺序','Order')+'</span><span>'+t('← 候选更快','← Faster')+'</span><span>'+t('候选更慢 →','Slower →')+'</span><span>B − A</span></div>'+
    tests.map((r,i)=>'<div class="diff-row"><span>'+numbered(i+1)+' · '+r.order+'</span><span class="diff-track">'+
      '<b class="'+(r.delta<0?'good':'warn')+'" style="left:'+pct(Math.min(0,r.delta)+30,60)+';width:'+pct(Math.abs(r.delta),60)+'"></b></span><b>'+sign(r.delta)+' ms</b></div>').join('')+
    '</div><p class="lab-note risk">'+t('差值中位数为 ','The median paired difference was ')+sign(mid,2)+' ms'+
      t('。两版各有 6/6 轮超出预算。中间两个一位小数的差值取平均，无法证实稳定收益。',' after averaging the two middle differences from rounded scores. Both arms missed all six budgets. No consistent benefit.')+
      ' '+jump('benchmarks/retry-pairs',t('索引复测','Retry experiment'))+'</p>'+
    '<details class="fold"><summary>'+t('查看 60 个计分样本和 10 个排除的预试样本','Inspect 60 measured workers and ten excluded pilots')+'</summary>'+
    '<p class="foot">'+t('所有进程返回的 30,123 条快照记录摘要一致。预试中位数 ','All 30,123-record snapshots had matching digests. Pilot medians ')+n(pilot.a.medianMs,1)+' / '+n(pilot.b.medianMs,1)+' ms.</p>'+
    '<div class="numbers" tabindex="0">'+table([t('配对','Pair'),'1','2','3','4','5',t('中位数','Median')],rows.flatMap((o,k)=>[o.a,o.b].map(x=>
       [(k||t('预试','Pilot'))+' '+x.side,...x.samplesMs.map(v=>n(v,1)),n(x.medianMs,1)])))+'</div></details>'
}
