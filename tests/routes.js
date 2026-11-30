// Search real physics trajectories between platforms. Each edge starts from a
// reachable ledge, tries different takeoff positions, jump/dash timing and hazard
// phases. This checks local traversability, not a complete human playthrough.
function auditRoute(index,choices){
 Object.assign(story,{trustErik:choices.route==='phantom'?2:1,trustRaoul:choices.route==='raoul'?2:1,theatre:choices.helpedWorker?1:0,pages:[],choices:{...choices},decisions:[]});
 setupLevel(index);app.screen='play';
 const template=structuredClone(app.level),initialPlayer={...player},reachable=new Map([[0,{x:player.x}]]),queue=[0],edges=[],seenPages=new Set(),seenObjects=new Set(),seenCheckpoints=new Set();
 let goal=false,died=false;const actualRespawn=respawn;respawn=()=>{died=true};
 const n=template.platforms.length;
 function observe(){for(const page of app.level.pages){if(page.hidden&&app.echo<=0)continue;if(overlaps(player.x,player.y,player.w,player.h,page.x-11,page.y-12,37,57))seenPages.add(page.id)}for(const item of app.level.interactables)if(Math.abs(player.x+player.w/2-item.x)<76&&Math.abs(player.y+player.h-item.y)<100)seenObjects.add(item.id);for(let k=0;k<app.level.checkpoints.length;k++){const cp=app.level.checkpoints[k];if(player.x+player.w/2>=cp.x&&Math.abs(player.y+player.h-cp.y)<90)seenCheckpoints.add(k)}if(player.x>app.level.goalX&&Math.abs(player.y+player.h-app.level.goalY)<145)goal=true}
 function trial(from,to,launchFraction,second,dash,wait,phase){
  app.level=structuredClone(template);app.levelTime=phase;app.echo=4.2;app.echoCooldown=7;app.particles=[];keyState.clear();pressed.clear();
  updatePlatforms(0);const start=app.level.platforms[from],target=app.level.platforms[to];
  const launch=clamp(start.x+launchFraction*(start.w-player.w),start.x+3,start.x+start.w-player.w-3);
  Object.assign(player,initialPlayer,{x:launch,y:start.y-player.h,grounded:true,jumps:0,standingOn:start,invuln:0});died=false;
  // Reject takeoff points inside another platform instead of spawning through it.
  if(app.level.platforms.some((p,i)=>i!==from&&platformActive(p)&&overlaps(player.x,player.y+1,player.w,player.h-2,p.x,p.y,p.w,p.h)))return false;
  for(let frame=0;frame<170;frame++){
   app.levelTime+=1/60;app.echo=Math.max(0,app.echo-1/60);pressed.clear();
   const aim=to===from?app.level.goalX+12:target.x+target.w*.5-player.w/2;
   const direction=Math.abs(aim-player.x)<4?0:Math.sign(aim-player.x);
   keyState.clear();if(frame>=wait&&direction)keyState.add(direction>0?'KeyD':'KeyA');
   if(frame===0||frame===second)pressed.add('Space');if(frame===dash)pressed.add('ShiftLeft');
   updatePlatforms(1/60);movePlayer(1/60);if(died)break;updateHazards(1/60);updateEnemies(1/60);if(died)break;checkHazards();if(died)break;observe();
   if(player.grounded&&frame>4){const landed=app.level.platforms.indexOf(player.standingOn);if(landed>=0&&!reachable.has(landed)){reachable.set(landed,{x:player.x});queue.push(landed);edges.push([from,landed])}if(landed===to)return true;if(landed!==from)return false}
  }
  return false
 }
 try{while(queue.length){const from=queue.shift(),p=template.platforms[from];
  // Walk over the ledge with the real physics and hazards. Do not collect
  // observations by teleporting across a platform.
  for(const phase of [0,1.3,2.7]){
   app.level=structuredClone(template);app.levelTime=phase;app.echo=4.2;app.echoCooldown=7;app.particles=[];player.standingOn=null;updatePlatforms(0);
   const support=app.level.platforms[from];Object.assign(player,initialPlayer,{x:clamp(reachable.get(from).x,support.x+3,support.x+support.w-player.w-3),y:support.y-player.h,grounded:true,standingOn:support,invuln:0});died=false;
   for(const side of [0,1]){for(let frame=0;frame<300;frame++){
    const aim=side?support.x+support.w-player.w-4:support.x+4;if(Math.abs(player.x-aim)<5)break;
    keyState.clear();pressed.clear();keyState.add(player.x<aim?'KeyD':'KeyA');app.levelTime+=1/60;app.echo=Math.max(0,app.echo-1/60);
    updatePlatforms(1/60);movePlayer(1/60);if(died)break;updateHazards(1/60);updateEnemies(1/60);if(died)break;checkHazards();if(died)break;observe();if(!player.grounded||player.standingOn!==support)break;
   }if(died)break}
  }
  for(let to=0;to<n;to++){const q=template.platforms[to];if(reachable.has(to)&&to!==from)continue;if(Math.abs(q.x-p.x)>650||p.y-q.y>300&&!p.bounce)continue;
   let found=false;for(const phase of [0,1.3,2.7]){if(found)break;for(const launch of [.05,.5,.95]){if(found)break;for(const second of [18,28,-1]){if(found)break;for(const wait of [0,10]){if(found)break;for(const dash of [-1,24])if(trial(from,to,launch,second,dash,wait,phase)){found=true;break}}}}}
  }
 }}finally{respawn=actualRespawn}
 const requiredObjects=template.interactables.map(o=>o.id);const report={chapter:template.id,route:choices.route,worker:!!choices.helpedWorker,platforms:reachable.size,totalPlatforms:n,pages:[...seenPages],objects:[...seenObjects],checkpoints:[...seenCheckpoints],goal,edges};
 assert(goal,template.id+': exit not reachable; '+JSON.stringify(report));
 for(const page of template.pages)assert(seenPages.has(page.id),template.id+': missing page '+page.id+'; '+JSON.stringify(report));
 for(const id of requiredObjects)assert(seenObjects.has(id),template.id+': missing object '+id+'; '+JSON.stringify(report));
 for(let cp=0;cp<template.checkpoints.length;cp++)assert(seenCheckpoints.has(cp),template.id+': missing checkpoint '+cp);
 return report
}
const routeReports=[];
for(const config of [{route:'raoul',helpedWorker:true,heardErik:false},{route:'phantom',chasedErik:true,heardErik:true}])for(let index=0;index<4;index++)test(`physics route ${levelSpecs[index].id} / ${config.route}`,()=>{routeReports.push(auditRoute(index,{...config,phantomDefeated:true}))});
