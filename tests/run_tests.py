#!/usr/bin/env python3
"""Run regression scenarios in JavaScriptCore (macOS) or Node.js, without packages."""
import ctypes
import json
import hashlib
from pathlib import Path
import shutil
import subprocess
import sys

root = Path(__file__).resolve().parents[1]
source_bytes = (root / 'index.html').read_bytes()
tested_version = (root / 'VERSION').read_text().strip()
source = source_bytes.decode('utf-8').split('<script>', 1)[1].split('</script>', 1)[0]
mock = (root / 'tests/browser_mock.js').read_text()
tests = r'''
settings.sound=false;
const results=[];
function test(name,fn){try{storage.clear();Object.assign(story,{trustErik:0,trustRaoul:0,theatre:0,pages:[],choices:{},route:'raoul',completedEndings:[],ropeProgress:0,decisions:[]});cachedSave=null;app.scene=null;app.warning='';app.melodySolved={};setupLevel(0,64);app.screen='play';keyState.clear();pressed.clear();fn();results.push({name,ok:true})}catch(e){results.push({name,ok:false,error:String(e.stack||e)})}}
function assert(value,msg='assertion failed'){if(!value)throw Error(msg)}
function equal(a,b){assert(JSON.stringify(a)===JSON.stringify(b),JSON.stringify(a)+' != '+JSON.stringify(b))}
function key(code,extra={}){onKeyDown({code,repeat:false,preventDefault(){},...extra});onKeyUp({code})}
function goodSave(){saveGame(true);return JSON.parse(storage.get(SAVE_KEY))}
test('4 chapters, 6 unique pages, five story choices',()=>{equal(levelSpecs.length,4);equal(new Set(levelSpecs.flatMap(l=>l.pages.map(p=>p.id))).size,6);equal(Object.keys(storyEvents).length,5)});
test('all 32 story paths respect counters and reach all four ending conditions',()=>{const reached=new Set();for(let mask=0;mask<32;mask++){Object.assign(story,{trustErik:0,trustRaoul:0,theatre:0,pages:['p1','p2','p3','p4','p5','p6'],choices:{}});Object.values(storyEvents).forEach((event,i)=>applyEffects(event.options[(mask>>i)&1].effects));assert(story.trustErik<=3&&story.trustRaoul<=3&&story.theatre<=2);openFinale();for(const option of app.scene.options)if(!option.blocked)reached.add(option.ending)}equal([...reached].sort(),['archive','duet','premiere','silence'])});
test('finale blocks duet and premiere with insufficient resources',()=>{openFinale();skipScene();finishScene(0);equal(app.screen,'dialogue');assert(app.scene);finishScene(1);equal(app.screen,'dialogue');finishScene(2);equal(story.choices.ending,'silence')});
test('each of four available final choices opens its own ending',()=>{for(const ending of ['duet','premiere','silence','archive']){Object.assign(story,{trustErik:2,trustRaoul:2,theatre:1,pages:['p1','p2','p3','p4','p5','p6'],choices:{}});openFinale();skipScene();const index=app.scene.options.findIndex(o=>o.ending===ending);assert(index>=0);finishScene(index);equal(app.screen,'ending');equal(story.choices.ending,ending);assert(story.completedEndings.includes(ending))}});
test('landing restores jumps and prevents falling through floor',()=>{player.x=70;player.y=1000;player.jumps=2;for(let frame=0;frame<100;frame++)movePlayer(1/60);equal(player.y,1180-player.h);equal(player.jumps,0);assert(player.grounded);pressed.add('Space');movePlayer(1/60);assert(player.y<1180-player.h)});
test('archive requires exactly six pages and both trust thresholds',()=>{Object.assign(story,{trustErik:2,trustRaoul:2,pages:['p1','p2','p3','p4','p5']});assert(!canOpenArchive());story.pages.push('p6');assert(canOpenArchive());story.trustRaoul=1;assert(!canOpenArchive())});
test('both musical locks accept correct input and allow retry',()=>{for(const [i,id,sequence] of [[2,'catacombMusic',[2,1,3,2]],[3,'stageMusic',[3,1,2,3]]]){setupLevel(i);story.ropeProgress=3;openPuzzle(app.level.interactables.find(p=>p.id===id));[1,1,1,1].forEach(enterNote);assert(!app.puzzle.solved);equal(app.puzzle.input,[]);sequence.forEach(enterNote);assert(app.puzzle.solved);assert(app.melodySolved[app.level.id])}});
test('echo reveals platforms temporarily and cannot bypass cooldown',()=>{setupLevel(2);const hidden=app.level.platforms.find(p=>p.hidden);assert(!platformActive(hidden));triggerEcho();assert(platformActive(hidden));equal(app.echoCooldown,7);app.echo=0;triggerEcho();assert(!platformActive(hidden))});
test('double jump stops at two; dash continues without movement held',()=>{player.x=70;pressed.add('Space');movePlayer(.016);equal(player.jumps,1);pressed.clear();pressed.add('Space');movePlayer(.016);equal(player.jumps,2);movePlayer(.016);equal(player.jumps,2);pressed.clear();pressed.add('ShiftLeft');movePlayer(.016);pressed.clear();const before=player.x;movePlayer(.016);assert(player.x>before+5)});
test('page collection saves once and survives death',()=>{const page=app.level.pages[0];player.x=page.x;player.y=page.y;collectPages();collectPages();equal(story.pages,['p1']);respawn();equal(story.pages,['p1']);equal(JSON.parse(storage.get(SAVE_KEY)).story.pages,['p1'])});
test('settings do not change saved chapter or coordinates',()=>{setupLevel(2,710,1100);saveGame(true);const before=storage.get(SAVE_KEY);app.levelIndex=0;player.x=1;menu();settingsScreen();const speed=settings.textSpeed;applyMenuAction('textSlower');assert(settings.textSpeed<speed);applyMenuAction('textFaster');equal(settings.textSpeed,speed);equal(storage.get(SAVE_KEY),before);continueGame();equal(app.levelIndex,2);equal(player.x,710)});
test('standalone settings take priority after reload',()=>{const d=goodSave();d.settings.textSpeed=18;storage.set(SAVE_KEY,JSON.stringify(d));storage.set(SETTINGS_KEY,JSON.stringify({sound:false,textSpeed:60}));cachedSave=loadGame();boot();equal(settings.textSpeed,60);equal(settings.sound,false)});
test('valid v1 through v4 saves remain readable',()=>{const d=goodSave();for(const version of [1,2,3,4]){const old={...d,version};if(version===1){delete old.playerY;delete old.checkpointY}storage.set(SAVE_KEY,JSON.stringify(old));assert(loadGame());equal(story.trustErik,0)}});
test('malformed saves leave state intact and offer a new game',()=>{const base=goodSave();const cases=[d=>d.story.trustErik='2',d=>d.story.choices=null,d=>d.story.pages=['p7'],d=>d.playerX=NaN,d=>d.checkpointY=-1,d=>d.story.completedEndings=['<script>'],d=>d.story.choices.phantomHealth=99,d=>d.levelIndex=12];for(const mutate of cases){const d=structuredClone(base);mutate(d);storage.set(SAVE_KEY,JSON.stringify(d));story.trustErik=1;equal(loadGame(),null);equal(story.trustErik,1);assert(app.warning.includes('новое'));assert(storage.has(SAVE_KEY))}});
test('unfinished decision is restored after continuing',()=>{openEvent({id:'letter'});assert(JSON.parse(storage.get(SAVE_KEY)).pendingEvent==='letter');menu();continueGame();equal(app.screen,'dialogue');equal(app.scene.eventId,'letter');skipScene();finishScene(0);assert(story.choices.letter);equal(story.trustRaoul,1)});
test('completed ending is restored without reopening combat',()=>{completeEnding('silence');menu();continueGame();equal(app.screen,'ending');equal(story.choices.ending,'silence')});
test('boss wave collision uses world coordinates with a scrolled camera',()=>{setupLevel(3);const boss=app.level.enemies.find(e=>e.type==='phantom');app.level.enemies=[boss];app.camera=1500;boss.phase='attack';boss.dir=-1;boss.timer=0;player.x=boss.x-150;player.y=boss.y+boss.h-35;player.invuln=0;updateEnemies(.016);equal(player.x,app.currentCheckpointX);assert(player.invuln>0)});
test('jump clears boss wave; boss body still collides',()=>{setupLevel(3);const boss=app.level.enemies.find(e=>e.type==='phantom');app.level.enemies=[boss];boss.phase='attack';boss.dir=-1;player.x=boss.x-150;player.y=boss.y-60;const x=player.x;updateEnemies(.016);equal(player.x,x);player.x=boss.x;player.y=boss.y;updateEnemies(.016);equal(player.x,app.currentCheckpointX)});
test('boss needs three timed echo hits and persists defeat',()=>{setupLevel(3);app.screen='play';const boss=app.level.enemies.find(e=>e.type==='phantom');player.x=boss.x-100;player.y=boss.y;boss.phase='idle';triggerEcho();equal(boss.hp,3);for(let i=2;i>=0;i--){app.echoCooldown=0;boss.phase='tell';triggerEcho();equal(boss.hp,i)}assert(story.choices.phantomDefeated);setupLevel(3);assert(app.level.enemies.find(e=>e.type==='phantom').defeated)});
test('respawn clears dash and wall momentum',()=>{Object.assign(player,{dashTime:.2,wallKickTime:.2,wallDir:1,bounceTime:.2});respawn();equal([player.dashTime,player.wallKickTime,player.wallDir,player.bounceTime],[0,0,0,0])});
test('new game cannot save coordinates from the previous chapter',()=>{setupLevel(3,2400,900);startNewGame();equal(app.levelIndex,0);equal(player.x,64);assert(JSON.parse(localStorage.getItem(SAVE_KEY)).pendingIntro);skipScene();equal(app.levelIndex,0);equal(player.x,64);assert(validateSave(JSON.parse(storage.get(SAVE_KEY))))});
test('chapter restart resets mechanisms, keeps pages and decisions',()=>{setupLevel(3);story.pages=['p1'];story.choices.letter=true;story.choices.phantomDefeated=true;story.choices.finalMelodySolved=true;story.ropeProgress=3;restartLevel();equal(story.pages,['p1']);assert(story.choices.letter);equal(story.ropeProgress,0);assert(!story.choices.phantomDefeated);assert(!app.melodySolved.stage)});
test('menu Space uses native buttons; auto-repeat cannot skip choices',()=>{menu();let prevented=false;key('Space',{preventDefault(){prevented=true}});assert(!prevented);enterScene(introScene);key('Enter',{target:{closest(){return {}}},preventDefault(){prevented=true}});assert(!prevented);onKeyDown({code:'Escape',repeat:true,preventDefault(){}});equal(app.screen,'dialogue');skipScene();equal(app.screen,'play')});
return JSON.stringify(results);
'''
tests = tests.replace('return JSON.stringify(results);', (root / 'tests/features.js').read_text() + '\nreturn JSON.stringify(results);')

