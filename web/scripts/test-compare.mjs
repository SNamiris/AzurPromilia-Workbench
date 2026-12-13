import assert from 'node:assert/strict'
import { execFileSync } from 'node:child_process'
import { fileURLToPath } from 'node:url'
import { createElement } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { createServer } from 'vite'

const fixture = fileURLToPath(new URL('../../tests/fixtures/compare_cases.py', import.meta.url))
const cases = JSON.parse(execFileSync('python', ['-X', 'utf8', fixture], { encoding: 'utf8' }))
const vite = await createServer({ server: { middlewareMode: true, hmr: false }, optimizeDeps: { noDiscovery: true } })
try {
  const { CompareTable, comparisonText } = await vite.ssrLoadModule('/src/features/compare/CompareTable.tsx')
  const { staleReason } = await vite.ssrLoadModule('/src/features/compare/compareModel.ts')
  const rows = cases.map(({ team, config, summary, legality, warnings }, id) => ({
    scenario: { id, team, rotation: config.script, status: 'done', expanded: true,
      result: { summary, legality, warnings, timingMode: config.timing_mode, environmentKey: 'env', presetVersion: 'v1' } },
    target: '木桩', differences: [], issue: '', poise: '', stale: '',
  }))
  const render = rows => renderToStaticMarkup(createElement(CompareTable, {
    rows, baseId: 0, rotations: [], teams: [], opening: null,
  }))
  const first = rows[0].scenario.result
  const tsv = comparisonText(rows, 0, first.summary, 'tsv').split('\n').slice(1)
  const md = comparisonText(rows, 0, first.summary, 'markdown').split('\n').slice(2)
  const labels = { ok: '单轮施放校验通过', conflict: '单轮 · 2 条施放告警', failed: '循环不可行',
    closed: '循环可持续', open: '5 轮内未闭合', gap: '回能数据不足' }
  assert.equal(tsv.length, cases.length)
  assert.equal(md.length, cases.length)
  rows.forEach((row, index) => {
    const { id, config, summary, legality } = cases[index]
    const html = render([row])
    for (const text of [html, tsv[index], md[index]]) {
      assert.ok(text.includes(labels[id]), id)
      assert.ok(text.includes(config.timing_mode === 'step' ? '独立计时回放' : '失败施放已跳过收益'))
      for (const warning of legality.warnings) {
        assert.ok(text.includes(warning.message))
        assert.ok(text.includes(`原第 ${warning.original_step} 步 · ${warning.actor} · ${warning.action}`))
        if (warning.round) assert.ok(text.includes(`第 ${warning.round} 轮`))
      }
      if (id === 'ok') assert.doesNotMatch(text, /冷却还剩|缺 .* 点/)
    }
    for (const fields of [tsv[index].split('\t'), md[index].slice(2, -2).split(' | ')]) {
      assert.equal(fields.length, 12)
      for (const [column, value] of [[4, summary.total_damage], [6, summary.duration_sec], [8, summary.dps]]) {
        assert.equal(fields[column], value == null ? '' : String(Number(value.toFixed(2))))
        if (value != null) assert.ok(html.includes(value.toLocaleString('zh-CN', { maximumFractionDigits: 2 })))
      }
    }
  })
  const conflict = rows[2]
  const compact = render([{ ...conflict, scenario: { ...conflict.scenario, expanded: false } }])
  assert.match(compact, /冷却还剩/)
  assert.doesNotMatch(compact, /缺 100.00 点/)
  const gap = rows.find((_, i) => cases[i].id === 'gap')
  const preview = render([{ ...gap, scenario: { ...gap.scenario, expanded: false } }])
  assert.match(preview, /回能数据不足/)
  assert.match(preview, /原第 3 步/)
  const fresh = { ...conflict, scenario: { ...conflict.scenario, result: first } }
  for (const text of [render([fresh]), comparisonText([fresh], 0, first.summary, 'tsv')]) {
    assert.doesNotMatch(text, /冷却还剩|缺 100.00 点|结果过期/)
  }
  assert.match(staleReason(first, '', 'v2', 'env'), /预设已更新/)
  assert.equal(staleReason(first, '', 'v1', 'env'), '')
  const stale = staleReason(first, '', 'v1', 'env2')
  const old = [{ ...rows[0], stale, differences: ['目标等级'], poise: '架势变化',
    scenario: { ...rows[0].scenario, result: { ...first, legality: null, warnings: ['普通警告'] } } }]
  for (const text of [render(old), ...['tsv', 'markdown'].map(format => comparisonText(old, 0, first.summary, format))]) {
    for (const token of ['合击触发', '未校验', '结果过期', '目标等级', '架势变化', '普通警告']) assert.ok(text.includes(token))
  }
  console.log(`Checked ${rows.length} simulations, comparison rows, Markdown and TSV`)
} finally {
  await vite.close()
}
