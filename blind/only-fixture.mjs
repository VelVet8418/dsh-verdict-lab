// Pi extension for the coding exercise. Keep local paths out of model input.
import { createHash } from 'node:crypto'
export default function (pi) {
  const systemPrompt='Review a small test fixture as a software engineer. Only return the requested JSON. Do not run tools.'
  pi.on('before_agent_start', () => ({ systemPrompt }))
  pi.on('before_provider_request', event => {
    const messages=event.payload?.messages
    const hash=text=>createHash('sha256').update(text).digest('hex')
    const parts=messages?.[1]?.content
    const text=typeof parts==='string' ? parts :
      Array.isArray(parts) && parts.length===1 && parts[0].type==='text' ? parts[0].text : null
    if (messages?.length!==2 || messages[0].role!=='system' || messages[0].content!==systemPrompt ||
        messages[1].role!=='user' || typeof text!=='string' ||
        hash(text.replaceAll('\r\n','\n'))!==process.env.APPROVED_FIXTURE_SHA256 ||
        event.payload.tools?.length || event.payload.model!==process.env.EXPECTED_MODEL) process.exit(78)
    return {...event.payload,temperature:0}
  })
}
