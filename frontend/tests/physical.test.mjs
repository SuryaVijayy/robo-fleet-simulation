import assert from 'node:assert/strict'
import test from 'node:test'
import { demo, vertices } from '../src/physical/model.ts'

test('layout export retains meter values and editable polygon vertices', () => {
  const exported = JSON.parse(JSON.stringify(demo))
  assert.equal(exported.width, 20)
  assert.deepEqual(vertices(exported.obstacles[0]), [
    [6, 3],
    [8, 3],
    [8, 10],
    [6, 10],
  ])
  assert.deepEqual(vertices(exported.obstacles[2]), [
    [18, 11],
    [20, 11],
    [20, 14],
    [16, 14],
  ])
  assert.ok(
    exported.robots.some((robot) => robot.profile.footprint === 'circle'),
  )
  assert.ok(
    exported.robots.some((robot) => robot.profile.footprint === 'rectangle'),
  )
})
