import test from 'node:test'
import assert from 'node:assert/strict'
import {download} from '../src/fleet/api.ts'

test('download filenames and blobs carry the requested experiment', async () => {
  const data={inputs:{policy:'batch',seed:42},frames:[{tick:0}]}
  const csv={run:'orders\n4',robots:'id\nR1',tasks:'id\nT1'}
  let link
  globalThis.document={createElement:()=>({click(){link=this}})}
  const timer=globalThis.setTimeout
  try {
    for (const key of ['json',...Object.keys(csv)]) {
      globalThis.setTimeout=()=>{}
      download({...data,csv},key)
      globalThis.setTimeout=timer
      const response=await fetch(link.href)
      assert.equal(await response.text(),key==='json'?JSON.stringify(data):csv[key])
      assert.equal(link.download,'fleet-batch-42-'+(key==='json'?'experiment.json':key+'.csv'))
      URL.revokeObjectURL(link.href)
    }
  } finally {
    globalThis.setTimeout=timer
    delete globalThis.document
  }
})
