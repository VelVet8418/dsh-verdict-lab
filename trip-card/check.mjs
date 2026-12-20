import assert from 'node:assert/strict'

// Headless puts sessionId on the first and last events. Tool events use callId.
export function checkRun(events, id, requests) {
  const select = type => events.filter(e => e.type === type)
  assert.equal(select('session').length, 1)
  assert.equal(events[0].type, 'session')
  const {sessionId} = events[0]
  assert(typeof sessionId === 'string' && sessionId.trim())
  assert.equal(select('final').length, 1)
  const final = events.at(-1)
  assert.equal(final.type, 'final')
  assert.equal(final.sessionId, sessionId)
  assert.equal(final.reason?.kind, 'completed')
  assert.equal(final.text, 'END_OF_SCRIPT')
  for (const event of events) {
    assert(!event.truncated && event.type !== 'error')
    if ('sessionId' in event) assert.equal(event.sessionId, sessionId)
  }

  const calls = select('tool_call')
  const results = select('tool_result')
  const tools = requests[0].body.tools.filter(t => t.name === 'trip_card')
  if (id === 'baseline') {
    assert(requests.every(r => !r.body.tools?.some(t => t.name === 'trip_card')))
    assert.equal(tools.length + calls.length + results.length, 0)
    return {sessionId, listed: false}
  }
  assert.equal(tools.length, 1)
  assert.deepEqual(tools[0].input_schema.properties.plan.enum, ['A','B','C','D','invalid'])
  assert.deepEqual(tools[0].input_schema.required, ['plan'])
  assert.equal(calls.length, 1)
  assert.equal(results.length, 1)
  const [call] = calls, [result] = results
  assert.equal(call.tool, 'trip_card')
  assert.deepEqual(call.input, {plan: id})
  assert(typeof call.callId === 'string' && call.callId.trim())
  assert.equal(result.callId, call.callId)
  assert(events.indexOf(call) < events.indexOf(result))

  // Auxiliary requests can follow a turn. Check the user block returning the tool response.
  const blocks = requests.slice(1).flatMap(({body}) => {
    const last = body.messages?.at(-1)
    if (last?.role !== 'user' || !Array.isArray(last.content)) return []
    return last.content.filter(b => b.type === 'tool_result')
  })
  assert.equal(blocks.length, 1)
  const [echo] = blocks
  assert.equal(echo.tool_use_id, call.callId)
  assert.equal(echo.is_error, id === 'Z')
  const text = typeof echo.content === 'string' ? echo.content : echo.content.map(b => b.text).join('')
  assert.equal(text, result.result)

  if (id === 'Z') {
    assert.equal(result.status, 'error')
    assert.equal(result.error?.name, 'ToolArgsError')
    assert.equal(result.error.code, 'INVALID_ARGS')
    assert(!result.result.includes('"report":'))
  } else {
    assert.equal(result.status, 'completed')
    assert(!result.error)
  }
  return {sessionId, listed: true, callId: call.callId, status: result.status,
    error: result.error?.name, echoed: true, value: id === 'Z' ? undefined : JSON.parse(result.result)}
}
