const sections={plugin:'01　安装前后',skills:'02　Skill 目录',text:'03　中文输出',bmk:'04　报告多了一个键',bench:'05　会话性能',community:'06　社区讨论'}
const table=(heads,rows)=>`<div class="note-table"><table><thead><tr>${heads.map(x=>`<th scope="col">${esc(x)}</th>`).join('')}</tr></thead><tbody>${rows.map(row=>`<tr>${row.map(x=>`<td>${esc(x)}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`
function note(id){
  const p=db.plugin,t=db.text,s=db.skills,b=db.bmk
  const examples={
    plugin:['一个插件，七次全新会话',
      '在新 profile 中离线安装 Trip Card。先确认未安装时工具不可见，再启动 6 个进程。这里的 Python 码由插件自己报告。',
      table(['预设','工具','Python','行程判定'],p.runs.slice(1).map((r,i)=>[r.plan,r.status,r.exit??'—',['预算未定','预算违反','预算满足','时间违反','空输入，无报告','参数错误'][i]])),
      '这套独立插件使用 40 元预算，B 下调至 39 元。安装时有 peer 依赖警告。回环脚本指定调用，未测模型是否主动选用。','trip-card/README.md'],
    skills:['同一个子目录，三种项目根',
      '从 repo/lab/src 启动。每一层放两个名字都不一样的技能，看首个请求包含哪一层的简介与正文。',
      table(['Git 标记','当前项目技能','所选根'],s.rows.slice(1,4).map((r,i)=>[['顶层','顶层和中层','无'][i],r.catalog.filter(x=>!['UA','UD'].includes(x)).join(' · '),['repo','repo/lab','repo/lab/src'][i]])),
      '12 项观察均符合文档。两个合成用户根的技能始终可见。简介被发现、正文被注入、工具能调用分别核对。','skills/README.md'],
    text:['能解析的 JSON，也会丢掉城市名',
      'Windows · pwsh 7.7.0 · 只读模式。完整结果也出现在第三次回环请求里，两行诊断都保留。',
      table(['字段','预期','实际','是否一致'],Object.keys(t.expected.record).map(k=>[k,t.expected.record[k],t.parsed[k],t.checks.fields[k]?'是':'否'])),
      'ASCII 和价格保真。观察到的两个编码值为 936 和 65001。未收集原始字节，不断言具体在哪一次转换发生失真。','windows-text/README.md'],
    bmk:['报告写对，最后一轮仍可能报错',
      '同一道日志题，真实 DSH 执行脚本指定的写入。原验收逐字段检查，追加整对象比较后能识别多余的键。',
      table(['写入内容','终态 / 退出','原检查','候选'],b.map((r,i)=>[['内容正确','多出一键','总数错误','写对后模拟报错'][i],r.finalReason+' / '+r.exitCode,r.originalChecks+'/5',r.withRootCheck+'/6'])),
      '另用 Pi 的真实编码模型按限定工具交付，原文件通过 6 项。人工加一键后只过 5 项。两组实验分开记录。','blind/README.md'],
    bench:['同一版本，首开耗时相差三倍多',
      '旧格式合成会话首次打开并迁移。每轮取五个新进程的中位数。上游预算 550 毫秒，两轮都超出。',
      table(['轮次','首开中位数','工作进程','超预算用例'],db.runs.map(r=>['第 '+r.attempt+' 轮',r.times['first-open/phases/openMs'].medianMs+' ms',r.completedWorkers+' 个完成',r.measuredCasesAboveBudget+' / 19'])),
      '开测时可用内存仅 582 MiB，负载起伏明显，不能据此声称性能回退。首请求另行复测，五进程首次额外耗时中位数 '+db.firstRequest.toFixed(2)+' ms，预算 250 ms。早期启动失败另记。','research/README.md'],
    community:['15,870 个公开讨论编号',
      '截至 #16150 的公开记录，按创建时间逐页读取，159 页去重后与起始总数一致。下面按板块显示标题数量。',
      Object.entries(db.discussions.by_category).sort((a,b)=>b[1].n-a[1].n).map(([n,v])=>`<div class="bar"><span>${esc(n)}</span><i style="width:${100*v.n/7870}%"></i><span>${v.n.toLocaleString('en-US')}</span></div>`).join(''),
      '只对重点话题读正文和回复。7,555 个讨论没有评论，不能据此推断有多少问题仍未解决。','research/README.md']
  }
  const [title,description,content,warning,file]=examples[id]
  all('[data-note]').forEach(b=>b.setAttribute('aria-pressed',String(id===b.dataset.note)))
  $('#notePaper').innerHTML=`<h3>${title}</h3><p class="note-body">${description}</p>${content}<div class="note-insight">${warning}</div>${source(file,'原始实验与复跑说明')}`
}
$('#noteTabs').innerHTML=Object.entries(sections).map(([id,n])=>`<button data-note="${id}">${n}</button>`).join('')
reveal(null)
eventMenu()
renderEvent('R03')
createMatrix()
changeSignal('exit')
note('plugin')
page(location.hash.slice(1),false)
