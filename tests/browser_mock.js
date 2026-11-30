// Minimal interface double for keyboard and render smoke tests. This deliberately
// does not claim to measure browser layout, paint, audio hardware or accessibility.
const storage=new Map();
const localStorage={getItem:k=>storage.get(k)??null,setItem:(k,v)=>storage.set(k,String(v)),removeItem:k=>storage.delete(k)};
if(typeof structuredClone==='undefined')globalThis.structuredClone=x=>JSON.parse(JSON.stringify(x));
const elements=new Map(),drawCalls=[];
function element(id){
 if(elements.has(id))return elements.get(id);
 const classes=new Set(),node={id,html:'',generation:0,buttonCache:new Map(),textContent:'',style:{},dataset:{},handlers:{},width:960,height:540,
  classList:{add(...names){names.forEach(name=>classes.add(name))},remove(...names){names.forEach(name=>classes.delete(name))},contains(name){return classes.has(name)}},
  focus(){document.activeElement=this},addEventListener(name,handler){this.handlers[name]=handler},
  get innerHTML(){return this.html},set innerHTML(html){this.html=html;this.generation++;this.buttonCache.clear()},
  contains(target){if(!target)return false;if(target===this)return true;if(target.owner===this)return target.generation===this.generation;return !!target.owner&&this.html.includes('id="'+target.owner.id+'"')&&target.generation===target.owner.generation},
  querySelectorAll(selector){
   const candidates=[];
   for(const match of this.html.matchAll(/<button\b([^>]*)>[\s\S]*?<\/button>/g)){
    const attrs={};for(const pair of match[1].matchAll(/([\w-]+)(?:="([^"]*)")?/g))attrs[pair[1]]=pair[2]??'';
    const dataset={};for(const [key,value] of Object.entries(attrs))if(key.startsWith('data-'))dataset[key.slice(5)]=value;
    candidates.push(this.buttonCache.get(match.index)||{owner:this,generation:this.generation,attrs,dataset,disabled:'disabled' in attrs,focus(){document.activeElement=this},getAttribute(name){return this.attrs[name]??null},closest(name){return name==='button'?this:null}});this.buttonCache.set(match.index,candidates[candidates.length-1])
   }
   for(const child of ['sceneButtons','sceneChoices'])if(this.html.includes('id="'+child+'"'))candidates.push(...element(child).querySelectorAll(selector));
   return candidates.filter(button=>{
    if(selector.includes(':not(:disabled)')&&button.disabled)return false;
    for(const attr of selector.matchAll(/\[([\w-]+)="([^"]*)"\]/g))if(button.attrs[attr[1]]!==attr[2])return false;
    return true
   })
  },querySelector(selector){return this.querySelectorAll(selector)[0]??null},
  getContext(){return new Proxy({createLinearGradient(){return {addColorStop(){}}}}, {get(target,key){return target[key]??((...args)=>drawCalls.push([key,...args]))},set(target,key,value){target[key]=value;return true}})}
 };
 elements.set(id,node);return node
}
const document={getElementById:element,activeElement:null,addEventListener(){}};
const window={addEventListener(){}};
function requestAnimationFrame(){}
