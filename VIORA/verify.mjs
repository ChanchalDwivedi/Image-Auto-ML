import {readFileSync} from 'node:fs'
import assert from 'node:assert/strict'
import {GLTFLoader} from 'three/examples/jsm/loaders/GLTFLoader.js'
import {AnimationMixer,Box3,Vector3} from 'three'
const data=JSON.parse(readFileSync('catalog.json'))
const {scene,animations}=await new GLTFLoader().parseAsync(Uint8Array.from(readFileSync('public/VIORA.glb')).buffer,'')
for(const k of Object.keys(data.props)){let o=scene.getObjectByName(k);assert(o?.isBone,k);o.visible=false}
let count=0
scene.traverse(o=>{if(o.morphTargetInfluences?.length){count++;assert.equal(o.morphTargetInfluences.length,12)}})
assert(count)
console.log('Morph primitives',count)
assert.equal(animations.length,26)
const mixer=new AnimationMixer(scene)
for(const clip of animations){
 assert(data.clips[clip.name])
 const a=mixer.clipAction(clip).play()
 const poses=new Set()
 for(let j=0;j<24;j++){
 mixer.setTime(j/8);scene.updateMatrixWorld()
 let vals=[]
 scene.traverse(o=>{if(o.isBone)vals.push(...o.matrixWorld.elements)})
 assert(vals.every(Number.isFinite))
 poses.add(vals.map(v=>v.toFixed(3)).join())
 }
 console.log(clip.name,clip.duration,poses.size)
 assert(poses.size>3)
 a.stop()
}

import ts from 'typescript'
import {createRequire} from 'node:module'
const exports={}
new Function('exports','require',ts.transpileModule(readFileSync('app/controller.ts','utf8'),{compilerOptions:{target:ts.ScriptTarget.ES2022,module:ts.ModuleKind.CommonJS,esModuleInterop:true}}).outputText)(exports,createRequire(new URL('app/controller.ts',import.meta.url)))
assert.equal(exports.clips[exports.events['Download ready']],'R24_Download')
const player=new exports.Viora({scene,animations})
for(let i=0;i<animations.length;i++){
 const [face,items]=exports.preset(i)
 player.play(i,items)
 for(let j=0;j<45;j++)player.update(1/60,face)
 for(const key of exports.kit)assert.equal(scene.getObjectByName(key).visible,items.includes(key))
}
for(let i=0;i<12;i++){
 for(let j=0;j<60;j++)player.update(1/60,i)
 for(const m of player.morphs)if(i)assert(m.morphTargetInfluences[m.morphTargetDictionary[data.faces[i]]]>.99)
}
console.log('Controller passed')
