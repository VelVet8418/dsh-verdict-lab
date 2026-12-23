// The two pair experiments have separate controls. Never pool them or impute a missing launch.
function pairTopics(history) {
  const nav = [['pairs',t('小帧压缩','Small frames')],['history',t('重开历史','Reopen history')]]
  return '<nav class="lab-topics" aria-label="'+t('配对实验类型','Paired experiment')+'">'+
    nav.map(([id,label])=>'<a href="#'+id+'"'+((id==='history')===history?' aria-current="page"':'')+'>'+label+'</a>').join('')+'</nav>'
}
function historyView() {
  const rows = data.admission.runs
  const pairs = [...new Set(rows.map(r=>r.pair))].map(id=>{
    const group=rows.filter(r=>r.pair===id)
    const [a,b]=['A','B'].map(arm=>group.find(r=>r.side===arm))
    // The upstream score has one decimal. Subtract its integer tenths before summarizing.
    const delta=(Math.round(b.medianMs*10)-Math.round(a.medianMs*10))/10
    return {id,a,b,order:group.map(r=>r.side).join(''),delta}
  })
  const [pilot,...tests]=pairs
  const mid=med(tests.map(x=>x.delta))
  const saved=med(tests.map(x=>-100*x.delta/x.a.medianMs))
  const wins=tests.filter(x=>x.delta<0).length
  const bound=data.admission.budgetMs
  const workload=data.admission.workload
  const ticks=tests.flatMap(x=>[x.a,x.b].flatMap(r=>r.samplesMs))
  const over=ticks.filter(x=>x>bound).length
  const byOrder=k=>med(tests.filter(x=>x.order===k).map(x=>x.delta))
  const sign=(x,d=1)=>(x<0?'−':x>0?'+':'')+n(Math.abs(x),d)
  const max=5*Math.ceil(Math.max(1,...tests.map(x=>Math.abs(x.delta)))/5)
  const reading=(x)=>n(x.medianMs,1)
  const report=(r)=>'<div class="boot-row '+(r.delta<0?'good':'warn')+'" data-history-pair="'+r.id+'">'+
    '<span>'+numbered(r.id)+' <small>'+r.order+'</small></span><span>'+reading(r.a)+'</span><span>'+reading(r.b)+'</span>'+
    '<i aria-hidden="true" class="boot-axis"><b style="left:'+pct(max+Math.min(0,r.delta),2*max)+
    ';width:'+pct(Math.abs(r.delta),2*max)+'"></b></i><strong>'+sign(r.delta)+'</strong></div>'
  const micro=data.admissionLoop
  const extra=data.attempts
  const validation=data.formatTests
  const diff=validation.differential, packages=validation.rounds[1].arms
  const old=validation.rounds[0].arms
  const workloadText=t('同一份合成会话含 '+workload.events.toLocaleString('en-US')+' 条事件，其中 20,000 条与重试有关。A 使用发布版，B 只让两类带数字序号的重试记录跳过与它们无关的消息检查。两边仍执行格式和重试顺序校验。',
    'The same synthetic log contains '+workload.events.toLocaleString('en-US')+' events, including 20,000 retry events. A uses the published module. B skips inapplicable message checks for two retry types with numeric sequence numbers. Framing and retry lifecycle checks stay in place.')
  page.innerHTML='<div class="toolbar">'+pairTopics(true)+'<span class="label">Linux · 2026 / 12 / 23 · ms</span></div>'+
    '<h1 class="title">'+t('首次读取历史，'+wins+'/'+tests.length+' 对更快，仍超预算',
      'First history read · '+wins+' of '+tests.length+' faster, still over budget')+'</h1>'+
    '<p class="intro">'+workloadText+'</p>'+
    '<div class="pair-caption"><strong>'+t('差值中位数 ','Median B − A ')+sign(mid,2)+' ms</strong>'+
    '<span>'+t('配对降幅中位数 ','Median paired reduction ')+n(saved)+'%</span>'+
    '<span class="warn">'+over+'/'+ticks.length+t(' 个进程超过 ',' workers over ')+bound+' ms</span></div>'+
    '<div class="boot-plot" id="history-plot" role="group" aria-label="'+t('每边五个进程的中位数','Medians of five workers per arm')+'">'+
    '<div class="boot-row boot-labels"><span>'+t('顺序','Order')+'</span><span>A · '+t('原版','Base')+'</span><span>B · '+t('候选','Test')+'</span>'+
    '<span class="boot-directions history-direction"><span>'+t('← 更快','← Faster')+'</span><span>0</span><span>'+t('更慢 →','Slower →')+'</span></span><span>B − A</span></div>'+
    tests.map(report).join('')+'</div>'+
    '<p class="foot">'+t('各用 5 个新进程取中位数，单次计分精度为 0.1 ms。AB 表示先跑原版。此处按 B 减 A 计算，负值表示更快。横轴范围 ±',
    'Each score is the median of five fresh workers at 0.1 ms precision. AB runs A first. Negative B − A favors B. Axis range ±')+max+' ms. '+
    t('分组中位数为 ','Order medians were ')+'AB '+sign(byOrder('AB'))+' ms / BA '+sign(byOrder('BA'))+' ms.</p>'+
    '<p class="lab-note risk">'+t('第 9 对慢了 ','Pair 9 took ')+n(tests[8].delta,1)+t(' ms。所有正式进程都成功返回相同的快照记录，20 次计分均因预算断言失败。仅在一台机器上测过，不能推断其他会话。',' ms longer with B. All measured workers returned the same records. All 20 file invocations failed the budget assertion. One host and one workload limit generalization.')+
    ' '+jump('benchmarks/retry-admission',t('方法与补丁','Method & patch'))+'</p>'+
    '<details class="fold history-raw"><summary>'+t('查看 100 个计分样本、预试与失败记录','100 measured workers, pilots and earlier failures')+'</summary>'+
    '<p class="subtle">'+t('首次预试时，虚拟地址限制导致 WebAssembly 未能加载。两边均有 0 个工作进程，没有成绩。解除限制后换新目录，预试 A / B 为 ',
      'WebAssembly could not reserve memory under the initial virtual address cap. Neither arm started a worker or received a score. After removing the cap, a fresh pilot measured ')+
      reading(pilot.a)+' / '+reading(pilot.b)+' ms. '+t('两次预试均排除。','Both pilots are excluded.')+'</p>'+
    table([t('早期预试','Earlier pilot'),t('进程','Workers'),t('退出码','Exit'),t('中位数','Median')],extra.arms.map(x=>[x.side,x.workers,x.exit,n(x.medianMs)]))+
    '<div class="numbers" tabindex="0">'+table([t('配对','Pair'),'1','2','3','4','5',t('中位数','Median')],pairs.flatMap(r=>[r.a,r.b].map(x=>
      [(r.id||t('预试','Pilot'))+' '+x.side,...x.samplesMs.map(v=>n(v,1)),reading(x)])),'history-samples')+'</div></details>'+
    '<section class="section" id="format-checks"><h2>'+t('格式和错误顺序有没有变？','Did validation behavior change?')+'</h2>'+
    '<p class="subtle">'+t('四种实现对 '+(diff.accepted+diff.refused).toLocaleString('en-US')+' 项检查给出一致结果，'+diff.accepted+' 项接受，'+diff.refused.toLocaleString('en-US')+' 项拒绝。只覆盖普通数据对象。原版和候选均使用同一套未修改的重试关系校验。',
      'Four implementations agreed on '+(diff.accepted+diff.refused).toLocaleString('en-US')+' checks, with '+diff.accepted+' accepted and '+diff.refused.toLocaleString('en-US')+' rejected. The same relationship validator ran on both sides. Only plain data was tested.')+'</p>'+
    table([t('Windows 回归','Windows tests'),t('A · 原版','A · Original'),t('B · 候选','B · Candidate')],
      [[t('测试通过','Tests passed'), ...['A','B'].map(k=>packages[k].passed+'/'+packages[k].total)],
       [t('严格类型检查退出码','Strict type check exit'),packages.A.tsc,packages.B.tsc],
       [t('额外规则诊断数','Extra flag diagnostics'), ...['A','B'].map(k=>Object.values(old[k].TS4111).reduce((a,b)=>a+b,0))]])+
    '<p class="foot">'+t('首轮额外开启 noPropertyAccessFromIndexSignature，原版与候选各出现 12 条相同诊断。按上游严格选项复测，两版均通过。','Both versions reported the same 12 diagnostics with an extra noPropertyAccessFromIndexSignature flag. Both passed with the upstream strict options.')+'</p></section>'+
    '<section class="section"><h2>'+t('把单独的校验循环拆开看','Isolating the row check')+'</h2>'+
    '<p class="subtle">'+t('Windows 热进程，合成 20,000 条重试记录，每条校验两次。16 对的节省中位数为 ',
      'On Windows, one warm process checked 20,000 synthetic retry rows twice each. The median saving over 16 pairs was ')+n(micro.saved,3)+
      t(' ms。没有读取文件、解压或构建快照。这组数字不能用来补 Linux 的预算差额。',' ms. No file read, decompression or snapshot building was included. Do not subtract this from Linux timings.')+'</p>'+
    '<details class="fold"><summary>'+t('16 对局部计时 · 毫秒','16 hot-loop pairs · ms')+'</summary>'+
    table([t('配对','Pair'),'A','B','B − A'],micro.trials.map(([a,b],i)=>[i+1,n(a,3),n(b,3),sign(b-a,3)]))+'</details></section>'+
    '<section class="section" id="retry-index">'+retryView()+'</section>'
}
