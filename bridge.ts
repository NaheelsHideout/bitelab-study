type Answer={id:string,ok:boolean,data?:any,error?:string}
type Trigger=(key:string,value:unknown)=>void
let trigger:Trigger|null=null;
const pending=new Map<string,{resolve:(value:any)=>void,reject:(e:Error)=>void,timer:ReturnType<typeof setTimeout>}>();
export function connect(fn:Trigger,response?:Answer){
  trigger=fn;
  if(response && pending.has(response.id)){
    const p=pending.get(response.id)!;pending.delete(response.id);clearTimeout(p.timer);
    if(response.ok)p.resolve(response.data);else p.reject(new Error(response.error||"The request could not be completed."));
  }
}
export function api(body:any):Promise<any>{
  return new Promise((resolve,reject)=>{
    if(!trigger){reject(new Error("The app is not ready yet. Please refresh."));return;}
    const id=crypto.randomUUID();
    const timer=setTimeout(()=>{pending.delete(id);reject(new Error("The request timed out. Please retry; your study answers remain on this device."))},35000);
    pending.set(id,{resolve,reject,timer});trigger("request",{id,body});
  });
}
