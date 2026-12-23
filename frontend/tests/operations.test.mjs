import test from 'node:test'
import assert from 'node:assert/strict'
import {resize} from '../src/operations/config.ts'

test('fleet comparison preserves existing profiles and adds unique open starts',()=>{
  const initial={width:20,height:20,obstacles:[[1,0]],chargers:[{cells:[[0,0]]}],robots:[{id:'R2',cell:[2,0],profile:{model:'A'}}]}
  const large=resize(initial,100)
  assert.equal(initial.robots.length,1)
  assert.equal(new Set(large.robots.map(r=>r.id)).size,100)
  assert.equal(new Set(large.robots.map(r=>String(r.cell))).size,100)
  assert.deepEqual(resize(large,16),resize(initial,16))
  assert.deepEqual(large.robots[1].cell,[3,0])
  assert.throws(()=>resize({...initial,width:3,height:1},2))
})
