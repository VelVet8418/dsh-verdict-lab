function score() {
  const win = platform === 'win32'
  const scope = win ? data.host : data.linuxHost
  const history = scope.runs.filter(r=>r.suite==='agent-continuation')
  const profiles = history.map(r=>r.metrics['profile-continuation'])
  const all = profiles.flatMap(m=>m.stages)
  const inDay = scope.runs.filter(r=>r.day===day)
  const first = inDay.filter(r=>r.suite==='first-request')
  const long = inDay.filter(r=>r.suite==='agent-continuation')
  const total = long.map(r=>r.metrics['profile-continuation'])
  const misses = total.filter(m=>m.status==='MISSING')
  const firstPass = first[0].metrics['first-conversation']
  const lead = win ? t('100 轮会话，<em>7 秒</em>够吗？','Can 100 turns fit in <em>7 seconds</em>?') :
    t('100 轮用时 <em>'+n(total[0].medianMs/1000)+' 秒</em>，重开仍超标','<em>'+n(total[0].medianMs/1000)+' s</em> for 100 turns. Reopen still misses.')
  const explanation = win ? t(
    '三天里完成的 '+all.length+' 个样本，仅执行阶段就都超过了 7 秒。预算还包括启动和关闭。另有 3 次初始化超时，4 个名额未执行。',
    'On all '+all.length+' completed samples over three days, execution alone exceeded the full budget. Three workers timed out during initialization and four never ran.') :
    t('首次请求、长会话全部达标。会话重开两次都卡在同一项，重试密集场景首次读取历史的 10 个样本都超过了 250 毫秒。',
      'First request and continuation passed. All ten first history reads on the retry-heavy session exceeded 250 ms across both attempts.')
  const days = [...new Set(scope.runs.map(r=>r.day))].map(v=>[v,v.slice(5).replace('-', '/')])
  const meta = t('日期','Date')
  const statusKey = r => r.passed+'/'+r.tests
  page.innerHTML = '<div class="toolbar"><div class="controls">'+buttonGroup('host',t('机器','Machine'),machines,platform)+
    (win ? buttonGroup('dates',meta,days,day) : '<span class="label">2026 / 12 / 22</span>')+
    '</div><span class="label">DSH 0.3.0-rc.4  ·  Node 24.22.3  ·  x64</span></div>'+
    '<h1 class="title">'+lead+'</h1><p class="intro">'+explanation+'</p>'+
    '<div class="profile-plot">'+profileGraph(total,win)+'</div>'+
    '<div class="foot profile-remark">'+(misses.length ?
      t('每轮需 5 个完整样本。初始化上限 15 秒，超时后停止这一组，剩余名额不计为零。首轮和整文件重试分别计分。',
        'Each attempt requires five samples. A 15 s initialization timeout stops the group. Empty slots have no time. The retry is scored separately.') :
      t('每个色条对应一次全新的进程，共 200 次请求、800 次工具调用。按每组 5 个完整样本的全程中位数评分。',
        'Each bar is a fresh process with 200 requests and 800 tool calls. Each attempt is scored on its median of five total times.'))+'</div>'+
    '<details class="fold" id="stage-details"><summary>'+t('查看启动、执行和关闭的精确用时','Inspect boot, execution and close times')+'</summary>'+
    table([t('样本','Sample'),t('启动','Boot'),t('执行','Run'),t('关闭','Close'),t('全程','Total')],total.flatMap((m,i)=>m.stages.map((s,j)=>
      ['AB'[i]+(j+1), ...['bootMs','turnsMs','closeMs','totalMs'].map(k=>n(s[k]))])))+
    '<p class="foot">'+t('单位为毫秒，表内只列完成的进程。','Milliseconds. Completed workers only.')+'</p></details>'+
    '<section class="section"><div class="topline"><h2>'+t('五项计时，各自计分','Five independent timing checks')+'</h2>'+
    '<span class="label">'+day+t(' · 毫秒',' · ms')+'</span></div>'+
    '<div class="suite-notes">'+[[t('首次请求','First request'),first],[t('长会话','Continuation'),long]].map(([label,rows])=>
      '<span>'+label+' <b>'+rows.map(statusKey).join(' → ')+'</b> '+t('项通过','checks passed')+'</span>').join('')+'</div>'+
    '<p class="subtle">'+t('横线从零开始，短竖线标出预算。展开任一项可核对 5 个进程的原始数值。通过数还包括工作量和内存等断言。',
    'The vertical tick marks each budget on a scale starting at zero. Expand a row to inspect the five samples. Suites include other checks, such as workload and memory.')+'</p>'+
    metricRows(first,long)+
    '<p class="lab-note">'+t('首次额外等待是每个进程的首次请求耗时减去随后 3 次的中位数，不含启动。当天首轮首次请求本身的中位数为 ',
    'Excess is the first request minus the median of the next three within each worker. It excludes startup. The initial run’s median first wait was ')+
    '<b>'+n(med(firstPass.rawMs.map(row=>row[0])))+' ms</b>'+t('，有 '+firstPass.samplesMs.filter(x=>x>250).length+'/5 个额外等待值超过 250 毫秒。',' and '+firstPass.samplesMs.filter(x=>x>250).length+'/5 excess values exceeded 250 ms.')+'</p></section>'+
    '<section class="section" id="reopen">'+sessionView(win)+'</section>'+
    '<p class="foot">'+t('本地复现，使用上游固定场景和 npm 运行库。两台主机的硬件、负载、缓存不同，不能把差异归因于操作系统。模型为本地脚本。',
      'Local runs use pinned upstream scenarios, the npm runtime and a scripted adapter. Hardware, load and caches differ. These hosts cannot isolate an OS effect.')+
      ' '+jump(win?'research/HOST.md':'benchmarks/linux',t('复跑方法','Reproduce'))+'</p>'
  bind('host',v=>{ platform=v; day='2026-12-22'; score() })
  if (win) bind('dates',v=>{ day=v; score() })
  for (const b of page.querySelectorAll('.process-row')) {
    const change = () => {
      for (const other of page.querySelectorAll('.process-row')) other.setAttribute('aria-pressed',String(b===other))
      by('process-text').textContent = b.dataset.reading
    }
    b.onclick = change
  }
  page.querySelector('.process-row')?.click()
}

