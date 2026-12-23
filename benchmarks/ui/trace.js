// The SDK and CLI clocks measure overlapping intervals. Never stack them.
;(() => {
  const saved = new WeakMap()
  const sum = xs => xs.reduce((a,b) => a + b, 0)
  const sorted = xs => [...xs].sort((a,b) => a - b)
  const median = xs => sorted(xs)[Math.floor(xs.length / 2)]
  const inside = row => sum(row.slice(2,7))
  const fmt = n => n.toFixed(2)
  const ms = n => fmt(n) + ' ms'

  window.renderTrace = (root, {trace, phase, phaseFirst, compression}, lang) => {
    const t = (zh,en) => lang === 'zh' ? zh : en
    const process = t('进程','Process')
    const turn = t('轮次','Turn')
    const duration = t('单轮耗时','Turn duration')
    const windowName = t('SDK 通知窗口','SDK notification window')
    const editor = t('编辑器内部','Inside editor')
    const gaps = t('调用间隔','Between calls')
    const stages = [t('路径解析','Resolve'), t('文件状态','Stat'), t('读取正文','Read'),
      t('发出事件','Emit'), t('格式化','Format')]
    const metrics = [duration, windowName, ...stages, gaps, editor]
    const value = (row, m) => m === 8 ? inside(row) : row[m]
    const runs = trace.map(r => {
      const total = m => sum(r.turns.map(row => value(row,m)))
      return [r.turnsMs, total(1), total(8), total(7), 100 * total(7) / r.turnsMs]
    })
    const medians = runs[0].map((_,i) => median(runs.map(row => row[i])))
    const state = saved.get(root) || {r:runs.findIndex(row => row[0] === medians[0]), i:0, m:0}
    saved.set(root,state)
    const headers = xs => '<tr>' + xs.map(x => `<th scope="col">${x}</th>`).join('') + '</tr>'
    const cells = xs => xs.map(x => `<td>${x}</td>`).join('')
    const summary = row => cells(row.map((x,i) => i === 4 ? fmt(x)+'%' : fmt(x)))
    const options = n => Array.from({length:n}, (_,i) => `<option>${i+1}</option>`).join('')
    const timeout = t('初始化超时','Init timeout')
    const ok = t('完成','OK')
    const firstCount = phaseFirst.filter(r => r.valid).length
    const timeouts = compression.flatMap(pair => [pair.none,pair.zstd]).filter(r => r.initializeTimeout).length
    const pairs = compression.filter(p => p.complete).length
    const completed = compression.flatMap(pair => [pair.none,pair.zstd]).filter(r => r.valid)
    const shares = completed.map(side => side.toolWindowPct)
    const range = fmt(Math.min(...shares)) + '% – ' + fmt(Math.max(...shares)) + '%'
    const ref = phase.flatMap(p => p.turnMs).filter(x => x > 70).length
    const fastest = Math.min(...phase.map(p => sum(sorted(p.turnMs).slice(0,90)))) / 1000
    const boot = t('启动','Boot'), close = t('关闭','Close'), all = t('全程','Total')
    const execution = t('100 轮','100 turns')
    root.innerHTML = `<div class="trace-wrap">
      <h2>${t('逐轮定位耗时','Explore individual turns')}</h2>
      <p>${t('Windows 启动候选 · 5 个独立进程 · 每轮顺序读取 8 次 · 仅作诊断。各进程的调用间隔占 100 轮执行时间的比例，中位数为',
        'Windows launch candidate · 5 independent processes · 8 sequential reads per turn · diagnostic only. Median share of execution time between calls across processes is')}
        <strong>${fmt(medians[4])}%</strong>${t('。这部分时间能省下多少，仍需单独验证。','. The potential saving remains unknown.')}</p>
      <div class="trace-tools">
        <label>${t('热图指标','Heatmap metric')} <select class="trace-metric">${[0,1,8,7,2,3,4,5,6].map(m => `<option value="${m}">${metrics[m]}</option>`).join('')}</select></label>
        <button type="button" class="trace-slowest">${t('定位全图最大值','Find global maximum')}</button>
      </div>
      <div class="trace-axis" aria-hidden="true"><span>1</span><span>25</span><span>50</span><span>75</span><span>100</span></div>
      <div class="trace-grid" role="grid" aria-label="${t('进程与轮次','Processes by turn')}">
        ${trace.map((r,k) => `<div class="trace-row" role="row"><span role="rowheader">P${k+1}</span>${r.turns.map((_,i) =>
          `<span role="gridcell" tabindex="-1" data-run="${k+1}" data-turn="${i+1}"></span>`).join('')}</div>`).join('')}
      </div>
      <div class="trace-legend"></div>
      <p>${t('点击方格，或用左右键换轮、上下键换进程。颜色按当前指标的 500 轮分布划分。','Pick a cell or use ← → for turns and ↑ ↓ for processes. Colors use all 500 turns for the selected metric.')}</p>
      <div class="trace-tools">
        <label>${process} <select class="trace-run">${options(trace.length)}</select></label>
        <label>${turn} <select class="trace-turn">${options(trace[0].turns.length)}</select></label>
        <button type="button" class="trace-prev">${t('上一轮','Previous')}</button>
        <button type="button" class="trace-next">${t('下一轮','Next')}</button>
      </div>
      <div class="trace-detail" aria-live="polite" aria-atomic="true"></div>
      <p>${t('SDK 窗口从首次 tool/call 通知到第八次 tool/result 通知，含排队和传输。CLI 记录 8 次 viewPath 内部各阶段耗时与相邻调用之间的 7 段间隔。两个时钟的区间有重叠，不能相加或相减。',
        'The SDK window spans the first tool/call through the eighth tool/result notification, including queuing and transport. CLI timings sum each stage of 8 viewPath calls and the 7 gaps between them. These clocks overlap. Do not add or subtract their readings.')}</p>
      <p class="scroll-hint">${t('左右滑动表格，查看完整的间隔占比。','Scroll sideways to view all columns, including gap share.')}</p>
      <div class="trace-scroll" tabindex="0"><table class="trace-summary">
        <caption>${t('各进程累计耗时（毫秒）','Cumulative times by process (ms)')}</caption>
        <thead>${headers([process,execution,windowName,editor,gaps,t('间隔占比','Gap share')])}</thead>
        <tbody>${runs.map((row,k) => `<tr><th scope="row"><button type="button" data-process="${k+1}">P${k+1}</button></th>${summary(row)}</tr>`).join('')}</tbody>
        <tfoot><tr><th scope="row">${t('中位数','Median')}</th>${summary(medians)}</tr></tfoot>
      </table></div>
      <p>${t('点击进程编号查看同一轮。每列独立取中位数，各列中位数不能相加。','Select a process to compare the same turn. Medians are computed independently per column and cannot be summed.')}</p>
      <details class="trace-phase"><summary>${t('原版分段 5/5 · 首次请求','Stock phases 5/5 · First request')} ${firstCount}/5</summary>
        <p>${t(`独立采样，不能与上图作配对比较。500 轮中有 ${ref} 轮超过 70 ms。即便只计每个进程最快的 90 轮，最短也要 ${fmt(fastest)} 秒。70 ms 仅为 7 秒全程预算除以 100 的参考值。首次请求另测，初始化限时 30 秒，缺样不报中位数。`,
          `Separate runs, unpaired with the heatmap. ${ref} of 500 turns exceeded 70 ms. Even the fastest 90 turns per process took at least ${fmt(fastest)} s. The 70 ms reference divides the full 7 s budget by 100. First requests ran separately with a 30 s initialization limit. Missing samples preclude a median.`)}</p>
        <div class="trace-scroll" tabindex="0"><table><caption>${t('原版分段与独立首次请求采样（毫秒）','Stock phases and separate first-request samples (ms)')}</caption>
          <thead>${headers([process,boot,execution,close,all,t('另测首次请求','Separate first request')])}</thead>
          <tbody>${phase.map((p,k) => `<tr><th scope="row">P${p.index}</th>${cells([p.bootMs,p.turnsMs,p.closeMs,p.totalMs].map(fmt))}${cells([phaseFirst[k].valid ? fmt(phaseFirst[k].firstMs) : timeout])}</tr>`).join('')}</tbody>
          <tfoot><tr><th scope="row">${t('中位数','Median')}</th>${cells(['bootMs','turnsMs','closeMs','totalMs'].map(key => fmt(median(phase.map(p => p[key])))))}<td>—</td></tr></tfoot>
        </table></div>
      </details>
      <details class="trace-compression"><summary>${t('早期压缩开关 · 完整配对','Earlier compression toggle · Complete pairs')} ${pairs}/6</summary>
        <p>${t(`${timeouts}/12 次 SDK 初始化在 15 秒超时。只有关闭压缩的两次完成，SDK 通知窗口占执行时间 ${range}。无法判断压缩的影响。`,
          `${timeouts}/12 SDK initializations timed out at 15 s. Only two uncompressed runs finished. Their SDK windows covered ${range} of execution. Compression effects are undetermined.`)}</p>
        <div class="trace-scroll" tabindex="0"><table><caption>${t('早期压缩实验','Early compression trials')}</caption>
          <thead>${headers([t('配对','Pair'),t('顺序','Order'),'zstd','none'])}</thead>
          <tbody>${compression.map(p => `<tr><th scope="row">${p.pair}</th>${cells([p.order.join(' → '), ...[p.zstd,p.none].map(side => side.valid ? ok : timeout)])}</tr>`).join('')}</tbody>
        </table></div>
      </details>
    </div>`
    const get = name => root.querySelector('.trace-' + name)
    const grid = get('grid')
    const tiles = Array.from(grid.querySelectorAll('[data-turn]'))
    const count = trace[0].turns.length
    let current, peak

    function paint() {
      get('metric').value = state.m
      const readings = trace.flatMap(r => r.turns.map(row => value(row,state.m)))
      const ranked = sorted(readings)
      const limits = [0.25,0.5,0.75,0.95].map(q => ranked[Math.floor(q * ranked.length)])
      peak = readings.indexOf(ranked.at(-1))
      tiles.forEach((tile,k) => {
        const x = readings[k]
        tile.dataset.level = limits.filter(limit => x >= limit).length
        tile.title = `P${tile.dataset.run} · ${turn} ${tile.dataset.turn} · ${metrics[state.m]} ${ms(x)}`
        tile.setAttribute('aria-label',tile.title)
      })
      get('legend').innerHTML = [ranked[0],...limits].map((x,k) =>
        `<span><i data-level="${k}"></i>${['Min','P25','P50','P75','P95'][k]} ${ms(x)}</span>`).join('')
      show(state.r,state.i)
    }

    function show(r,i,focus=false) {
      if (!trace[r]?.turns[i]) return
      state.r = r
      state.i = i
      if (current) {
        current.tabIndex = -1
        current.setAttribute('aria-selected','false')
      }
      current = tiles[r * count + i]
      current.tabIndex = 0
      current.setAttribute('aria-selected','true')
      if (focus) current.focus()
      get('run').selectedIndex = r
      get('turn').selectedIndex = i
      get('prev').disabled = i === 0
      get('next').disabled = i === count - 1
      Array.from(get('summary').tBodies[0].rows).forEach((tr,k) => tr.classList.toggle('trace-active',k === r))
      const row = trace[r].turns[i]
      const cli = inside(row) + row[7]
      get('detail').innerHTML = `<strong>P${r+1} · ${turn} ${i+1} / ${count}</strong>
        <dl>${[0,1,8,7].map(m => `<div><dt>${metrics[m]}</dt><dd>${ms(value(row,m))}</dd></div>`).join('')}</dl>
        <div class="trace-bars">${[2,3,4,5,6,7].map(m => `<div>
          <span>${metrics[m]}</span><meter min="0" max="${cli}" value="${row[m]}" aria-label="${metrics[m]}"></meter>
          <span>${ms(row[m])}</span></div>`).join('')}</div>`
    }

    get('metric').onchange = e => { state.m = Number(e.target.value); paint() }
    get('run').onchange = e => show(e.target.selectedIndex,state.i)
    get('turn').onchange = e => show(state.r,e.target.selectedIndex)
    get('prev').onclick = () => show(state.r,state.i-1)
    get('next').onclick = () => show(state.r,state.i+1)
    get('slowest').onclick = () => show(Math.floor(peak / count),peak % count)
    get('summary').onclick = e => {
      if (e.target.dataset.process) show(Number(e.target.dataset.process)-1,state.i)
    }
    grid.onclick = e => {
      const {run,turn} = e.target.dataset
      if (turn) show(Number(run)-1,Number(turn)-1,true)
    }
    grid.onkeydown = e => {
      if (e.altKey || e.ctrlKey || e.metaKey) return
      const {r,i} = state
      const move = {ArrowLeft:[r,i-1], ArrowRight:[r,i+1], ArrowUp:[r-1,i],
        ArrowDown:[r+1,i], Home:[r,0], End:[r,count-1]}[e.key]
      if (move) {
        e.preventDefault()
        show(...move,true)
      }
    }
    paint()
  }
})()
