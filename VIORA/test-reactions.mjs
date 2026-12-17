import ts from 'typescript'
import {readFileSync} from 'node:fs'
import assert from 'node:assert/strict'
const source=readFileSync('app/reactions.ts','utf8')
const exports={}
new Function('exports',ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022}}).outputText)(exports)
const {Wave,idleGesture,gestures}=exports
function scan(path,delay=100){
 const wave=new Wave()
 return path.map((x,i)=>wave.move(x,i*delay)).filter(Boolean).length
}
assert.equal(scan([.1,.35,.1,.35,.1]),1)
assert.equal(scan([.1,.35,.1,.35,.1],700),0)
assert.equal(scan([.1,.2,.35,.6,.9]),0)
assert.equal(scan([.1,.12,.09,.11,.12]),0)
assert.deepEqual([0,11,12,29,30,35,60].map(idleGesture),[null,null,'curious','curious','sleepy','sleep','sleep'])
for(const [clip,face] of Object.values(gestures))assert(clip>=0&&clip<26&&face>=0&&face<12)
console.log('Wave, jitter rejection, inactivity thresholds and presets passed')