function profileGraph(rows,win) {
  const limit = rows[0].budgetMs
  const max = Math.max(win ? 40000 : 8000, ...rows.flatMap(m=>m.samplesMs))
  const axis = win ? [0,10000,20000,30000,40000] : [0,2000,4000,6000,8000]
  const pos = v=>'left:'+pct(v,max)
  let html = '<div class="topline"><b>sdk-minimal · '+t('100 轮全程','100 turns, end to end')+'</b><div class="legend">'+
    [['boot',t('启动','Boot')],['work',t('执行','Execution')],['end',t('关闭','Close')]].map(([cls,label])=>
      '<span><i class="swatch '+cls+'"></i>'+label+'</span>').join('')+
    '<span><i class="swatch rule"></i>'+t('7 秒预算','7 s budget')+'</span></div></div>'
  html+='<div class="pr-axis chart-grid"><span>'+t('进程','ID')+'</span><span class="pr-track">'+axis.map(v=>
    '<span class="mark" style="'+pos(v)+'">'+v/1000+'</span>').join('')+
    '<b class="mark budget" style="'+pos(limit)+'">7s</b></span><span>'+t('总秒数','Total s')+'</span></div>'
  rows.forEach((m,i)=>{
    const label = i?t('整文件重试','Full retry'):t('首轮','Initial')
    html+='<div class="run-group"><div class="run-head"><span>'+'AB'[i]+' · '+label+'</span><span>'+
      (m.medianMs===null ? '<b class="warn">'+m.observed+'/5 '+t('完成 · 无中位数','complete · no median')+'</b>' :
        t('中位数 ','Median ')+'<b class="'+(m.status==='OK'?'good':'warn')+'">'+n(m.medianMs/1000)+' s</b>')+'</span></div>'
    for(let j=0;j<5;j++) {
      const name = 'AB'[i]+(j+1), s = m.stages[j]
      if (!s) {
        const failed = m.failedSample===j+1
        html+='<div class="chart-grid absent"><span>'+name+'</span><span class="empty-track '+(failed?'interrupted':'')+'">'+
            (failed?t('初始化超时 · 15 秒','Init timeout · 15 s'):t('未执行','Not started'))+'</span><span>—</span></div>'
        continue
      }
      const detail = name+'  ·  '+t('启动 ','Boot ')+n(s.bootMs)+' ms  /  '+t('执行 ','Run ')+n(s.turnsMs)+' ms  /  '+
        t('关闭 ','Close ')+n(s.closeMs)+' ms  /  '+t('全程 ','Total ')+n(s.totalMs)+' ms'
      const bars = [['boot',s.bootMs],['work',s.turnsMs],['end',s.closeMs]].map(([cls,v])=>
        '<i class="'+cls+'" style="width:'+pct(v,max)+'"></i>').join('')
      html+='<button type="button" data-reading="'+detail+'" aria-label="'+detail+'" class="chart-grid process-row" aria-pressed="false">'+
        '<span>'+name+'</span><span class="pr-track">'+bars+'<i class="target" style="'+pos(limit)+'"></i></span><span>'+n(s.totalMs/1000)+'</span></button>'
    }
    html+='</div>'
  })
  return html+'<div class="readout" id="process-text" aria-live="polite"></div>'
}

