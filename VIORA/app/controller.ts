import * as T from 'three'
import type {GLTF} from 'three/examples/jsm/loaders/GLTFLoader.js'
import data from '../catalog.json'
export const clips=Object.keys(data.clips), faces=data.faces, kit=Object.keys(data.props)
export const events:Record<string,number>={'Page opened':2,'Search started':5,'Upload received':20,'Processing':3,'Results ready':10,'Download ready':clips.indexOf('R24_Download'),'Success':11,'Error':12,'Inactive':13}
export const preset=(i:number)=>Object.values(data.clips)[i] as [number,string[]]
export class Viora {
 mixer:T.AnimationMixer
 current?:T.AnimationAction
 morphs:T.Mesh[]=[]
 index=-1
 constructor(public model:GLTF){
 this.mixer=new T.AnimationMixer(model.scene)
 model.scene.traverse(o=>{if((o as T.Mesh).morphTargetInfluences?.length)this.morphs.push(o as T.Mesh)})
 }
 play(i:number,items:string[]){
 if(this.index!==i){
 this.current?.fadeOut(.32)
 this.current=this.mixer.clipAction(T.AnimationClip.findByName(this.model.animations,clips[i])).reset().fadeIn(.32).play()
 this.index=i
 }
 for(const k of kit)this.model.scene.getObjectByName(k)!.visible=items.includes(k)
 }
 update(dt:number,face:number){
 this.mixer.update(dt)
 const blink=this.index===0&&face===0?Math.max(0,1-Math.abs((this.current?.time??0)-2)*9):0
 for(const m of this.morphs){
 const a=m.morphTargetInfluences!
 a.forEach((x,j)=>a[j]=T.MathUtils.damp(x,j===face-1?1:j===11?blink:0,blink?35:16,dt))
 }
 }
}

