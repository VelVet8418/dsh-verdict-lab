;(() => {
'use strict'
const by = id => document.getElementById(id)
const data = JSON.parse(by('records').textContent)
const page = by('content')
const pages = ['score', 'boot', 'pairs', 'trace', 'verdict', 'peer']
const titles = [
  ['计时结果', 'Timings'], ['启动对照', 'SDK launch'], ['配对实验', 'Paired tests'], ['逐轮追踪', 'Turn trace'],
  ['验收题', 'Grading'], ['本机对照', 'My receipt'],
]
let lang = 'zh', platform = 'win32', day = '2026-12-22', active = ''
let pairHost = 'win32', pairField = 'turnsMs', chosen = 2, burstWidth = 32
const t = (cn, en) => lang === 'zh' ? cn : en
const n = (x, d = 2) => Number.isFinite(x) ? x.toFixed(d) : '—'
const med = xs => {
  const s = [...xs].sort((a,b) => a-b)
  const half = s.length / 2
  return s.length ? (s[Math.floor(half)] + s[Math.ceil(half)-1])/2 : null
}
const pct = (x, y) => n(100*x/y, 4) + '%'
const numbered = x => (x < 10 ? '0' : '') + x
const machines = [['win32','Windows'], ['linux','Linux']]
const tag = status => ({
  OK: t('达标','Within'), OVER: t('超时长预算','Over budget'), MISSING: t('缺样','Incomplete'),
  init_timeout: t('初始化超时','Init timeout'), profile_timeout: t('场景超时','Profile timeout'),
  worker_timeout: t('进程超时','Worker timeout'), unattempted: t('未执行','Not started'),
  failed: t('失败','Failed'), complete: t('完成','Complete'),
})[status] || '—'
const buttonGroup = (id, title, opts, selected) =>
  '<div class="seg" role="group" aria-label="'+title+'" id="'+id+'">' + opts.map(([v,label]) =>
    '<button type="button" data-pick="'+v+'" aria-pressed="'+(v===selected)+'">'+label+'</button>').join('')+'</div>'
function bind(id, callback) {
  for (const b of by(id).querySelectorAll('button')) b.onclick = () => {
    if (b.getAttribute('aria-pressed') === 'true') return
    const v = b.dataset.pick
    const top = b.getBoundingClientRect().top
    callback(v)
    const button = by(id)?.querySelector('[data-pick="'+v+'"]')
    if (button) {
      button.focus({preventScroll: true})
      window.scrollBy(0, button.getBoundingClientRect().top - top)
    }
  }
}
function table(head, body, classes = '') {
  return '<table class="btable '+classes+'"><thead><tr>'+head.map(label=>'<th scope="col">'+label+'</th>').join('')+
    '</tr></thead><tbody>'+body.map(row=>'<tr><th scope="row">'+row[0]+'</th>'+row.slice(1).map(v=>'<td>'+v+'</td>').join('')+'</tr>').join('')+'</tbody></table>'
}
const lab = 'https://github.com/VelVet8418/dsh-verdict-lab'
const path = folder => lab + (/\.(md|json|py|mjs)$/.test(folder)?'/blob/':'/tree/') + 'v0.2.0/'
const jump = (folder,label) => '<a href="'+path(folder)+folder+'" target="_blank" rel="noreferrer">'+label+' ↗</a>'
function chrome() {
  const title = t('基准与验收','Benchmarks & grading')
  document.documentElement.lang = t('zh-CN','en')
  by('issue').textContent = t('独立复现实验  /  2026.12.20–23','Independent replication  /  20–23 Dec 2026')
  by('language').textContent = t('English','中文')
  by('language').lang = t('en','zh-CN')
  by('skip').textContent = t('跳至正文','Skip to content')
  by('download').innerHTML = '<svg viewBox="0 0 20 20" width="17" height="17" aria-hidden="true"><path d="M10 2v11m-5-5 5 5 5-5M3 13v4h14v-4" stroke="currentColor" fill="none" stroke-width="1.6"/></svg>'+t('导出数据','Export data')
  by('download').title = t('下载内置公开数据，不含你导入的回执','Download published data only. Excludes imported receipts.')
  by('pages').setAttribute('aria-label',title)
  by('pages').innerHTML = pages.map((p,i) => '<a href="#'+p+'" data-page="'+p+'"><span aria-hidden="true">0'+(i+1)+'</span>'+t(...titles[i])+'</a>').join('')
  by('pages').querySelectorAll('a').forEach(a=>a.onclick = e=>{
    if (e.ctrlKey||e.metaKey||e.shiftKey||e.altKey) return
    if (a.dataset.page === active && location.hash !== '#history') {
      e.preventDefault()
      page.focus({preventScroll:true})
      window.scrollTo(0,0)
    }
  })
  by('notes').innerHTML = '<div>DSH Verdict Lab · v0.2.0<br>'+t('非官方 · AI 辅助 · 合成数据 · 本页可离线使用',
    'Unofficial · AI-assisted · Synthetic tasks · Offline-ready')+'</div><div>'+
    jump('benchmarks',t('方法与原始数值','Methods & measurements'))+
    jump('demo',t('270 份输入','270 inputs'))+
    jump('trip-card',t('示例插件','Sample plugin'))+'</div>'
}
function show(focus = false) {
  const hash = location.hash.slice(1)
  if (hash === 'content' && active) { page.focus(); return }
  active = hash==='history' ? 'pairs' : pages.includes(hash) ? hash : 'score'
  const name = hash==='history' ? t('重开历史','Reopen history') : t(...titles[pages.indexOf(active)])
  document.title = name + ' · DSH Verdict Lab'
  for (const a of by('pages').children) {
    if (a.dataset.page === active) a.setAttribute('aria-current','page')
    else a.removeAttribute('aria-current')
  }
  page.setAttribute('aria-label',name)
  page.dataset.view = active
  page.replaceChildren()
  if (active==='score') score()
  if (active==='boot') bootView()
  if (active==='pairs') hash==='history' ? historyView() : paired()
  if (active==='trace') window.renderTrace(page, data.diagnostics, lang)
  if (active==='verdict') window.renderVerdict(page, data, lang)
  if (active==='peer') window.renderPeer(page, data.host, lang, data.linuxHost)
  if (focus) { page.focus({preventScroll:true}); window.scrollTo(0,0) }
}