function metricRows(first, long) {
  const list = [
    ['first-conversation',t('首次额外等待','First-request excess'),first],
    ['request-history',t('800 轮历史 · 构建 40 个请求','40 requests from 800 turns'),long],
    ['tool-continuation',t('恢复后执行 20 轮工具','20 tool turns after resume'),long],
    ['catalog',t('两次列出 16 个子会话','List 16 children twice'),long],
    ['profile-continuation',t('100 轮全程','100 turns in full'),long],
  ]
  return '<div class="score-cols score-heading"><span>'+t('场景 / 预算','Scenario / budget')+'</span><span>'+t('首轮','Initial')+'</span><span>'+t('整文件重试','Full retry')+'</span></div>'+
  list.map(([key,title,source])=>{
    const ms = source.map(r=>r.metrics[key])
    const budget = ms[0].budgetMs
    const cap = Math.max(budget*1.25,...ms.flatMap(m=>m.samplesMs))*1.04
    const cells = [0,1].map(i=>{
      const m=ms[i]
      if(!m) return '<span class="subtle">'+t('未重试','No retry')+'</span>'
      if(m.medianMs===null) return '<span class="warn">'+t('缺样 ','Partial ')+m.observed+'/5</span>'
      return '<span class="measure '+(m.status==='OK'?'good':'warn')+'"><strong>'+n(m.medianMs)+'</strong>'+
        '<small>'+t(m.status==='OK'?'达标':'超标',m.status==='OK'?'Within':'Over')+'</small><span class="m-line">'+
        '<i style="width:'+pct(m.medianMs,cap)+'"></i><b style="left:'+pct(budget,cap)+'"></b></span></span>'
    }).join('')
    let detail=ms.map((m,i)=>{
      const title=i?t('重试','Retry'):t('首轮','Initial')
      const values=Array.from({length:5},(_,j)=>m.samplesMs[j]!=null?n(m.samplesMs[j]):
        m.failedSample===j+1?t('超时','Timeout'):t('未执行','Unrun'))
      return '<div class="sample-list"><b>'+title+'</b>'+values.map((v,j)=>'<span class="'+(m.samplesMs[j]>budget?'warn':'')+'">'+v+'</span>').join('')+'</div>'
    }).join('')
    if (key==='first-conversation') detail+=table([t('进程','Worker'),t('首次','First'),'2','3','4',t('差值','Excess')],
      ms.flatMap((m,i)=>m.rawMs.map((r,j)=>['AB'[i]+(j+1),...r.map(v=>n(v)),n(m.samplesMs[j])])))
    if (key==='tool-continuation') detail+=ms.map((m,i)=>'<p class="foot">'+'AB'[i]+' · '+t('保留堆内存 ','Retained heap ')+
      n(m.heapMedianMb)+' / '+m.heapBudgetMb+' MiB · '+(m.heapAssertionReached ?
      t('断言通过','Heap check passed'):t('计时断言先失败，未执行内存断言','Time check failed first. Heap assertion skipped.'))+'</p>').join('')
    return '<details class="metric" data-metric="'+key+'"><summary class="score-cols grid-row"><span class="s-name">'+title+
      '<small>'+budget+' ms</small></span>'+cells+'</summary><div class="sample-panel">'+detail+'</div></details>'
  }).join('')
}

