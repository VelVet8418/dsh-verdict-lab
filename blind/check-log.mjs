// Read-only checks from the public suite. Only the three allowed check types run.
import { strict as assert } from 'node:assert'
import { readFile,writeFile,copyFile,mkdtemp,rm } from 'node:fs/promises'
import { resolve,join,basename,dirname } from 'node:path'
import { pathToFileURL } from 'node:url'
import { createHash } from 'node:crypto'

const base=import.meta.dirname
const suite=resolve(process.argv[2]||'../community-bmk/bmk')
const reg=resolve(process.argv[3]||'../community-bmk/reg')
const file=resolve(process.argv[4]||join(base,'files-first.json'))
const {loadSuite}=await import(pathToFileURL(join(reg,'src/suite.js')))
const {runChecks}=await import(pathToFileURL(join(reg,'src/checks.js')))
const item=loadSuite(join(suite,'suite.yml')).cases.find(x=>x.id==='extract-log-report')
assert.deepEqual(item.checks.map(x=>x.type),['json','json','json','file_contains','file_sha256'])
assert.equal(item.task.trim(),(await readFile(join(base,'log-task.txt'),'utf8')).trim())
const record=JSON.parse(await readFile(file,'utf8'))
assert.equal(record.task,'files')
assert.deepEqual(record.tools,['read_access_log','write_report_json'])
assert.equal(record.paired,true)
const report=await readFile(file.replace(/\.json$/,'.report.json'))
assert.equal(createHash('sha256').update(report).digest('hex'),record.reportSha256)
assert.deepEqual(JSON.parse(report),record.output)
const strict={type:'json',path:'report.json',pathExpr:'',equals:{total:5,uniqueIps:3,topPath:'/a'}}
const results=[]
for(const [variant,content] of [['Pi output',report],['synthetic extra key',JSON.stringify({...record.output,generatedBy:'demo'})]]){
  const workDir=await mkdtemp(join(base,'.log-check-'))
  try{
    await copyFile(join(base,'access.log'),join(workDir,'access.log'))
    await writeFile(join(workDir,'report.json'),content)
    const passed=(await runChecks([...item.checks,strict],{workDir})).map(x=>x.ok&&!x.skipped)
    results.push({variant,original:passed.slice(0,5).filter(Boolean).length,withObject:passed.filter(Boolean).length,passed})
  }finally{
    if(dirname(resolve(workDir))===base && /^\.log-check-[\w-]{6}$/.test(basename(workDir))) await rm(workDir,{recursive:true,force:true})
  }
}
console.log(JSON.stringify(results,null,2))
if(process.argv[5]) await writeFile(resolve(process.argv[5]),JSON.stringify(results,null,2)+'\n',{flag:'wx'})
if(!results[0].passed.every(Boolean)||results[1].passed.at(-1)!==false)process.exitCode=1
