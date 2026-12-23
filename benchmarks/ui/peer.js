// Compare timing receipts in memory. No storage, remote resources, or raw labels.
;(() => {
  const first = 'first-request'
  const agent = 'agent-continuation'
  const excess = 'first-conversation'
  const specs = [
    [first, excess, 250, '首次额外等待', 'First-request excess'],
    [agent, 'request-history', 297, '用 800 轮历史构建 40 次请求', '40 requests from 800 turns'],
    [agent, 'tool-continuation', 1125, '恢复后执行 20 轮工具', '20 tool turns after resume'],
    [agent, 'catalog', 1125, '列举 16 个子会话', 'List 16 child sessions'],
    [agent, 'profile-continuation', 7000, '启动、执行 100 轮并关闭', 'Launch, run 100 turns and close'],
  ]
  const slots = [1, 2, 3, 4, 5]
  const stateByHost = new WeakMap()

  // Mirror the exporter and recalculate scored medians from unrounded samples.
  function decode(raw, host, linuxHost) {
    function require(ok) {
      if (!ok) throw new Error('invalid receipt')
    }
    let keyCount = 0
    function fields(obj, keys) {
      require(obj && typeof obj === 'object' && !Array.isArray(obj))
      require(Object.keys(obj).length === keys.length && keys.every(k => Object.hasOwn(obj, k)))
      keyCount += keys.length
    }
    const data = JSON.parse(raw)
    fields(data, ['schema', 'commit', 'releaseVersion', 'node', 'platform', 'arch', 'runs'])
    const archive = data.platform === 'linux' ? linuxHost : host
    require(archive && data.schema === 'dsh-peer-v1' && data.commit === archive.commit && data.releaseVersion === archive.releaseVersion)
    require((data.platform === 'win32' && ['x64', 'arm64', 'ia32'].includes(data.arch)) ||
      (data.platform === 'linux' && data.arch === 'x64'))
    require(typeof data.node === 'string' && /^v24\.\d{1,3}\.\d{1,3}$/.test(data.node))
    require(Array.isArray(data.runs) && data.runs.length >= 1 && data.runs.length <= 4)
    const seen = new Set()
    for (const [i, run] of data.runs.entries()) {
      fields(run, ['suite', 'attempt', 'exit', 'workers', 'detail', 'metrics'])
      const { suite, attempt, exit, workers, detail, metrics } = run
      require([first, agent].includes(suite) && [1, 2].includes(attempt) && [null, 0, 1].includes(exit))
      require(['present', 'absent'].includes(detail))
      const seeds = suite === first ? 0 : 2
      require(Number.isInteger(workers) && workers >= 0 && workers <= (seeds ? 22 : 5))
      if (attempt === 1) require(!seen.has(suite))
      else {
        const prev = data.runs[i - 1]
        require(prev && prev.suite === suite && prev.attempt === 1 && prev.exit !== 0)
      }
      seen.add(suite)
      const selected = specs.filter(s => s[0] === suite)
      fields(metrics, selected.map(s => s[1]))
      let workersUsed = Math.min(workers, seeds)
      for (const [, key, budget] of selected) {
        const m = metrics[key]
        fields(m, ['budgetMs', 'samplesMs', 'medianMs', 'status', 'failedSample', 'unattempted', 'unknown'])
        const values = m.samplesMs
        require(m.budgetMs === budget && Array.isArray(values) && values.length <= 5)
        require(values.every(v => Number.isFinite(v) && (key === excess || v >= 0)))
        const failed = m.failedSample !== null
        if (failed) require(m.failedSample === values.length + 1 && m.failedSample <= 5)
        const count = values.length + Number(failed)
        workersUsed += count
        if (detail === 'absent') require(count === 0)
        for (const [name, expected] of [['unknown', 'absent'], ['unattempted', 'present']]) {
          const list = m[name]
          const rest = detail === expected ? slots.slice(count) : []
          require(Array.isArray(list) && list.length === rest.length && rest.every((v, j) => v === list[j]))
        }
        if (m.status === 'MISSING') require(m.medianMs === null)
        else {
          require(values.length === 5 && m.medianMs === [...values].sort((a, b) => a - b)[2])
          require(m.status === (m.medianMs > budget ? 'OVER' : 'OK'))
        }
        if (exit === 0 && detail === 'present') require(values.length === 5 && m.status !== 'OVER')
      }
      if (detail === 'present') require(workersUsed === workers)
    }
    // JSON.parse collapses duplicate keys. Valid v1 fields contain no ':' in strings.
    require((raw.match(/:/g) || []).length === keyCount)
    return data
  }

  window.renderPeer = function renderPeer(root, host, lang, linuxHost) {
    const zh = lang === 'zh'
    const t = (cn, en) => zh ? cn : en
    const fmt = v => Math.abs(v) >= 1e7 || (v !== 0 && Math.abs(v) < .005) ? v.toExponential(2) : v.toFixed(2)
    const state = stateByHost.get(host) || { dates: {}, receipt: null, example: false, request: 0, platform: 'win32' }
    if (!linuxHost && state.platform === 'linux') {
      state.platform = 'win32'
      state.receipt = null
    }
    stateByHost.set(host, state)
    state.request++
    function add(parent, tag, cls, text) {
      const element = document.createElement(tag)
      if (cls) element.className = 'peer-' + cls
      if (text != null) element.textContent = text
      parent.append(element)
      return element
    }
    root.replaceChildren()
    const wrap = add(root, 'div', 'wrap')
    add(wrap, 'h2', 'headline', t('把复测回执放在一起看', 'Compare a local rerun'))
    const platforms = linuxHost ? t('Windows 或 Linux x64', 'Windows or Linux x64') : 'Windows'
    add(wrap, 'p', 'lead', t('选择 receipt.py 导出的 ' + platforms + ' 回执，自动匹配同平台存档。文件只在此页内存中读取。',
      'Open a ' + platforms + ' receipt from receipt.py to match its platform archive. Files stay in this page’s memory.'))
    const controls = add(wrap, 'div', 'controls')
    const choose = add(controls, 'label', 'choose', t('打开回执 JSON', 'Open receipt JSON'))
    const input = add(choose, 'input', 'file')
    input.type = 'file'
    input.id = 'peer-file'
    input.accept = '.json,application/json'
    function button(id, label) {
      const b = add(controls, 'button', 'button', label)
      b.type = 'button'
      b.id = id
      return b
    }
    const example = button('peer-example', t('载入 12 月 20 日示例', 'Load Dec 20 example'))
    const linux = linuxHost && button('peer-linux', t('查看 Linux 存档', 'View Linux archive'))
    const clear = button('peer-clear', t('清空对照', 'Clear receipt'))
    const guide = add(wrap, 'details', 'guide')
    add(guide, 'summary', '', t('如何生成回执？', 'How do I generate a receipt?'))
    add(guide, 'p', '', t('在仓库根目录执行下列命令，把 run-ABC123 换成 run-host.mjs 生成的目录。',
      'Run this from the repository root. Replace run-ABC123 with the directory produced by run-host.mjs.'))
    add(guide, 'code', '', 'python -I -B -X utf8 benchmarks/peer/receipt.py "run-ABC123" -o peer.json')
    add(guide, 'p', '', t('选择新文件 peer.json。支持 DSH 9e7a095、0.3.0-rc.4、' + platforms + ' 和 Node 24。此页检查字段与计分是否一致，无法核实文件来源。',
      'Open the new peer.json. Supported versions are DSH 9e7a095, 0.3.0-rc.4, ' + platforms + ' and Node 24. Validation checks internal consistency only.'))
    if (linuxHost) add(guide, 'p', '', t('Linux 使用 linux.patch 调整跑分环境。回执只含首次请求和智能体续跑两套计时，跳过 session-open。',
      'Linux uses the linux.patch runner. The receipt covers first-request and agent-continuation only. It skips session-open.'))
    const error = add(wrap, 'p', 'error')
    error.id = 'peer-error'
    error.setAttribute('role', 'alert')
    const status = add(wrap, 'p', 'status')
    status.id = 'peer-status'
    status.setAttribute('role', 'status')
    const header = add(wrap, 'div', 'grid')
    header.classList.add('peer-head')
    const note = add(header, 'div', 'caption')
    add(note, 'b', '', t('中位数（毫秒）', 'Median in milliseconds'))
    add(note, 'span', '', t('竖线为预算，展开看各样本。', 'Ticks mark budgets. Expand for samples.'))
    const label = add(header, 'label', 'heading')
    const archiveName = add(label, 'span')
    const day = add(label, 'select', 'day')
    day.id = 'peer-day'
    const otherHeader = add(header, 'div', 'heading')
    const results = add(wrap, 'div', 'results')
    results.id = 'peer-results'
    add(wrap, 'p', 'foot', t('同一行的横条共用刻度。首次额外等待按首次减随后三次的中位数计算，允许负值。其余指标为总耗时。五份样本和计分证据齐全才显示中位数。不同负载下的差异不能证明提速。',
      'Each row uses one scale. First-request excess subtracts the median of the next three waits and can be negative. Other values are totals. Medians need five samples and a score. Differences across runs do not establish a speedup.'))

    function sample(metric, i) {
      if (!metric) return '—'
      if (i <= metric.samplesMs.length) return fmt(metric.samplesMs[i - 1])
      if (metric.failedSample === i) return metric.cause ? t('初始化超时', 'Init timeout') : t('进程失败', 'Worker failed')
      if (metric.unattempted?.includes(i)) return t('未执行', 'Not run')
      return t('未知', 'Unknown')
    }
    function cell(parent, which, metric, domain, span, budget) {
      const box = add(parent, 'div', which)
      if (!metric) {
        add(box, 'span', 'absent', t('无对应轮次', 'No matching attempt'))
        return
      }
      if (metric.status === 'MISSING') {
        let reason = t('缺样', 'Incomplete')
        if (metric.unknown?.length) reason = t('缺明细', 'No details')
        if (metric.samplesMs.length === 5) reason = t('缺计分证据', 'No score')
        add(box, 'strong', 'missing', reason + ' · ' + metric.samplesMs.length + '/5')
        return
      }
      const over = metric.status === 'OVER'
      const amount = metric.medianMs
      const line = add(box, 'div', 'amount')
      add(line, 'strong', 'number', fmt(amount))
      add(line, 'span', over ? 'over' : 'ok', over ? t('超限', 'Over') : t('达标', 'Met'))
      const rail = add(box, 'div', 'rail')
      rail.setAttribute('aria-hidden', 'true')
      const pos = v => ((v / domain - span[0]) / (span[1] - span[0]) * 100) + '%'
      const bar = add(rail, 'i', over ? 'over' : 'ok')
      bar.style.left = pos(Math.min(0, amount))
      bar.style.width = (Math.abs(amount) / domain / (span[1] - span[0]) * 100) + '%'
      if (span[0] < 0) add(rail, 'i', 'zero').style.left = pos(0)
      add(rail, 'i', 'tick').style.left = pos(budget)
    }
    function redraw() {
      const imported = state.receipt
      const isLinux = state.platform === 'linux'
      const archive = isLinux ? linuxHost : host
      const platform = isLinux ? 'Linux' : 'Windows'
      const days = [...new Set(archive.runs.map(r => r.day))].sort()
      const onDay = date => archive.runs.filter(r => r.day === date)
      archiveName.textContent = platform + t(' 存档日期', ' archive date')
      day.replaceChildren()
      for (const date of [...days].reverse()) add(day, 'option', '', date).value = date
      day.value = state.dates[state.platform] || days.at(-1)
      day.disabled = days.length === 1
      const reference = onDay(day.value)
      const other = state.example ? onDay(days[0]) : imported?.runs
      clear.disabled = !other && !isLinux
      otherHeader.replaceChildren()
      add(otherHeader, 'span', '', state.example ? t('内置示例', 'Example') : t('复测回执', 'Rerun receipt'))
      add(otherHeader, 'b', '', state.example ? days[0] : imported ? imported.node + ' · ' + imported.arch : t('待选择', 'Not selected'))
      status.textContent = other
        ? (state.example ? t('示例已载入', 'Example loaded') : t('回执格式与计分一致', 'Receipt checks passed')) +
          t('，共 ' + other.length + ' 轮。', ' · ' + other.length + ' attempts.')
        : isLinux
          ? t('仅显示 Linux 存档。打开 Linux x64 回执即可逐轮对照。', 'Showing the Linux archive only. Open a Linux x64 receipt to compare attempts.')
          : t('可先载入示例查看 Windows 两天的记录。', 'Load the example to compare two Windows dates.')
      status.textContent += t(' 同平台的硬件和负载也可能不同。', ' Hardware and load can differ within a platform.')
      results.replaceChildren()
      const expanded = new Set(state.open || [])
      for (const [suite, key, budget, cn, en] of specs) {
        for (const attempt of [1, 2]) {
          const find = list => list?.find(r => r.suite === suite && r.attempt === attempt)
          const runs = [find(reference), find(other)]
          if (!runs.some(Boolean)) continue
          const [a, b] = runs.map(r => r?.metrics[key])
          const nums = [a?.medianMs ?? 0, b?.medianMs ?? 0, budget]
          const domain = Math.max(...nums.map(Math.abs))
          const span = [Math.min(0, ...nums) / domain, Math.max(...nums) / domain * 1.05]
          const row = add(results, 'details', 'row')
          row.dataset.key = key
          row.dataset.attempt = String(attempt)
          const id = key + '-' + attempt
          row.open = expanded.has(id)
          row.addEventListener('toggle', () => {
            if (!results.contains(row) || !row.isConnected) return
            if (row.open) expanded.add(id)
            else expanded.delete(id)
            state.open = [...expanded]
          })
          const summary = add(row, 'summary', 'grid')
          const name = add(summary, 'div', 'key')
          add(name, 'b', '', t(cn, en))
          add(name, 'span', '', (attempt === 1 ? t('首轮', 'Initial') : t('整文件重试', 'File retry')) +
            t(' · 预算 ', ' · Budget ') + budget + ' ms')
          cell(summary, 'baseline', a, domain, span, budget)
          if (other) cell(summary, 'other', b, domain, span, budget)
          else add(summary, 'div', 'other', '—')
          const detail = add(row, 'div', 'detail')
          for (const i of slots) {
            const item = add(detail, 'div', 'grid')
            add(item, 'span', 'index', t('样本 ', 'Sample ') + i)
            add(item, 'span', 'sample', sample(a, i))
            add(item, 'span', 'sample', sample(b, i))
          }
          const footer = add(detail, 'div', 'grid')
          add(footer, 'span', 'index', t('文件退出码', 'Suite exit'))
          for (const run of runs) add(footer, 'span', 'sample', run ? run.exit ?? t('异常', 'Abnormal') : '—')
        }
      }
    }
    day.onchange = () => {
      state.dates[state.platform] = day.value
      redraw()
    }
    function reset(exampleMode, receipt = null, platform = receipt?.platform || 'win32') {
      state.request++
      state.platform = platform
      state.example = exampleMode
      state.receipt = receipt
      error.textContent = ''
      input.value = ''
      redraw()
    }
    example.onclick = () => reset(true)
    if (linux) linux.onclick = () => reset(false, null, 'linux')
    clear.onclick = () => { reset(false); input.focus() }
    input.onchange = async () => {
      const file = input.files[0]
      if (!file) return
      const token = ++state.request
      input.value = ''
      try {
        if (file.size > 32 * 1024) throw new Error('size')
        const data = decode(await file.text(), host, linuxHost)
        if (token === state.request && wrap.isConnected) reset(false, data)
      } catch {
        if (token !== state.request || !wrap.isConnected) return
        reset(false)
        error.textContent = t('未载入。请用 receipt.py 重新导出 32 KiB 以内的 dsh-peer-v1 文件，并核对版本和样本。',
          'Load failed. Use receipt.py to export a dsh-peer-v1 file up to 32 KiB. Check the version and samples.')
      }
    }
    redraw()
  }
})()