function sessionView(win) {
  const rows = (win?data.opened:data.linuxOpen).runs
  const tags = [
    [t('首次打开','First open'),['打开','恢复','投影','首次历史','恢复代理'],['open','restore','projection','history','resume']],
    [t('升级后重开','Reopen'),['打开','恢复','投影','首次历史','恢复代理'],['open','restore','projection','history','resume']],
    [t('重试密集','Many retries'),['首次历史'],['history']],
  ]
  const keys = ['first-open','post-upgrade-reopen','retry-heavy-reopen'].flatMap((phase,i)=>
    (i===2 ? ['first-history/totalMs']:['phases/openMs','phases/sessionRestoreMs','phases/projectionMs','first-history/totalMs','agent-resume/totalMs']).map((key,j)=>
      [phase+'/'+key,tags[i][0]+' · '+t(tags[i][1][j],tags[i][2][j])]))
  let html = '<div class="topline"><h2>'+t('会话重开，11 个计时窗口','Reopening a session · 11 timings')+'</h2><span class="label">'+
    (win?'2026-12-20':'2026-12-22')+' · '+(win?'Windows':'Linux')+'</span></div>'+
    '<p class="subtle">'+(win?t('这是 12 月 20 日的固定存档，不随上方日期切换。','This archive is fixed to Dec 20, independent of the date selector. '):'')+t('两轮各完成 42 个工作进程，超标项分别为 ',
    '42 workers finished on each attempt. Over-budget timings numbered ')+
    rows.map(r=>'<b class="warn">'+r.endpointsAboveBudget+'/11</b>').join(t('、',' and '))+t('。每个窗口有 5 个样本，部分窗口来自同一进程。点击展开下方各行查看明细。',
    '. Five samples per timing. Some timings share a worker. Expand a row for all samples.')+'</p>'+
    '<div class="open-cols score-heading"><span>'+t('窗口','Timing')+'</span><span>'+t('预算','Budget')+'</span><span>'+t('首轮','Initial')+'</span><span>'+t('重试','Retry')+'</span></div>'
  for (const [key,label] of keys) {
    const both=rows.map(r=>r.times[key]), budget=both[0].budgetMs
    const max=Math.max(budget,...both.map(m=>m.medianMs))*1.04
    html+='<details class="metric opened-time"><summary class="open-cols grid-row"><span class="s-name">'+label+'</span><span>'+budget+'</span>'+
      both.map(m=>'<span class="measure '+(m.medianMs>budget?'warn':'good')+'">'+n(m.medianMs,1)+'<span class="m-line"><i style="width:'+pct(m.medianMs,max)+'"></i><b style="left:'+pct(budget,max)+'"></b></span>'+
       '<span class="vh">'+(m.medianMs>budget?t('超标','over'):t('达标','within'))+'</span></span>').join('')+
       '</summary><div class="sample-panel"><p class="foot mono">'+key+' · ms</p>'+
       both.map((m,i)=>'<div class="sample-list"><b>'+'AB'[i]+'</b>'+m.samplesMs.map(x=>'<span class="'+(x>budget?'warn':'')+'">'+n(x,1)+'</span>').join('')+'</div>').join('')+'</div></details>'
  }
  return html+'<p class="foot"><a href="#history">'+t('查看两次重开优化实验','See both history experiments')+'</a></p><p class="lab-note risk">'+t('重试密集场景包含 30,123 个事件，其中 20,000 个与重试有关。这里显示的是首次读取历史的总耗时，不能把超时全归给重试事件。',
    'The retry-heavy fixture has 30,123 events, including 20,000 retry events. The first history measurement spans the whole read. It does not isolate the cost of retries.')+'</p>'
}
