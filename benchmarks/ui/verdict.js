// Offline evidence inspector. Only browser text nodes receive data from records.
window.renderVerdict = function renderVerdict(root, data, lang) {
  const { community, model, tools } = data
  const t = (zh, en) => lang === 'en' ? en : zh
  const add = (parent, tag, cls, value) => {
    const node = document.createElement(tag)
    if (cls) node.className = 'verdict-' + cls
    if (value != null) node.textContent = value
    parent.append(node)
    return node
  }
  const text = (parent, value) => add(parent, 'p', 'copy', value)
  const ratio = (n, total) => n == null ? '—' : n + '/' + total
  const verdict = value => value == null ? '—' : value ? t('通过', 'Pass') : t('未过', 'Fail')
  function table(parent, cls, headers) {
    const el = add(parent, 'table', cls)
    const tr = add(add(el, 'thead'), 'tr')
    headers.forEach(label => { add(tr, 'th', '', label).scope = 'col' })
    const body = add(el, 'tbody')
    return (cells, mark = []) => {
      const row = add(body, 'tr')
      cells.forEach((label, i) => {
        const cell = add(row, i ? 'td' : 'th', mark[i] === false ? 'negative' : '', label)
        if (!i) cell.scope = 'row'
      })
    }
  }

  root.replaceChildren()
  const page = add(root, 'div', 'page')
  const section = add(page, 'section', 'part')
  const head = add(section, 'div', 'head')
  add(head, 'h2', '', t('未作答也能通过 33/62 项检查，整题得分 0/15', 'Untouched starter files passed 33/62 checks and 0/15 tasks'))
  const units = add(head, 'div', 'switch')
  units.setAttribute('role', 'group')
  units.setAttribute('aria-label', t('计数单位', 'Count by'))
  const packs = community.controls.packs
  const tasks = packs.flatMap(p => p.tasks)
  const allChecks = tasks.flatMap(task => task.checks)
  const names = [t('基础', 'Starter'), t('长任务', 'Long'), t('高难度', 'Hard')]
  const sides = [['blank', t('未作答', 'Untouched')], ['reference', t('合成参照', 'Reference solution')]]
  const chart = add(section, 'div', 'chart')
  chart.setAttribute('aria-live', 'polite')
  chart.setAttribute('aria-atomic', 'true')
  let byTask = true
  for (const [key, label] of [['tasks', t('整题', 'Tasks')], ['checks', t('单项检查', 'Checks')]]) {
    const button = add(units, 'button', 'unit', label)
    button.type = 'button'
    button.dataset.unit = key
    button.addEventListener('click', () => { byTask = key === 'tasks'; draw() })
  }
  function draw() {
    for (const button of units.children) {
      button.setAttribute('aria-pressed', String((button.dataset.unit === 'tasks') === byTask))
    }
    const source = byTask ? tasks : allChecks
    const passed = (entry, side) => byTask ? entry.checks.every(c => c[side]) : entry[side]
    chart.replaceChildren()
    const scale = add(chart, 'div', 'scale')
    for (const [i, pack] of packs.entries()) {
      add(scale, 'span', '', names[i] + ' · ' + (byTask ? pack.tasks.length : pack.totals.checks))
    }
    for (const [side, name] of sides) {
      const band = add(chart, 'div', 'band')
      const key = add(band, 'div', 'key')
      add(key, 'span', '', name)
      add(key, 'strong', '', ratio(source.filter(x => passed(x, side)).length, source.length))
      const grid = add(band, 'div', 'cells')
      grid.setAttribute('aria-hidden', 'true')
      for (const pack of packs) {
        const part = add(grid, 'div', 'pack')
        for (const task of pack.tasks) {
          const slab = add(part, 'div', 'slab')
          const items = byTask ? [task] : task.checks
          slab.title = task.id + ' · ' + ratio(items.filter(x => passed(x, side)).length, items.length)
          for (const item of items) add(slab, 'span', passed(item, side) ? 'yes' : 'no')
        }
      }
    }
    chart.classList.toggle('verdict-by-check', !byTask)
    const key = add(chart, 'div', 'legend')
    add(key, 'span', 'pass', t('通过', 'Passed'))
    add(key, 'span', 'fail', t('未过', 'Failed'))
    add(key, 'span', '', byTask
      ? t('每格一题。所有检查通过才算整题通过。', 'Each cell is a task. Every check must pass.')
      : t('每格一项检查，按题分组。', 'One cell per check, grouped by task.'))
  }
  draw()
  text(section, t('社区题库的两次完整复测结果相同。预置文件未作答的工作区和合成参照都由脚本准备，未调用模型。下方展示第一个完整对照的各项记录。',
    'Both full runs of the community suite gave the same totals. Scripts prepared both workspaces without a model. Inspect the first complete run below.'))
  const choose = add(section, 'label', 'choose')
  add(choose, 'span', '', t('按题查看', 'Inspect a task'))
  const select = add(choose, 'select', 'task')
  for (const [i, pack] of packs.entries()) {
    const group = add(select, 'optgroup')
    group.label = names[i]
    for (const task of pack.tasks) {
      const n = task.checks.length
      add(group, 'option', '', task.id + '  (' + task.blankChecks + '/' + n + ' · ' + task.referenceChecks + '/' + n + ')').value = task.id
    }
  }
  const detail = add(section, 'div', 'detail')
  detail.setAttribute('aria-live', 'polite')
  function inspect() {
    const task = tasks.find(item => item.id === select.value)
    detail.replaceChildren()
    const addRow = table(detail, 'checks', [t('检查与目标', 'Check and target'), t('未作答', 'Untouched'), t('参照', 'Reference')])
    for (const c of task.checks) {
      addRow([[c.check, c.target, c.field].filter(Boolean).join(' · '), verdict(c.blank), verdict(c.reference)], [true, c.blank, c.reference])
    }
    if (task.id === 'plugin-mcp-bridge') {
      const retest = ratio(community.focused.filter(x => x.ok).length, community.focused.length)
      text(detail, t('参照交付只有这道题未过。命令限时 150 ms，单独复测通过 ' + retest + '。该复测单独计数。',
        'Only this reference task failed. The command had a 150 ms limit. Separate retests passed ' + retest + ' and are excluded from the full runs.'))
    }
  }
  select.value = 'plugin-mcp-bridge'
  select.addEventListener('change', inspect)
  inspect()

  const review = add(page, 'section', 'part')
  add(review, 'h2', '', t('缺少 final 时，何时该暂缓？', 'What if the final event is missing?'))
  text(review, t('Pi ' + model.pi + ' 中的 ' + model.model + ' 判读了两组新断言。旧题 R03 人为删去了 final。模型仍给出 VSU，事后加上的规则将其改为 HOLD（暂缓）。',
    'In Pi ' + model.pi + ', ' + model.model + ' reviewed two new sets of assertions. In archived R03, the final event was deliberately removed. The model still returned VSU. A later guard changed it to HOLD.'))
  const summary = table(review, 'summary', [t('判读记录', 'Review'), t('原回答吻合', 'Matched'), t('加规则后', 'With guard')])
  for (const r of [model.archive, ...model.runs]) {
    summary([r.id ? t('新题 ', 'Set ') + r.id : t('旧题回放', 'Archive'), ratio(r.matched, r.n), ratio(r.guardedMatched, r.n)], [true, r.matched === r.n])
  }
  text(review, t('新题中 3 条缺少 final 的断言都得到 HOLD。规则未改变两组新回答。题目共享场景，不能据此估算模型准确率或 DSH 性能。',
    'All three new missing-final examples received HOLD. The guard changed neither new set. Shared scenarios limit generalization to model accuracy or DSH performance.'))
  const handoff = add(review, 'div', 'handoff')
  add(handoff, 'strong', '', t('台账写 FIX，建议却是 KILL', 'The ledger says FIX, but the proposal says KILL'))
  text(handoff, t('证据完整时，guard 会传回格式合格的 KILL。示例队列还要求建议符合报告，所以返回 HOLD。可在离线源码的 first-use 目录运行 python dispatch.py L47。', 'With complete evidence, guard passes KILL through. This queue also checks the report and returns HOLD. In the source archive, run python dispatch.py L47 inside first-use.'))
  const link = add(handoff, 'a', '', t('在 GitHub 查看 14 份回执、代码和试用回放 ↗', 'View all 14 receipts, code and the walkthrough on GitHub ↗'))
  link.href = 'https://github.com/VelVet8418/dsh-verdict-lab/tree/main/first-use'
  link.target = '_blank'
  link.rel = 'noopener noreferrer'
  const kinds = {
    complete: '完整记录', 'wrong-stop': '终止原因不符', 'missing-final': '缺少 final', 'wrong-call': '工具调用不符',
    'duplicate-echo': '回传重复', 'missing-exit': '缺少退出码', 'failed-tool': '工具出错', 'extra-final': '多出 final',
    partial: '不完整', 'missing-echo': '缺少回传', 'extra-result': '多出结果', 'mismatched-exit': '退出码不符',
    'wrong-output': '输出不符', 'process-error': '进程出错',
  }
  for (const r of model.runs) {
    const more = add(review, 'details', 'cases')
    add(more, 'summary', '', t('核对 ' + r.id + ' 组的 ' + r.n + ' 条断言', 'Inspect ' + r.n + ' assertions in set ' + r.id))
    const row = table(more, 'assertions', [t('样本', 'Case'), t('预期', 'Expected'), t('模型', 'Model'), t('规则后', 'Guarded')])
    for (const x of r.rows) {
      row([x.id + ' · ' + t(kinds[x.kind] || x.kind, x.kind), x.expected, x.actual ?? '—', x.guarded ?? '—'],
        [true, true, x.actual === x.expected, x.guarded === x.expected])
    }
  }

  const first = add(page, 'section', 'part')
  first.id = 'first-log'
  const { logFirst, filesFirst, logChecks } = data
  add(first, 'h2', '', t('同一份日志，分开看两次交付', 'One log, two different delivery conditions'))
  const firstRows = table(first, 'summary', [t('交付方式', 'Condition'), t('退出码', 'CLI exit'), t('结果', 'Outcome')])
  firstRows([t('首次纯文本', 'Text only'), logFirst.cliExit, logFirst.failure === 'not_strict_json'
    ? t('未通过严格 JSON 解析', 'Strict JSON failed') : '—'], [true,true,false])
  firstRows([t('限定工具写文件', 'File tools'), filesFirst.cliExit, t('报告匹配', 'Matched')])
  text(first, t('首次回答原文没有保留，无法判断解析失败的原因。追加的工具题读写各一次，报告包含 ',
    'The original text was not retained. The cause of the parse failure is unknown. The follow-up used one read and one write. Its report counted ') +
    filesFirst.output.total + t(' 行、', ' lines and ') + filesFirst.output.uniqueIps +
    t(' 个不同 IP，最高频路径为 ', ' distinct IPs. The top path was ') + filesFirst.output.topPath +
    t('。两次任务条件不同，无法推断工具带来的收益。', '. Different conditions prevent a causal comparison.'))
  const controls = table(first, 'summary', [t('检查对象', 'Report'), t('原有检查', 'Original'), t('加完整对象检查', 'With exact object')])
  logChecks.forEach((x,i)=>controls([i?t('人工增加一项字段','Synthetic extra field'):t('实际文件','Delivered file'),
    ratio(x.original, x.passed.length-1),ratio(x.withObject,x.passed.length)], [true,true,x.passed.every(Boolean)]))
  text(first, t('人工增加的字段也通过了原有五项检查。这是一条验收器对照，单独计数。',
    'An extra field also passed the original five checks. This synthetic control is scored separately.'))

  const delivery = add(page, 'section', 'tools')
  add(delivery, 'h2', '', t('限定工具的日志交付', 'Log reports with restricted tools'))
  if (!tools?.runs?.length) {
    text(delivery, t('尚无交付回执。', 'No delivery receipts yet.'))
    return
  }
  text(delivery, t('Pi ' + tools.pi + ' 与 ' + tools.model + ' 处理合成日志。按实际工具顺序、文件和字段独立验收，共通过 ' + ratio(tools.passed, tools.n) + ' 道。展开可核对预期与实际值。',
    'Pi ' + tools.pi + ' and ' + tools.model + ' processed synthetic logs. Tool order, files and fields were checked separately. ' + ratio(tools.passed, tools.n) + ' tasks passed. Expand a receipt to compare values.'))
  const labels = { tie: '同频路径', empty: '空日志', unicode: '多语言路径', mixed: '混合记录' }
  const tests = { sequence: '工具顺序', unchanged: '输入未变', strict: '严格格式', total: '有效行数', uniqueClients: '去重客户端数', topPath: '最高频路径' }
  for (const r of tools.runs) {
    const more = add(delivery, 'details', 'receipt')
    const label = add(more, 'summary')
    add(label, 'span', '', t(labels[r.id] || r.id, r.id))
    add(label, 'span', 'sequence', r.tools?.join(' → ') || '—')
    add(label, 'strong', r.status === 'pass' ? 'positive' : 'negative', r.status === 'failed' ? t('执行失败', 'Run failed') : verdict(r.status === 'pass'))
    const row = table(more, 'fields', [t('验收项', 'Check'), t('预期', 'Expected'), t('交付', 'Actual'), t('判定', 'Result')])
    for (const key of Object.keys(tests)) {
      const field = Object.hasOwn(r.expected ?? {}, key)
      const value = x => Object.hasOwn(x ?? {}, key) ? JSON.stringify(x[key]) : '—'
      const expected = { sequence: 'read → write', unchanged: r.inputSha256?.slice(0, 8), strict: 'true' }
      const actual = { sequence: r.tools?.map(name => name.split('_')[0]).join(' → '), unchanged: r.observedSha256?.slice(0, 8), strict: r.checks?.strict?.toString() }
      const label = key === 'unchanged' ? t('输入哈希前 8 位', 'Input hash prefix') : t(tests[key], key)
      row([label, field ? value(r.expected) : expected[key] ?? '—', field ? value(r.actual) : actual[key] ?? '—', verdict(r.checks?.[key])], [true, true, true, r.checks?.[key]])
    }
  }
}
