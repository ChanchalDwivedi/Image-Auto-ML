'use client'
import {Wave,gestures,shortcuts,idleGesture,type Gesture} from './reactions'
import {Vector3} from 'three'
import {Canvas,useLoader,useFrame,useThree} from '@react-three/fiber'
import {GLTFLoader} from 'three/examples/jsm/loaders/GLTFLoader.js'
import {OrbitControls} from 'three/examples/jsm/controls/OrbitControls.js'
import {useRef,useState,useEffect,useMemo,Suspense} from 'react'
import {Viora,clips,faces,kit,events,preset} from './controller'
const views=['Front','¾','Side','Back','Top','Face']
function Model({i,items,face,view,speed,reactive,tap}:{reactive:boolean,tap:(n:number)=>void,i:number,items:string[],face:number,view:number,speed:number}){
 const g=useLoader(GLTFLoader,'/VIORA.glb')
 const v=useMemo(()=>new Viora(g),[g])
 const {camera,gl,size}=useThree()
 const tracking=useRef(false)
 useEffect(()=>{
  const el=gl.domElement
  function follow(e:PointerEvent){tracking.current=!e.buttons}
  function release(){tracking.current=false}
  el.addEventListener('pointermove',follow)
  el.addEventListener('pointerleave',release)
  return ()=>{el.removeEventListener('pointermove',follow);el.removeEventListener('pointerleave',release)}
 },[gl])
 const look=useRef([0,0])
 const head=g.scene.getObjectByName('Head')!
 const offset=useRef(new Vector3())

 useEffect(()=>{v.play(i,items)},[i,items,v])
 useEffect(()=>{
 const controls=new OrbitControls(camera,gl.domElement)
 const a=[0,.75,1.57,Math.PI,0,0][view]
 const r=view===5?110:view===4?1:Math.max(225,136*size.height/size.width)
 controls.target.set(0,view===5?71:50,0)
 camera.position.set(r*Math.sin(a),view===4?270:view===5?71:65,r*Math.cos(a))
 controls.update()
 return ()=>controls.dispose()
 },[camera,gl,view,size.width,size.height])
 useFrame(({pointer},dt)=>{
  const step=Math.min(dt,.08)
  head.rotation.x-=offset.current.x
  head.rotation.z-=offset.current.z
  v.update(step*speed,face)
  const track=reactive&&speed&&i!==13&&view!==3&&view!==4&&tracking.current
  const target=track?[pointer.x,pointer.y]:[0,0]
  for(let j=0;j<2;j++)look.current[j]+=(target[j]-look.current[j])*(1-Math.exp(-7*step))
  offset.current.set(-look.current[1]*.18,0,look.current[0]*.32)
  head.rotation.x+=offset.current.x
  head.rotation.z+=offset.current.z
 })
 return <primitive object={g.scene} onClick={(e:import("@react-three/fiber").ThreeEvent<MouseEvent>)=>{if(!reactive||!speed||e.delta>4)return
 let part:import('three').Object3D|null=e.object
 let region=11
 while(part){
  if(!part.visible)return
  if(part.name==='Head')region=2
  if(/^(Hip|Boot|Knee)/.test(part.name))region=14
  if(/^(Hand|Arm|Fore|Digit)/.test(part.name))region=10
  part=part.parent
 }
 e.stopPropagation()
 tap(region)}}/>
}
export default function Studio(){
 const [i,set]=useState(0),[face,F]=useState(0),[view,V]=useState(0),[items,A]=useState<string[]>([]),[speed,S]=useState(1)
 const [reactive,R]=useState(true)
 const [reaction,show]=useState<Gesture|null>(null)
 const active=useRef<Gesture|null>(null)
 const timer=useRef<ReturnType<typeof setTimeout>|undefined>(undefined)
 const lastInput=useRef(0)
 const lastTap=useRef(-Infinity)
 const stage=useRef<HTMLElement>(null)
 const auto=reactive&&speed>0
 function clear(){
  clearTimeout(timer.current)
  active.current=null
  show(null)
  lastInput.current=performance.now()
 }
 function respond(kind:Gesture){
  clearTimeout(timer.current)
  active.current=kind
  show(kind)
  const duration=gestures[kind][3]
  if(duration)timer.current=setTimeout(()=>{active.current=null;show(null)},duration)
 }
 useEffect(()=>{
  clear()
  if(!auto)return
  const wave=new Wave()
  const el=stage.current!
  function input(){
   lastInput.current=performance.now()
   if(active.current==='sleep'||active.current==='sleepy')respond('wake')
   else if(active.current==='curious')clear()
  }
  function move(e:PointerEvent){
   if(e.buttons||active.current||e.pointerType==='touch')return
   if(wave.move(e.clientX/el.clientWidth,performance.now()))respond('wave')
  }
  function key(e:KeyboardEvent){
   if(e.ctrlKey||e.altKey||e.metaKey||e.repeat||(e.target as HTMLElement)?.matches('input,select,textarea,[contenteditable]'))return
   const k=e.key.toLowerCase()
   if(k==='escape')clear()
   else if(Object.hasOwn(shortcuts,k))respond(shortcuts[k as keyof typeof shortcuts])
  }
  const poll=setInterval(()=>{
   if(i!==0||face!==0||items.length||active.current||document.hidden)return
   const kind=idleGesture((performance.now()-lastInput.current)/1000)
   if(kind)respond(kind)
  },500)
  const activity=['pointermove','pointerdown','keydown','wheel']
  activity.forEach(k=>window.addEventListener(k,input,{passive:true}))
  window.addEventListener('keydown',key)
  el.addEventListener('pointermove',move)
  return ()=>{
   clearTimeout(timer.current)
   clearInterval(poll)
   activity.forEach(k=>window.removeEventListener(k,input))
   window.removeEventListener('keydown',key)
   el.removeEventListener('pointermove',move)
  }
 },[auto,i,face,items])
 useEffect(()=>{
  function signal(e:Event){
   const name=(e as CustomEvent).detail
   if(reactive&&typeof name==='string'&&Object.hasOwn(events,name))choose(events[name])
  }
  window.addEventListener('viora:event',signal)
  return ()=>window.removeEventListener('viora:event',signal)
 },[reactive])
 function tap(n:number){
  const now=performance.now()
  respond(now-lastTap.current<425?'wink':n===2?'wave':n===10?'proud':n===11?'cheer':'dance')
  lastTap.current=now
 }
 function choose(n:number){clear();set(n);F(preset(n)[0]);A(preset(n)[1]);S(1)}
 const rx=auto&&reaction?gestures[reaction]:null
 const state=rx?{i:rx[0],face:rx[1],items:preset(rx[0])[1],speed:1}:{i,face,items,speed}
 return <main><section ref={stage}><header>CLASS VIOLA　 /　 CHARACTER STUDIO</header>
 <Canvas camera={{fov:34,near:.5,far:1500}}><hemisphereLight intensity={1.65}/><directionalLight position={[-4,6,6]} intensity={2.2}/><directionalLight position={[4,2,-3]} color="#99ccff" intensity={3}/><Suspense fallback={null}><Model {...{...state,view,reactive,tap}}/></Suspense></Canvas>
 <footer>{views.map((x,n)=><button key={x} aria-pressed={view===n} onClick={()=>V(n)}>{x}</button>)}</footer></section>
 <aside><h1>VIORA</h1><small>Drag to orbit · Scroll to zoom</small>
 <div className="live"><button aria-pressed={reactive} onClick={()=>R(!reactive)}>Reactions {reactive?'on':'off'}</button>
 <p>Wave side to side. Tap her head, hands, chest or feet. Double-tap for a wink.</p>
 {auto&&<div className="quick">{Object.entries(shortcuts).map(([k,g])=><button key={k} aria-keyshortcuts={k} onClick={()=>respond(g)}>{g} <kbd>{k}</kbd></button>)}<button onClick={()=>respond('sleep')}>Nap</button><button onClick={clear}>Resume</button></div>}
 </div>
 <h3>Motion</h3><select value={i} onChange={e=>choose(+e.target.value)}>{clips.map((x,n)=><option key={x} value={n}>{x.replace('_',' · ')}</option>)}</select>
 {[0,.5,1,1.5].map(x=><button key={x} aria-pressed={speed===x} onClick={()=>{clear();S(x)}}>{x?x+'×':'Pause'}</button>)}
 <h3>Expression</h3>{faces.map((x,n)=><button key={x} aria-pressed={face===n} onClick={()=>{clear();F(n)}}>{x}</button>)}
 <h3>Accessories</h3>{kit.map(x=><button key={x} aria-pressed={items.includes(x)} onClick={()=>{clear();A(items.includes(x)?items.filter(y=>x!==y):[...items,x])}}>{x}</button>)}
 <h3>Simulate event</h3>{Object.entries(events).map(([x,n])=><button key={x} onClick={()=>choose(n)}>{x}</button>)}</aside></main>
}

