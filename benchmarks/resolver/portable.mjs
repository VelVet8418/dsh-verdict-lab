/** Offline behavior and call-count test for the pinned DeepSeek Harness resolver functions. */
import { strict as assert } from 'node:assert'
import { createHash } from 'node:crypto'
import { mkdirSync, mkdtempSync, readFileSync, realpathSync, symlinkSync, unlinkSync, writeFileSync } from 'node:fs'
import { join, resolve, sep } from 'node:path'
import { pathToFileURL } from 'node:url'

const here = import.meta.dirname
const sha = b => createHash('sha256').update(b).digest('hex')
const pins = {
  'original-count.mjs': '132629d41206a41bdb0200d3cf58d7f32ecadd9ca184ec5438785439fdc2f4a9',
  'candidate-count.mjs': '5eb97b6b34fa6de429c055a81dfa693b721c1f77d12bd586db593753675850e7',
  'published-count.mjs': '920d5fa4ff2f6daede177a9df9cc49094f604c9fb0b894e7cf5b85d4fba58496',
  'compile-resolution-test.patch': 'c497c20ffffd5be31d63b8f67d1de416eb11fabdf6923352b4dc25365493063c',
  'reuse-real-dir.patch': '3b24cbc85e3947216823abc594a133e46f446d569802916d92c2a6327ecc810e',
}
for (const [file,hash] of Object.entries(pins)) assert.equal(sha(readFileSync(join(here,file))),hash,file)
const models = {}
for (const name of ['original','candidate','published']) {
  models[name] = await import(pathToFileURL(join(here,name+'-count.mjs')))
}
const root = realpathSync(mkdtempSync(join(here,'test-')))
const profilesDir=join(root,'profiles')
const profileDir=join(profilesDir,'sdk-minimal')
const one=join(root,'one')
const two=join(root,'第二个 目录')
const link=join(root,'linked')
const later=join(root,'later')
for (const dir of [profileDir,one,two]) mkdirSync(dir,{recursive:true})
function entry(name,packageDir,scope='installation') {
  return {name,packageDir,scope,version:'1.0.0',declarer:join(one,'package.json')}
}
const empty = {profilesDir,profileDir:undefined,localPackageNames:[],entries:[],linkedRoots:[]}
const observations=[]
function check(label,input) {
  const initial=JSON.stringify(input)
  const count=input.entries.filter(e=>e.scope==='installation').length
  const minimum=1+Number(input.profileDir!==undefined)+input.entries.length+input.linkedRoots.length
  const calls={},results={}
  for (const [key,model] of Object.entries(models)) {
    const begin=model.calls
    results[key]=model.compileResolution(input)
    calls[key]=model.calls-begin
    assert.equal(calls[key],minimum+(key==='candidate'?0:count),key+' path calls')
    assert.equal(JSON.stringify(input),initial,'input mutation')
  }
  assert.deepEqual(results.original,results.published)
  assert.deepEqual(results.original,results.candidate)
  assert.deepEqual([...results.original.entries],[...results.candidate.entries])
  assert.deepEqual([...results.original.localPackageNames],[...results.candidate.localPackageNames])
  observations.push({label,calls})
  return results.candidate
}
function withDirectoryLink(target,callback) {
  symlinkSync(target,link,process.platform==='win32'?'junction':'dir')
  try {return callback()} finally {unlinkSync(link)}
}
check('no entries',empty)
const packages = Array.from({length:32},(_,i)=>{
  const name='package-'+i
  const path=join(one,name)
  mkdirSync(path)
  return entry(name,path)
})
const flat=check('32 installed packages',{...empty,profileDir,entries:packages})
assert.deepEqual(flat.installationPaths,packages.map(p=>p.packageDir+sep))
const mixed={...empty,profileDir,localPackageNames:['local'],linkedRoots:[{name:'external',realPath:two}],
  entries:[entry('one',one),entry('link',link),entry('local',two,'profile'),entry('alias',one),entry('later',later)],
  bundlePlugins:[{name:'demo',bundleDir:one}]}
const first=withDirectoryLink(one,()=>check('directory alias and scopes',mixed))
assert.deepEqual(first.installationPaths,[one+sep,link+sep,later+sep])
assert.equal(first.entries.get('link').realDir,one)
assert.equal(first.entries.get('later').realDir,resolve(later))
const moved=withDirectoryLink(two,()=>check('same alias, new target',mixed))
assert.equal(moved.entries.get('link').realDir,two)
assert.equal(first.entries.get('link').realDir,one)
assert.deepEqual(moved.installationPaths,[one+sep,link+sep,two+sep,later+sep])
const removed=check('link removed',mixed)
assert.equal(removed.entries.get('link').realDir,link)
mkdirSync(later)
check('missing path materialized later',mixed)
check('profile only',{...empty,profileDir,entries:[entry('local',two,'profile')]})
const duplicates=check('repeated names',{...empty,entries:[entry('x',one),entry('x',two),entry('y',one)]})
assert.deepEqual(duplicates.installationPaths,[one+sep,two+sep])
assert.equal(duplicates.entries.get('x').realDir,two)
const result={platform:process.platform,node:process.version,observations}
writeFileSync(join(root,'observations.json'),JSON.stringify(result,null,2)+'\n',{flag:'wx'})
console.log('PASS',observations.length,'comparisons. Paths for 32 packages',observations[1].calls)
console.log('Receipt',join(root,'observations.json'))
