import React from 'react';
import {createRoot,Root} from 'react-dom/client';
import Participant from './participant';
import Researcher from './researcher';
import {connect} from './bridge';
const roots=new WeakMap<HTMLElement,Root>();
export default function render(component:any){
  const {parentElement,data,setTriggerValue}=component;
  const target=parentElement.querySelector(".bitelab-root") as HTMLElement;
  if(!target)return;
  connect(setTriggerValue,data?.response);
  let root=roots.get(target);
  if(!root){root=createRoot(target);roots.set(target,root);}
  const isAdmin=new URLSearchParams(window.location.search).get("researcher")==="1";
  root.render(isAdmin?<Researcher/>:<Participant/>);
  // Streamlit may call cleanup as data updates. Dispose only on actual DOM removal.
  return ()=>{setTimeout(()=>{if(!target.isConnected){roots.get(target)?.unmount();roots.delete(target)}},0);};
}
