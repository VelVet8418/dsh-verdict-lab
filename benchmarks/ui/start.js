function start() {
  by('language').onclick = () => {
    lang = lang==='zh' ? 'en' : 'zh'
    chrome()
    show()
  }
  by('download').onclick = () => {
    const url = URL.createObjectURL(new Blob([JSON.stringify(data,null,2)+'\n'],{type:'application/json'}))
    const link = document.createElement('a')
    link.href = url
    link.download = 'dsh-benchmarks-20261223.json'
    document.body.appendChild(link)
    link.click()
    link.remove()
    setTimeout(() => URL.revokeObjectURL(url),60000)
  }
  by('skip').onclick = e => { e.preventDefault(); page.focus(); page.scrollIntoView() }
  window.addEventListener('hashchange', () => show(true))
  chrome()
  show()
}
start()
})()