tests = tests.replace('return JSON.stringify(results);', (root / 'tests/reliability.js').read_text() + '\nreturn JSON.stringify(results);')

if '--routes' in sys.argv:
    routes = (root / 'tests/routes.js').read_text()
    tests = tests.replace('return JSON.stringify(results);', routes + '\nreturn JSON.stringify(results);')

tests = tests.replace('return JSON.stringify(results);', 'return JSON.stringify({tests:results,routes:typeof routeReports===\"undefined\"?[]:routeReports});')

# Tests execute inside the game's closure; no test hooks are shipped in the game.
program = mock + source.replace('boot();\n})();', tests+'\n})();')
node = shutil.which('node')
if node:
    completed=subprocess.run([node],input='process.stdout.write(String(require("node:vm").runInThisContext('+json.dumps(program)+')))',text=True,capture_output=True)
    if completed.returncode:
        sys.exit(completed.stderr)
    output=completed.stdout
elif sys.platform=='darwin':
    lib=ctypes.CDLL('/System/Library/Frameworks/JavaScriptCore.framework/JavaScriptCore')
    ptr=ctypes.c_void_p
    lib.JSGlobalContextCreate.argtypes=[ptr];lib.JSGlobalContextCreate.restype=ptr
    lib.JSStringCreateWithUTF8CString.argtypes=[ctypes.c_char_p];lib.JSStringCreateWithUTF8CString.restype=ptr
    lib.JSEvaluateScript.argtypes=[ptr,ptr,ptr,ptr,ctypes.c_int,ctypes.POINTER(ptr)];lib.JSEvaluateScript.restype=ptr
    lib.JSValueToStringCopy.argtypes=[ptr,ptr,ctypes.POINTER(ptr)];lib.JSValueToStringCopy.restype=ptr
    lib.JSStringGetMaximumUTF8CStringSize.argtypes=[ptr];lib.JSStringGetMaximumUTF8CStringSize.restype=ctypes.c_size_t
    lib.JSStringGetUTF8CString.argtypes=[ptr,ctypes.c_void_p,ctypes.c_size_t];lib.JSStringGetUTF8CString.restype=ctypes.c_size_t
    ctx=lib.JSGlobalContextCreate(None);exc=ptr()
    script=lib.JSStringCreateWithUTF8CString(program.encode())
    value=lib.JSEvaluateScript(ctx,script,None,None,1,ctypes.byref(exc))
    text=lib.JSValueToStringCopy(ctx,exc.value or value,None)
    size=lib.JSStringGetMaximumUTF8CStringSize(text);buf=ctypes.create_string_buffer(size)
    lib.JSStringGetUTF8CString(text,buf,size);output=buf.value.decode()
    if exc.value: sys.exit(output)
else:
    sys.exit('Install Node.js to run these tests outside macOS.')
report=json.loads(output)
report['source_sha256']=hashlib.sha256(source_bytes).hexdigest()
report['version']=tested_version
report['runtime_engine']='Node.js' if node else 'JavaScriptCore'
report['full_browser']=False
results=report['tests']
if '--report' in sys.argv:
    destination=Path(sys.argv[sys.argv.index('--report')+1])
    destination.parent.mkdir(parents=True,exist_ok=True)
    destination.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
for result in results:
    print(('PASS' if result['ok'] else 'FAIL')+' '+result['name'])
    if not result['ok']: print(result['error'])
print(f"\n{sum(r['ok'] for r in results)}/{len(results)} passed")
sys.exit(0 if all(r['ok'] for r in results) else 1)
