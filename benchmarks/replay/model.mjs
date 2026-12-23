// Adapted from DeepSeek Harness 9e7a095, benchmarks/agent-continuation. See NOTICE.
import { LlmAdapter } from '@deepseek-ai/dsh-llm'

// Match the upstream scripted adapter. A request pair has eight reads then a fixed reply.
class ReplayModel extends LlmAdapter {
  requests = 0
  resolveModel(provider, model) {
    return Promise.resolve({ provider, id: model, name: model, contextWindow: 1_000_000 })
  }
  async *stream() {
    const serial = this.requests++
    if (serial % 2 === 1) {
      const blocks = [
        { type: 'reasoning', text: 'Inspect the synthetic result. '.repeat(8) },
        { type: 'text', text: 'Synthetic response. '.repeat(8) },
      ]
      for (const [index, block] of blocks.entries()) {
        yield { type: 'block-start', index, blockType: block.type }
        for (let i = 0; i < block.text.length; i += 16) {
          yield { type: block.type + '-delta', index, text: block.text.slice(i, i + 16) }
        }
        yield { type: 'block-end', index, block }
      }
      yield { type: 'usage', usage: { inputTokens: 10_000, outputTokens: 100 } }
      yield { type: 'finish', reason: { kind: 'stop' } }
      return
    }
    for (let index = 0; index < 8; index++) {
      const id = 'profile-call-' + serial + '-' + index
      const name = 'str_replace_editor'
      const args = JSON.stringify({ command: 'view', path: process.cwd() + '/synthetic.txt' })
      yield { type: 'block-start', index, blockType: 'tool-call' }
      yield { type: 'tool-call-delta', index, id, name, argumentsDelta: args }
      yield { type: 'block-end', index, block: { type: 'tool-call', id, name, arguments: args } }
    }
    yield { type: 'finish', reason: { kind: 'tool-calls' } }
  }
}

export const name = 'backend-profile-benchmark-model'
export const inject = ['llm']
export function apply(ctx) {
  ctx.effect(() => ctx.llm.registerAdapter(['bench'], new ReplayModel()))
}
