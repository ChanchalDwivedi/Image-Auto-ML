// Coordinates are fractions of the stage width, independent of device pixels.
export class Wave {
 anchor=0
 direction=0
 last=-Infinity
 turns=0
 move(x:number,time:number){
  if(time-this.last>550){
   this.last=time
   this.anchor=x
   this.direction=this.turns=0
   return false
  }
  const delta=x-this.anchor
  if(this.direction*delta>0){
   this.anchor=x
   this.last=time
  }else if(Math.abs(delta)>.105){
   this.anchor=x
   this.last=time
   this.direction=Math.sign(delta)
   if(++this.turns>=4){
    this.last=-Infinity
    return true
   }
  }
  return false
 }
}
export const gestures={
 wave:[2,1,'Hello!',2800],
 wink:[0,11,'Wink!',1150],
 cheer:[11,5,'Hooray!',3000],
 dance:[14,1,'Dance time',3050],
 curious:[3,2,'What’s that?',2200],
 sleepy:[0,6,'Getting sleepy',4500],
 sleep:[13,6,'Sleeping',0],
 wake:[2,8,'I’m awake!',1800],
 proud:[0,10,'Thank you!',1700]
} as const
export type Gesture=keyof typeof gestures
export const shortcuts={w:'wave',d:'dance',c:'cheer',x:'wink'} as const
export function idleGesture(seconds:number):Gesture|null{
 return seconds>=35?'sleep':seconds>=30?'sleepy':seconds>=12?'curious':null
}
