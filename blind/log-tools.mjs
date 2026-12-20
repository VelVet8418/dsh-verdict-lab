// Pi exercise. Two fixed files and no executable command text supplied by a model.
import { readFileSync, writeFileSync } from 'node:fs'
import { createHash } from 'node:crypto'
export default function (pi) {
  const systemPrompt='You are a coding assistant in a two-file exercise. Read access.log and write report.json with the provided tools. Finish after writing.'
  const hash=s=>createHash('sha256').update(s).digest('hex')
  const stream=readFileSync('access.log','utf8')
  if (hash(stream)!=='48f46a29b1b97ea787b7b1ccac91444e6b88b1d46d467aca914b658719b25081') process.exit(80)
  let rounds=0, read=0, written=0
  pi.on('before_agent_start', () => ({ systemPrompt }))
  pi.on('before_provider_request', event => {
    const {messages,tools,model}=event.payload
    const src=messages?.[1]?.content
    const text=typeof src==='string' ? src : src?.length===1 ? src[0].text : null
    if (++rounds>5 || messages?.[0]?.content!==systemPrompt || messages[1].role!=='user'
      || !text || hash(text.replaceAll('\r\n','\n'))!==process.env.APPROVED_FIXTURE_SHA256 ||
      model!==process.env.EXPECTED_MODEL ||
      /[\\/]Users[\\/]|current working directory|[\\/]Desktop[\\/]/i.test(JSON.stringify(event.payload)) ||
      tools.map(t=>t.function.name).sort().join(',')!=='read_access_log,write_report_json') process.exit(78)
    return {...event.payload,temperature:0}
  })
  const result=text=>({content:[{type:'text',text}],details:{}})
  pi.registerTool({
    name:'read_access_log',label:'Read fixture',description:'Read the supplied access.log as-is.',
    parameters:{type:'object',properties:{},additionalProperties:false},
    async execute(){ if(++read>2) return result('Read limit reached.'); return result(stream) }
  })
  pi.registerTool({
    name:'write_report_json',label:'Write report',description:'Write report.json once. Provide the literal file contents as a string.',
    parameters:{type:'object',properties:{content:{type:'string'}},required:['content'],additionalProperties:false},
    async execute(_,params) {
      if(++written>1 || typeof params.content!=='string' || Buffer.byteLength(params.content)>4096)
        return result('No second write. Finish now.')
      writeFileSync('report.json',params.content,{encoding:'utf8',flag:'wx'})
      return result('File written. Finish now.')
    }
  })
}
