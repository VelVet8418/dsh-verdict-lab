// Launch pairs use A minus B, as specified in the two pre-run plans.
let bootPlatform = 'linux', bootProfile = 'sdk'
function bootPairs(win, profile) {
  const suite = profile === 'sdk' ? 'first-request' : 'agent-continuation'
  if (win) {
    return data.diagnostics.launch[suite].map(r => ({
      id:r.pair, order:r.order.map(x => x==='original'?'A':'B').join(''),
      a:r.original.bootMs, b:r.candidate.bootMs,
      missing:[r.original, r.candidate].map(x => x.initializeTimeout?'init_timeout':'failed')
    }))
  }
  const runs = data.boot.runs.filter(r => r.profile === profile)
  return [...new Set(runs.map(r => r.pair))].map(id => {
    const pair = runs.filter(x => x.pair === id)
    const [a,b] = ['A','B'].map(side => pair.find(x => x.side === side))
    return {id,order:pair.map(x=>x.side).join(''),a:a.bootMs,b:b.bootMs,missing:[a.status,b.status]}
  })
}
function bootView() {
  const win = bootPlatform === 'win32'
  const rows = bootPairs(win, bootProfile)
  const tests = rows.filter(r => r.id !== 0)
  const pilot = rows.find(r => r.id === 0)
  const complete = tests.filter(r => Number.isFinite(r.a) && Number.isFinite(r.b))
  const required = win ? 4 : 6
  const canReport = complete.length >= required
  const saved = r => r.a - r.b
  const faster = complete.filter(r=>saved(r)>0).length
  const middle = med(complete.map(saved))
  const fmt = (v, d=2) => (v>0?'+':v<0?'−':'')+n(Math.abs(v),d)
  const limit = Math.max(10, Math.ceil(Math.max(0,...complete.map(r=>Math.abs(saved(r))))/10)*10)
  const total = complete.length + '/' + tests.length
  const metric = '<em>' + (canReport ? fmt(middle)+' ms' : total) + '</em>'
  const title = canReport ?
    t(bootProfile+' 启动，配对节省中位数 '+metric, bootProfile+' launch · '+metric+' median saving') :
    t(bootProfile+' 启动，只有 '+metric+' 对完整', bootProfile+' launch · '+metric+' complete pairs')
  const arm = (r,i) => {
    const value=i?r.b:r.a
    return Number.isFinite(value) ? n(value) :
      '<span class="boot-miss">'+tag(r.missing[i])+'</span>'
  }
  const plot = tests.map(r=>{
    const ok=complete.includes(r)
    const d=ok?saved(r):null
    const track=ok?'<i aria-hidden="true" class="boot-axis"><b style="left:'+pct(limit+Math.min(0,d),limit*2)+
      ';width:'+pct(Math.abs(d),limit*2)+'"></b></i>':'<i class="boot-absent" aria-hidden="true"></i>'
    return '<div class="boot-row '+(!ok?'neutral':d>=0?'good':'warn')+'" data-boot-pair="'+r.id+'">'+
      '<span>'+numbered(r.id)+' <small>'+r.order+'</small></span>'+
      '<span>'+arm(r,0)+'</span><span>'+arm(r,1)+'</span>'+track+'<strong>'+
      (ok?fmt(d):t('缺对','Partial'))+'</strong></div>'
  }).join('')
  const ab = order=>n(med(complete.filter(r=>r.order===order).map(saved)),3)
  const compact=bootProfile==='sdk-minimal'
  const workload=compact?t('初始化后执行 100 轮、800 次读取。','Each launch is followed by 100 turns and 800 reads.') :
    t('初始化后发起四次新对话。','Each launch is followed by four new conversations.')
  const note = win ?
    t('每种配置至少要有 4 对完整数据才汇总。初始化超时的进程没有启动耗时，未用时限或其他平台的样本填补。','Four complete pairs per profile are required. Timed-out launches have no measured value. No deadlines or other platforms were substituted.') :
    t('每种配置至少要有 6 对完整数据才汇总。奇数对先跑 sdk，偶数对先跑 sdk-minimal。配置和版本的顺序同时改变，无法单独判断哪项影响了差值。','Six complete pairs are required. The profile order and arm order both reverse on even pairs. Neither effect can be isolated.')
  page.innerHTML='<div class="toolbar"><div class="controls">'+
    buttonGroup('boot-platform',t('启动实验主机','Launch host'),machines,bootPlatform)+
    buttonGroup('boot-profile',t('启动配置','Launch profile'),[['sdk','sdk'],['sdk-minimal','sdk-minimal']],bootProfile)+
    '</div><span class="label">'+t('独立诊断 · 毫秒','Diagnostic · ms')+'</span></div>'+
    '<h1 class="title">'+title+'</h1><p class="intro">'+
    t('只计调用 harness.start() 到初始化完成的时间。A 用发布版路径解析逻辑，B 在同一次编译中复用目录查询结果。','Time from calling harness.start() to initialization. A uses the released resolver. B reuses directory lookups within one compilation. ')+
    workload+t('请求、执行和关闭另计。',' Request, execution and shutdown times are excluded.')+'</p>'+
    '<div class="pair-caption"><strong>'+total+' '+t('完整配对','complete pairs')+'</strong>'+
    (canReport?'<span>'+faster+'/'+complete.length+' '+t('候选更快','faster with B')+'</span>':
    '<span class="warn">'+t('未达到 '+required+' 对门槛，暂不汇总','Below the '+required+'-pair minimum. No aggregate.')+'</span>')+
    '<span>'+t('初始化时限 ','Initialization limit ')+(compact?15:30)+' s</span></div>'+
    '<div class="boot-plot" role="group" aria-label="'+t('启动时间逐对对照，单位毫秒','Paired launch times in milliseconds')+'">'+
    '<div class="boot-row boot-labels"><span>'+t('顺序','Order')+'</span><span>A · '+t('原版','Base')+'</span><span>B · '+t('候选','Test')+'</span>'+
    '<span class="boot-directions">'+(complete.length?'<span>'+t('← 变慢','← Slower')+'</span><span>0</span><span>'+t('变快 →','Faster →')+'</span>':t('无完整配对','No complete pairs'))+'</span><span>A − B</span></div>'+
    plot+'</div><p class="foot">'+t('AB 表示先跑原版。正值表示 B 用时更短。','AB means A ran first. Positive values favor B. ')+
    (complete.length?t('条形以零为中心，左右各 ','The axis spans ±')+limit+' ms. ':'')+
    t('差值用未舍入的毫秒数计算。','Differences use unrounded milliseconds.')+'</p>'+
    (canReport?'<p class="lab-note">'+t('按顺序分别计算，AB 组节省中位数为 ','Median savings by order were ')+ab('AB')+
      t(' ms，BA 组为 ',' ms for AB and ')+ab('BA')+t(' ms。',' ms for BA. ') + note+'</p>':
      '<p class="lab-note risk">'+note+'</p>')+
    (pilot?'<details class="fold boot-pilot"><summary>'+t('查看排除的预试与测量方法','Excluded pilot and method')+'</summary>'+
      '<p class="subtle">'+t('预试 AB，A 用时 ','Pilot AB. A took ')+n(pilot.a)+' ms'+t('，B 用时 ',' and B took ')+n(pilot.b)+' ms. '+
      t('两个版本经过相同的模块加载钩子，使用隔离的 CLI 副本和原始存储实现。两种配置的 4 个预试进程均已排除，32 个正式进程全部成功。','Both arms use the same loader hook, an isolated CLI copy and original storage. Four pilots across two profiles were excluded. All 32 measured workers completed.')+'</p></details>':'')+
    '<p class="foot">'+t('本组无法推断首个回答耗时或其他机器上的提速。','This does not measure first-answer latency or predict gains on another machine.')+' '+
    jump(win?'benchmarks/data/diagnostics.json':'benchmarks/boot',t('查看启动记录','Launch records'))+'</p>'+
    '<section class="section" id="resolver">'+resolverView()+'</section>'
  bind('boot-platform',v=>{bootPlatform=v;bootView()})
  bind('boot-profile',v=>{bootProfile=v;bootView()})
}
