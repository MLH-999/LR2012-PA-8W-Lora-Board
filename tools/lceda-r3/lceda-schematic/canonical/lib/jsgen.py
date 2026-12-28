# -*- coding: utf-8 -*-
"""JS stage generators for executor v3.1.0-rc2.

Changes vs v3.0.0:
  * `pageIdentity()` — read the actually-open project / page identity (for page-safety checks);
  * atomic-task JS: `stage_atom_write` (writes one side / chunk of an atomic task, idempotent) and
    `stage_atom_check` (read-only local readback: parts/wires/labels/netlist, NO full DRC);
  * `stage_block_drc` — ONE full DRC + lint per route block completion (plus the final gate);
  * `readDrcFull` returns structured items {rule, prims} so intermediate expectations can be
    restricted by rule + primitive (block) + count in Python;
  * place batches no longer touch DRC at all; they return the readback parts for geometry checks.
"""
import json


def J(x):
    return json.dumps(x, ensure_ascii=False)


def prelude(plan):
    return (
        'var PID=' + J(plan['projectUuid']) + ', SCH=' + J(plan['schematicName']) + ', PAGE=' + J(plan['pageName']) + ', PAGEID=' + J(plan['pageUuid']) + ';\n' + r'''
function sleep(ms){ return new Promise(function(r){ setTimeout(r, ms); }); }
var TB = null;
async function pageState(){
  var out={projectUuid:'', pageUuid:'', pageName:'', readyState:'', expected:{projectUuid:PID,pageUuid:PAGEID}, err:[]};
  try{ var pi=await eda.dmt_Project.getCurrentProjectInfo(); if(pi) out.projectUuid=String(pi.uuid||pi.projectUuid||''); }catch(e){ out.err.push('project:'+String(e&&e.message||e).slice(0,80)); }
  try{ var pg=await eda.dmt_Schematic.getCurrentSchematicPageInfo(); if(pg){ out.pageUuid=String(pg.uuid||''); out.pageName=String(pg.name||''); } }catch(e){ out.err.push('page:'+String(e&&e.message||e).slice(0,80)); }
  try{ out.readyState=String((await eda.dmt_EditorControl.getDocumentReadyState(PAGEID))||'notLoaded'); }catch(e){ out.readyState='unknown'; out.err.push('ready:'+String(e&&e.message||e).slice(0,80)); }
  out.projectMatches=(out.projectUuid===PID); out.pageMatches=(out.pageUuid===PAGEID);
  out.ok=out.projectMatches && out.pageMatches && out.readyState==='ready';
  if(out.ok){
    var identity=await pageIdentity();
    out.ok=identity.schematicName===SCH && identity.pageName===PAGE;
  }
  return out;
}
async function openPagePrecheck(){
  // A0 (v3.3) fail-fast precheck: explicit project/page + readyState; AT MOST ONE explicit reopen; then a
  // SHORT bounded wait; if it is still not ready -> PAGE_NOT_READY immediately (no 14-loops, no session restart).
  var t0=Date.now();
  var before=await pageState();
  var R={ok:false, code:'', expected:{projectUuid:PID,pageUuid:PAGEID}, before:before, after:before, reopenAttempts:0,
         waitedMs:0, elapsedMs:0, action:''};
  if(before.ok){ R.ok=true; R.code='OK'; R.elapsedMs=Date.now()-t0; TB=TB||PAGEID; return R; }
  R.reopenAttempts=1;
  if(!before.projectMatches){ R.code='STATE_CONFLICT'; R.action='Select the matching project session'; return R; }
  try{ TB = await eda.dmt_EditorControl.openDocument(PAGEID); if(TB) await eda.dmt_EditorControl.activateDocument(TB); }catch(e){}
  for(var k=0;k<8;k++){ await sleep(400); R.waitedMs += 400; var s=await pageState(); R.after=s; if(s.ok) break; }
  R.elapsedMs=Date.now()-t0;
  if(R.after.ok){ R.ok=true; R.code='OK'; TB=TB||PAGEID; }
  else {
    R.ok=false; R.code='PAGE_NOT_READY';
    R.action='请在 EDA 中手动打开目标页（projectUuid='+PID+' / pageUuid='+PAGEID+'）并等它 ready 后再运行；不要反复重启会话，也不要整页删除重画。';
  }
  return R;
}
async function openPage(){
  // Normal stages: quick check only (no reopen loop — the single allowed reopen happened in the 00_open precheck).
  var s=await pageState();
  if(s.ok){ TB=TB||PAGEID; return {ok:true, fast:true}; }
  var err=new Error('PAGE_NOT_READY '+JSON.stringify(s)); err.code='PAGE_NOT_READY'; throw err;
}
// Read the identity of the project / page that is ACTUALLY open+focused right now.
async function pageIdentity(){
  var out={projectUuid:null, pageUuid:null, pageName:null, schematicUuid:null, schematicName:null, err:[]};
  try{ var pi=await eda.dmt_Project.getCurrentProjectInfo(); if(pi){ out.projectUuid=String(pi.uuid||pi.projectUuid||''); } }catch(e){ out.err.push('project:'+String(e&&e.message||e).slice(0,60)); }
  try{ var pg=await eda.dmt_Schematic.getCurrentSchematicPageInfo(); if(pg){ out.pageUuid=String(pg.uuid||''); out.pageName=String(pg.name||''); out.schematicUuid=String(pg.parentSchematicUuid||''); } }catch(e){ out.err.push('page:'+String(e&&e.message||e).slice(0,60)); }
  try{ if(out.schematicUuid){ var si=await eda.dmt_Schematic.getSchematicInfo(out.schematicUuid); if(si) out.schematicName=String(si.name||''); } }catch(e){ out.err.push('schematic:'+String(e&&e.message||e).slice(0,60)); }
  return out;
}
async function shot(){
  try { await eda.dmt_EditorControl.zoomToAllPrimitives(TB || PAGEID); await sleep(800); var img = await eda.dmt_EditorControl.getCurrentRenderedAreaImage(TB || PAGEID); if(img && img.arrayBuffer){ var buf = await img.arrayBuffer(); var by = new Uint8Array(buf); var s=''; for(var z=0; z<by.length; z++) s += String.fromCharCode(by[z]); return {size: buf.byteLength, b64: btoa(s)}; } } catch(e){ return {err: String(e && e.message || e).slice(0,120)}; }
  return null;
}
async function readWires(){
  var ws = (await eda.sch_PrimitiveWire.getAll()) || [];
  return ws.map(function(w){
    let line=w.line ?? w.getState_Line?.();
    if(Array.isArray(line?.[0]))line=line.flatMap(ptsToLine);
    return {id:w.primitiveId ?? w.getState_PrimitiveId?.(), net:w.net ?? w.getState_Net?.(), line:line};
  });
}
async function readParts(){ var cs = (await eda.sch_PrimitiveComponent.getAll()) || []; var out={parts:[], flags:[]}; for(var i=0;i<cs.length;i++){ var t=String(cs[i].componentType||''); if(t==='part') out.parts.push({ref:String(cs[i].designator), x:cs[i].x, y:cs[i].y, rot:cs[i].rotation, id:cs[i].primitiveId}); else if(t==='netflag') out.flags.push({x:cs[i].x, y:cs[i].y, net:cs[i].net||'', id:cs[i].primitiveId}); } return out; }
async function readLabels(ws){ ws = ws || await readWires(); var wids={}; for(var i=0;i<ws.length;i++) wids[ws[i].id]=1; var at = (await eda.sch_PrimitiveAttribute.getAll()) || []; var out=[]; for(var k=0;k<at.length;k++){ if(String(at[k].key)==='Name' && at[k].value && wids[at[k].parentPrimitiveId]) out.push({net:String(at[k].value), x:at[k].x, y:at[k].y, id:at[k].primitiveId}); } return out; }
async function readNetlist(){ try{ var nl = JSON.parse(String(await eda.sch_Netlist.getNetlist('JLCEDA'))); var out={}; for(var k in nl.components){ var c=nl.components[k], pr=c.props||{}, d=String(pr.Designator||''); var pm=c.pinInfoMap||{}, row={}; for(var pn in pm) row[String(pm[pn].number)]=String(pm[pn].net||''); out[d]=row; } return out; }catch(e){ return {err:String(e&&e.message||e).slice(0,120)}; } }
async function readLint(){ try{ var l=await edaEsbuildExportName.lintJSON(); var tot=0; for(var z in (l.counts||{})) tot+=l.counts[z]; var fs=(l.findings||[]).map(function(f){ return {rule:String(f.rule||''), message:String(f.message||'').slice(0,200), refs:(f.refs||[]).map(function(q){return String(q);}).slice(0,20)}; }); return {total:tot, counts:l.counts, findings:fs}; }catch(e){ return {err:String(e&&e.message||e).slice(0,120)}; } }
async function readDrc(){ try{ var d=(await eda.sch_Drc.check(true,false,true))||[]; var rules={}; var items=[]; for(var i=0;i<d.length;i++){ var r=String(d[i].rule||''); rules[r]=(rules[r]||0)+1; var prims=(d[i].primitives||[]).map(function(q){ return String((q&&q.designator)||(q&&q.name)||''); }).filter(function(x){return x!=='';}); items.push({rule:r, prims:prims}); } return {total:d.length, rules:rules, items:items}; }catch(e){ return {err:String(e&&e.message||e).slice(0,120)}; } }
function fnv(s){ var h=2166136261; for(var i=0;i<s.length;i++){ h ^= s.charCodeAt(i); h = Math.imul(h,16777619); } return (h>>>0).toString(16); }
function r1(x){ return Math.round(x*10)/10; }
async function stateFp(st, ws, l){
  // v3.2: accept an already-read snapshot (parts+flags / wires / labels) and compute the fingerprint from it;
  // only fall back to reading when a snapshot is not supplied.
  var _st = st || await readParts(); var _ws = ws || await readWires(); var _l = l || await readLabels(_ws);
  var parts = _st.parts.map(function(p){return p.ref+'@'+p.x+','+p.y+','+p.rot;}).sort().join(';');
  var fl = (_st.flags||[]).map(function(f){ return (Object.prototype.toString.call(f)==='[object Array]') ? (f[0]+','+f[1]) : (f.x+','+f.y); }).sort().join(';');
  var segs=[]; for(var i=0;i<_ws.length;i++){ var ln=_ws[i].line||[]; var nm=String(_ws[i].net||''); for(var k=0;k+3<ln.length;k+=4){ segs.push(nm+':'+r1(ln[k])+','+r1(ln[k+1])+','+r1(ln[k+2])+','+r1(ln[k+3])); } }
  segs.sort();
  var labs = _l.map(function(x){return x.net+'@'+r1(x.x)+','+r1(x.y);}).sort().join(';');
  var raw = parts+'|'+fl+'|'+segs.join(';')+'|'+labs;
  return {fp: 'p'+_st.parts.length+' f'+(_st.flags||[]).length+' w'+_ws.length+' s'+segs.length+' l'+_l.length+' h'+fnv(raw), parts:_st.parts.length, flags:(_st.flags||[]).length, wires:_ws.length, segs:segs.length, labels:_l.length, partsHash:fnv(parts), segHash:fnv(segs.join(';')), labHash:fnv(labs)};
}
function segsOf(pts){ var out=[]; for(var i=0;i+3<pts.length;i+=2) out.push([[pts[i],pts[i+1]],[pts[i+2],pts[i+3]]]); return out; }
function ptsToLine(pts){ return segsOf(pts).flat(2); }
function flatten(wires){ var out=[]; for(var i=0;i<wires.length;i++){ var ln=wires[i].line||[]; for(var k=0;k+3<ln.length;k+=4) out.push([[ln[k],ln[k+1]],[ln[k+2],ln[k+3]]]); } return out; }
function coveredBy(pts, cur){
  var pseg=segsOf(pts);
  for(var i=0;i<pseg.length;i++){
    var a=pseg[i][0], b=pseg[i][1];
    var dx=b[0]-a[0], dy=b[1]-a[1]; if(Math.abs(dx)+Math.abs(dy)<1e-9) continue;
    var iv=[];
    for(var j=0;j<cur.length;j++){
      var c=cur[j][0], d=cur[j][1];
      if(Math.abs(dx)<1e-9){
        if(Math.abs(c[0]-a[0])>0.05 || Math.abs(d[0]-a[0])>0.05) continue;
        var lo=Math.min(c[1],d[1]), hi=Math.max(c[1],d[1]);
        var t0=(lo-a[1])/dy, t1=(hi-a[1])/dy; if(t0>t1){var tt=t0;t0=t1;t1=tt;}
        t0=Math.max(0,t0); t1=Math.min(1,t1); if(t1>t0) iv.push([t0,t1]);
      } else {
        if(Math.abs(c[1]-a[1])>0.05 || Math.abs(d[1]-a[1])>0.05) continue;
        var lo2=Math.min(c[0],d[0]), hi2=Math.max(c[0],d[0]);
        var u0=(lo2-a[0])/dx, u1=(hi2-a[0])/dx; if(u0>u1){var tt2=u0;u0=u1;u1=tt2;}
        u0=Math.max(0,u0); u1=Math.min(1,u1); if(u1>u0) iv.push([u0,u1]);
      }
    }
    if(!iv.length) return false;
    iv.sort(function(x,y){return x[0]-y[0];});
    var cover=0;
    for(var q=0;q<iv.length;q++){ if(iv[q][0] <= cover+0.05/Math.max(Math.abs(dx),Math.abs(dy))){ if(iv[q][1]>cover) cover=iv[q][1]; } }
    if(cover < 1-0.05/Math.max(Math.abs(dx),Math.abs(dy))) return false;
  }
  return true;
}
''')


def stage_open(plan):
    return prelude(plan) + r'''
var PRE=null;
try{ PRE=await openPagePrecheck(); }catch(e){ PRE={ok:false, code:'PAGE_NOT_READY', expected:{projectUuid:PID,pageUuid:PAGEID}, before:null, after:null, reopenAttempts:0, waitedMs:0, elapsedMs:0, action:'openPagePrecheck threw: '+String(e&&e.message||e).slice(0,160)}; }
if(!PRE.ok){
  return {at:new Date().toISOString(), ok:false, code:'PAGE_NOT_READY', precheck:PRE,
          identity:{projectUuid:(PRE.before||{}).projectUuid||null, pageUuid:(PRE.before||{}).pageUuid||null, pageName:(PRE.before||{}).pageName||null},
          fp:null, counts:null};
}
var st = await readParts(); var ws = await readWires(); var l = await readLabels(ws); var f = await stateFp(st, ws, l);
var idn = await pageIdentity();
// v3.27.3-rc27-geometry-hardgate: read-only Board/PCB association precheck (folded into the same 00_open invoke: 0 extra
// EDA invokes, 0 writes).  A plan drawn on a schematic-only page used to fail late as lint_zero=None.
async function _boardPrecheck(){
  var out={ok:false, code:'BOARD_REQUIRED', projectUuid:PID, pageUuid:PAGEID, boardCount:0, boardPcbCount:0,
           standalonePcbCount:0, boards:[], matchedBoard:null, reason:'', action:''};
  var info=null;
  try{ info=await eda.dmt_Project.getCurrentProjectInfo(); }catch(e){ out.code='BOARD_PRECHECK_UNAVAILABLE'; out.reason='PROJECT_INFO_ERROR'; out.error=String(e&&e.message||e).slice(0,160); return out; }
  if(!info){ out.code='BOARD_PRECHECK_UNAVAILABLE'; out.reason='NO_PROJECT'; return out; }
  var data=Array.isArray(info.data)?info.data.slice(0):[];
  if(!data.length && Array.isArray(info.boards)) data=info.boards.slice(0);
  if(!data.length) data=await eda.dmt_Board.getAllBoardsInfo();
  var boards=[]; var standalonePcb=0;
  for(var bi=0; bi<data.length; bi++){
    var b=data[bi]; if(!b || typeof b!=='object') continue;
    if(String(b.itemType||'')==='PCB'){ standalonePcb++; continue; }
    if(b.itemType && String(b.itemType)!=='Board') continue;
    if(!b.itemType && !b.schematic && !b.pcb) continue;
    var sch=b.schematic||null, pcb=b.pcb||null;
    if(!pcb && b.pcbUuid) pcb={uuid:b.pcbUuid, name:b.pcbName||''};
    var pcbObj=null;
    if(pcb){
      if(typeof pcb==='string') pcbObj={uuid:pcb, name:''};
      else pcbObj={uuid:String(pcb.uuid||pcb.pcbUuid||''), name:String(pcb.name||pcb.pcbName||'')};
      if(!pcbObj.uuid && !pcbObj.name) pcbObj=null;
    }
    var pgs=(sch&&Array.isArray(sch.page))?sch.page:[];
    var hasPage=false;
    for(var pi=0; pi<pgs.length; pi++){
      var pg=pgs[pi]||{};
      if(String(pg.uuid||'')===String(PAGEID)){ hasPage=true; break; }
      if(!pg.uuid && pg.name===PAGE && sch && sch.name===SCH){ hasPage=true; break; }
    }
    var rec={uuid:String(b.uuid||b.boardUuid||''), name:String(b.name||''),
             schematicUuid:String((sch&&sch.uuid)||''), schematicName:String((sch&&sch.name)||''),
             pageUuids:pgs.map(function(x){return String((x&&x.uuid)||'');}),
             hasPage:hasPage, hasPcb:!!pcbObj, pcbUuid:pcbObj?pcbObj.uuid:'', pcbName:pcbObj?pcbObj.name:''};
    boards.push(rec);
  }
  out.boards=boards; out.boardCount=boards.length;
  out.boardPcbCount=boards.filter(function(x){return x.hasPcb;}).length;
  out.standalonePcbCount=standalonePcb;
  var matched=null;
  for(var mi=0; mi<boards.length; mi++){ if(boards[mi].hasPage && boards[mi].hasPcb){ matched=boards[mi]; break; } }
  if(matched){
    out.ok=true; out.code='BOARD_OK'; out.matchedBoard={name:matched.name, uuid:matched.uuid, pcbUuid:matched.pcbUuid, pcbName:matched.pcbName};
    return out;
  }
  var withPage=boards.filter(function(x){return x.hasPage;});
  if(!boards.length){ out.reason='NO_BOARD'; }
  else if(!withPage.length){ out.reason='PAGE_NOT_IN_BOARD'; }
  else { out.reason='NO_PCB'; }
  out.action='请先创建 PCB，并在原理图与 PCB 之间建立 Board 关联；未写入任何器件。';
  return out;
}
var boardCheck=null;
try{ boardCheck=await _boardPrecheck(); }catch(e){ boardCheck={ok:false, code:'BOARD_PRECHECK_UNAVAILABLE', projectUuid:PID, pageUuid:PAGEID, reason:'EXCEPTION', error:String(e&&e.message||e).slice(0,160), boards:[], boardCount:0}; }
return {at:new Date().toISOString(), ok:true, code:'OK', precheck:PRE, fp:f.fp, counts:{parts:st.parts.length, flags:st.flags.length, wires:ws.length, segs:f.segs, labels:l.length},
        identity:idn, boardCheck:boardCheck,
        parts:st.parts.map(function(p){return p.ref+'@'+p.x+','+p.y+','+p.rot;}).sort(),
        flags:st.flags.map(function(q){return q.x+','+q.y;}).sort()};
'''


def stage_clear_batch(plan, max_w=64, max_p=64):
    if plan.get('wireMode')=='tree-v1':
        return prelude(plan)+'''
await openPage();
const st=await readParts(), wires=await readWires(), notes=await eda.sch_PrimitiveText.getAll();
if(st.parts.length || st.flags.length || wires.length || notes.length) throw Error('PAGE_NOT_EMPTY');
return {delW:0,delP:0,partsLeft:0,wiresLeft:0};
'''
    return prelude(plan) + '\nvar MAXW=' + str(max_w) + ', MAXP=' + str(max_p) + ';\n' + r"""
await openPage(); await sleep(150);
// BULK array delete: sch_PrimitiveWire.delete(ids[]) / sch_PrimitiveComponent.delete(ids[]) are ~100x faster than per-item loops
var ws = (await eda.sch_PrimitiveWire.getAll()) || [];
var wids = ws.slice(0, MAXW).map(function(w){ return w.primitiveId; });
var delW = 0;
if(wids.length){ try{ await eda.sch_PrimitiveWire.delete(wids); delW = wids.length; }catch(e){ delW = 0; } }
var cs = (await eda.sch_PrimitiveComponent.getAll()) || [];
var pids = cs.filter(function(c){ var t=String(c.componentType||''); return t==='part'||t==='netflag'; }).slice(0, MAXP).map(function(c){ return c.primitiveId; });
var delP = 0;
if(pids.length){ try{ await eda.sch_PrimitiveComponent.delete(pids); delP = pids.length; }catch(e){ delP = 0; } }
await sleep(150);
var ws2 = (await eda.sch_PrimitiveWire.getAll()) || [];
var cs2 = (await eda.sch_PrimitiveComponent.getAll()) || [];
var ps2 = cs2.filter(function(c){ var t=String(c.componentType||''); return t==='part'||t==='netflag'; });
return {at:new Date().toISOString(), delW:delW, delP:delP, wiresLeft:ws2.length, partsLeft:ps2.length};
"""


def stage_clear_finalize(plan):
    return prelude(plan) + r'''
await openPage(); await sleep(200);
try{ await eda.sch_Document.save(); }catch(e){}
await openPage();
if(!(await eda.sch_Document.waitForAllDocsConsistent())?.ok) throw Error('PAGE_SYNC_FAILED');
var st = await readParts(); var ws2 = await readWires(); var f = await stateFp();
var idn = await pageIdentity();
return {at:new Date().toISOString(), cleared: (st.parts.length===0 && st.flags.length===0 && ws2.length===0), parts:st.parts.length, flags:st.flags.length, wires:ws2.length, fp:f.fp, identity:idn, counts:{parts:st.parts.length, flags:st.flags.length, wires:ws2.length}};
'''


def stage_place(plan, batch):
    parts = [p for p in plan['parts'] if p['ref'] in batch['refs']]
    exp_pins = {p['ref']: plan['pins'][p['ref']] for p in parts}
    return prelude(plan) + '\nvar BATCH=' + J(parts) + ';\nvar EXPINS=' + J(exp_pins) + ';\nvar PLANPARTS=' + J(plan['parts']) + ';\n' + r'''
await openPage();
var cs = (await eda.sch_PrimitiveComponent.getAll()) || [];
var have = {}; for(var i=0;i<cs.length;i++){ if(String(cs[i].componentType)==='part') have[String(cs[i].designator)]=cs[i]; }
var added=[], skipped=[], fails=[];
for(var b=0;b<BATCH.length;b++){
  var p=BATCH[b];
  if(have[p.ref]){ skipped.push(p.ref); continue; }
  var dev=null; try{ dev=await eda.lib_Device.getByLcscIds(p.lcsc); }catch(e){}
  if(!dev){ fails.push(p.ref+':noDev'); continue; }
  var ok=false;
  for(var at=0; at<3 && !ok; at++){
    try{ var rr=await eda.sch_SourcePrimitiveComponent.add({projectId:PID, schematicName:SCH, pageName:PAGE, libraryUuid:dev.libraryUuid, name:dev.name, x:p.x, y:p.y, designator:p.ref, rotation:p.rot}); if(rr&&rr.ok) ok=true; }catch(e){ await sleep(200); }
  }
  if(ok) added.push(p.ref); else fails.push(p.ref+':add');
  await sleep(30);
}
await sleep(100);
try{ await eda.sch_Document.save(); }catch(e){}
try{ await eda.sch_Document.waitForAllDocsConsistent(); }catch(e){}
await sleep(150);
var st = await readParts(); var byRef = {}; st.parts.forEach(function(q){ byRef[q.ref]=q; });
var pinMismatch = [];
for(var r in EXPINS){
  var c = byRef[r]; if(!c){ pinMismatch.push(r+':missing'); continue; }
  var ps = (await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(c.id)) || [];
  var exp = EXPINS[r]; var seen = {};
  for(var q=0;q<ps.length;q++){ var pn=String(ps[q].pinNumber); seen[pn]=1; var e=exp[pn]; if(!e){ pinMismatch.push(r+'.'+pn+':unexpected'); continue; } if(Math.abs(ps[q].x-e[0])>0.51 || Math.abs(ps[q].y-e[1])>0.51) pinMismatch.push(r+'.'+pn+':'+ps[q].x+','+ps[q].y+'!='+e[0]+','+e[1]); }
  for(var k in exp) if(!seen[k]) pinMismatch.push(r+'.'+k+':absent');
}
var coordMismatch=[];
for(var i2=0;i2<PLANPARTS.length;i2++){ var pp=PLANPARTS[i2]; var c2=byRef[pp.ref]; if(c2 && (Math.abs(c2.x-pp.x)>0.51||Math.abs(c2.y-pp.y)>0.51||Number(c2.rot)!==Number(pp.rot))) coordMismatch.push(pp.ref+':'+c2.x+','+c2.y+','+c2.rot); }
var png = await shot();
var wsP = await readWires(); var lP = await readLabels(wsP); var f = await stateFp(st, wsP, lP);
return {at:new Date().toISOString(), added:added, skipped:skipped, fails:fails, partsNow:Object.keys(byRef).length, pinMismatch:pinMismatch, coordMismatch:coordMismatch,
        parts: st.parts.map(function(q){ return {ref:q.ref, x:q.x, y:q.y, rot:q.rot}; }),
        fp:f.fp, counts:{parts:f.parts, flags:f.flags, wires:f.wires, segs:f.segs, labels:f.labels}, png:png};
'''


def stage_atom_write(plan, block, items, canvas_trees=False):
    """Write the items (wires/flags/labels) of one side / chunk of an atomic task. Idempotent.

    v3.2 speed: ONE snapshot per invoke.  readParts once; readWires only when the chunk has wires
    or labels; readLabels(curWires) reuses the already-read wires; after the writes the local
    snapshot is updated and stateFp(st, ws, labs) is computed from it (no extra full-page read).
    A flag-only chunk reads no wires/labels and returns fp=null; the atom check (a fresh full
    readback) then supplies the fingerprint.
    """
    has_w = any(it['t'] == 'w' for it in items)
    has_f = any(it['t'] == 'f' for it in items)
    has_l = any(it['t'] == 'l' for it in items)
    need_w = has_w or has_l
    if need_w:
        read_w = 'var curWires = await readWires(); var cur = flatten(curWires);'
    else:
        read_w = 'var curWires = null; var cur = [];'
    read_l = 'var labs = await readLabels(curWires);' if has_l else 'var labs = null;'
    tree = plan.get('wireMode') == 'tree-v1'
    if canvas_trees and not tree:
        raise ValueError('CANVAS_REQUIRES_TREE_PLAN')
    indices = {it['i'] for it in items if it['t']=='w'}
    groups = {str(i):g for g in plan.get('draft',{}).get('nets',[]) for i in g['indices'] if i in indices} if tree else {}
    js = prelude(plan) + 'var TREES='+J(groups)+';var LEADS='+J(plan.get('meta',{}).get('labelLeadByRot',{}))+';\nvar BLOCK=' + J(block) + ';\nvar ITEMS=' + J(items) + ';\nvar HAS_W=' + J(bool(has_w)) + ';\nvar HAS_F=' + J(bool(has_f)) + ';\nvar HAS_L=' + J(bool(has_l)) + ';\nvar WIRES=' + J(plan['wires']) + ';\nvar FLAGS=' + J(plan['flags']) + ';\nvar LABELS=' + J(plan['labels']) + ';\nvar PINS=' + J(plan['pins']) + ';\nvar ROT=' + J(plan.get('pinRot', {})) + ';\n' + r'''
await openPage();
var st0 = await readParts(); var fl = st0.flags.map(function(f){ return [f.x, f.y]; });
<<READW>>
<<READL>>
var created=[], skipped=[], fails=[], pendingNames=[];
const useCanvasTrees=<<CANVAS_TREES>>;
function treeMatches(w, tree){
  if(!w || w.net!==tree.net || !w.line?.length || w.line.length%4)return false;
  const got=flatten([w]), target=tree.indices.flatMap(i=>segsOf(WIRES[i].pts));
  return target.every(s=>coveredBy(s.flat(),got)) && got.every(s=>coveredBy(s.flat(),target));
}
for(var k=0;k<ITEMS.length;k++){
  var it=ITEMS[k];
  if(it.t==='w'){
    var pts=WIRES[it.i].pts, net=WIRES[it.i].net;
    if(TREES[it.i]){
      var tree=TREES[it.i], present=tree.indices.filter(i=>coveredBy(WIRES[i].pts,cur));
      if(present.length===tree.indices.length){
        if(useCanvasTrees && curWires.filter(w=>treeMatches(w,tree)).length!==1)
          throw Error('TREE_GROUP_OR_NET_MISMATCH '+tree.net);
        skipped.push('w'+it.i);continue;
      }
      if(present.length){fails.push({item:'w'+it.i,err:'PARTIAL_TREE: inspect readback before retry'});break;}
      if(useCanvasTrees){
        // Submit all branches in a single call. Naming each branch separately
        // can leave multiple NET attributes on the merged group.
        await openPage();
        const paths=tree.indices.map(i=>WIRES[i].pts);
        const written=await eda.sch_PrimitiveWire.create(paths,tree.net);
        const id=written?.primitiveId ?? written?.getState_PrimitiveId?.();
        if(!id || curWires.some(w=>w.id===id))throw Error('CANVAS_WRITE_OR_MERGE '+tree.net);
        pendingNames.push([id,tree]);
        curWires.push({id,net:tree.net,line:paths.flatMap(ptsToLine)});
        for(let i of tree.indices){
          created.push('w'+i);cur.push(...segsOf(WIRES[i].pts));
        }
        continue;
      }
      var treeReply=await eda.sch_SourcePrimitiveWire.add({projectId:PID,schematicName:SCH,pageName:PAGE,
          line:tree.indices.map(i=>WIRES[i].pts),net:tree.net});
      if(!treeReply || !treeReply.ok || !treeReply.value || treeReply.value.notApplicable || !treeReply.value.primitiveId){
        fails.push({item:'w'+it.i,err:'TREE_WRITE_FAILED '+JSON.stringify(treeReply?.error)});break;
      }
      pendingNames.push([treeReply.value.primitiveId,tree]);
      for(let i of tree.indices){
        created.push('w'+i); cur.push(...segsOf(WIRES[i].pts));
        curWires.push({net:tree.net,line:ptsToLine(WIRES[i].pts)});
      }
      continue;
    }
    if(coveredBy(pts, cur)){ skipped.push('w'+it.i); continue; }
    var ok=false, le='';
    for(var at=0; at<4 && !ok; at++){
      try{ var wr = net ? await eda.sch_PrimitiveWire.create(pts, net) : await eda.sch_PrimitiveWire.create(pts); ok=true; }catch(e){ le=String(e&&e.message||e).slice(0,60); await sleep(300); }
    }
    if(ok){ created.push('w'+it.i); var ss=segsOf(pts); for(var q=0;q<ss.length;q++) cur.push(ss[q]); curWires.push({net: net, line: ptsToLine(pts)}); }
    else fails.push({item:'w'+it.i, err:le});
    await sleep(40);
  } else if(it.t==='f'){
    var fx=FLAGS[it.i].x, fy=FLAGS[it.i].y, hit=false;
    for(var j=0;j<fl.length;j++){ if(Math.abs(fl[j][0]-fx)<0.51 && Math.abs(fl[j][1]-fy)<0.51){ hit=true; break; } }
    if(hit){ skipped.push('f'+it.i); continue; }
    var okF=false;
    for(var at2=0; at2<3 && !okF; at2++){
      try{ var rf=await eda.sch_SourcePrimitiveComponent.addNetFlag({projectId:PID, schematicName:SCH, pageName:PAGE, type:'Ground', net:'GND', x:fx, y:fy, rotation:180}); if(rf&&rf.ok) okF=true; }catch(e){ await sleep(200); }
    }
    if(okF){ created.push('f'+it.i); fl.push([fx,fy]); } else fails.push({item:'f'+it.i});
    await sleep(40);
  } else if(it.t==='l'){
    var lb=LABELS[it.i]; var xy=PINS[lb.ref][lb.pin];
    var rot=ROT[lb.ref+'.'+lb.pin]||0; var dir={0:[1,0],90:[0,1],180:[-1,0],270:[0,-1]}[rot]||[1,0];
    var lead=Number(LEADS[rot]||30), ex=xy[0]+lead*dir[0], ey=xy[1]+lead*dir[1];
    var hit2=false;
    for(var j2=0;j2<labs.length;j2++){ if(labs[j2].net===lb.net && Math.abs(labs[j2].x-ex)<0.8 && Math.abs(labs[j2].y-ey)<0.8){ hit2=true; break; } }
    if(hit2){ skipped.push('l'+it.i); continue; }
    var okL=false;
    for(var at3=0; at3<3 && !okL; at3++){
      try{ var lr=await eda.sch_SourcePrimitiveAttribute.addNetLabel({projectId:PID, schematicName:SCH, pageName:PAGE, net:lb.net, x:xy[0], y:xy[1], rotation:0}); if(lr&&lr.ok) okL=true; }catch(e){ await sleep(200); }
    }
    if(okL){ created.push('l'+it.i); labs.push({net:lb.net, x:ex, y:ey});
      // addNetLabel also creates the 30-long NETLESS auto lead wire (pin -> label anchor) in the page
      curWires.push({net:null, line:[xy[0],xy[1],ex,ey]}); cur.push([[xy[0],xy[1]],[ex,ey]]);
    } else fails.push({item:'l'+it.i});
    await sleep(40);
  }
}
if(pendingNames.length){
  let barrier=await eda.sch_Document.waitForAllDocsConsistent();
  if(!barrier?.ok) throw Error('TREE_SYNC_FAILED');
  if(useCanvasTrees){
    await openPage();
    curWires=await readWires();
    for(const [id,t] of pendingNames){
      if(!treeMatches(curWires.find(w=>w.id===id),t))throw Error('CANVAS_READBACK_DIFF '+t.net);
    }
  }
  let attrs=await eda.sch_PrimitiveAttribute.getAll();
  for(let [wid,t] of pendingNames){
    let names=attrs.filter(a=>a.parentPrimitiveId===wid && a.key==='Name');
    if(names.length!==1)throw Error('TREE_NAME_COUNT '+t.net+' '+names.length);
    let att=names[0];
    if(!att || String(att.value)!==t.net) throw Error('TREE_NAME_MISMATCH '+t.net);
    let box=t.box;
    await eda.sch_PrimitiveAttribute.modify(att.primitiveId,{rotation:0,x:box[0],y:box[1],alignMode:3,fontSize:7,valueVisible:true,keyVisible:false});
  }
}
await sleep(80);
if(!await eda.sch_Document.save()) throw Error('ROUTE_SAVE_FAILED');
if(!(await eda.sch_Document.waitForAllDocsConsistent())?.ok) throw Error('ROUTE_SYNC_FAILED');
await sleep(120);
var f = null;
if(HAS_L){ var stLocal = {parts: st0.parts, flags: fl}; f = await stateFp(stLocal, curWires, labs); }
return {at:new Date().toISOString(), block:BLOCK, created:created, skipped:skipped, fails:fails, fp: f ? f.fp : null, hasLocalSnapshot: !!f, counts:{parts:st0.parts.length, flags:fl.length, wires:curWires?curWires.length:null, segs:f?f.segs:null, labels:labs?labs.length:null}};
'''

    return js.replace('<<READW>>', read_w).replace('<<READL>>', read_l).replace('<<CANVAS_TREES>>', J(bool(canvas_trees)))


def stage_atom_check(plan, pins, block, atom, expect_fp=None):
    """Read-only local check for one atomic task: ONE fresh full readback + netlist, NO full DRC, NO routine screenshot.

    v3.2: stateFp(st, ws, labs) reuses this readback; the expected fp from the write step is compared to
    the FRESH fp.  No screenshot here — routine atomic screenshots are cancelled; a failure diagnostic
    screenshot is taken by stage_diag_shot only when the local check fails.
    """
    return prelude(plan) + '\nvar PINSET=' + J(pins) + ';\nvar BLOCK=' + J(block) + ';\nvar ATOM=' + J(atom) + ';\nvar EXPECTFP=' + J(expect_fp or '') + ';\n' + r'''
await openPage();
var st = await readParts(); var ws = await readWires(); var labs = await readLabels(ws); var nl = await readNetlist();
var f = await stateFp(st, ws, labs);
var sub={}; for(var i=0;i<PINSET.length;i++){ var k=PINSET[i]; var p=k.split('.'); var r=p[0], pn=p.slice(1).join('.'); sub[k]=String((nl[r]||{})[pn]||''); }
return {at:new Date().toISOString(), block:BLOCK, atom:ATOM, fp:f.fp, expectedFp:EXPECTFP, fpChanged: !!(EXPECTFP && f.fp !== EXPECTFP),
        snapshotReused:true, parts:st.parts, flags:st.flags, wires:ws, labels:labs, netlist:nl, netlistSubset:sub, png:null,
        counts:{parts:f.parts, flags:f.flags, wires:f.wires, segs:f.segs, labels:f.labels}};
'''


def stage_diag_shot(plan):
    """Read-only diagnostic screenshot taken ONLY after a failed local check (failure diagnostics are kept)."""
    return prelude(plan) + r'''
await openPage();
var st = await readParts(); var ws = await readWires(); var labs = await readLabels(ws); var f = await stateFp(st, ws, labs);
var png = await shot();
return {at:new Date().toISOString(), fp:f.fp, png:png, parts:st.parts, flags:st.flags, wires:ws, labels:labs, counts:{parts:f.parts, flags:f.flags, wires:f.wires, segs:f.segs, labels:f.labels}};
'''


def stage_block_drc(plan, block, keys):
    """ONE full DRC + lint at functional-block completion (plus netlist for the block's pins)."""
    return prelude(plan) + '\nvar KEYS=' + J(list(keys)) + ';\nvar BLOCK=' + J(block) + ';\nvar TARGET=' + J(plan['targetNetlist']) + ';\n' + r'''
await openPage();
var nl = await readNetlist();
var mismatch=[]; var checked=0;
for(var i=0;i<KEYS.length;i++){ var k=KEYS[i]; checked++; var p=k.split('.'); var ref=p[0], pn=p.slice(1).join('.'); var act=''; try{ act=(nl[ref]||{})[pn]||''; }catch(e){} if(String(act)!==String(TARGET[k]||'')) mismatch.push(k+' target='+(TARGET[k]||'')+' actual='+act); }
var drc = await readDrc(); var lint = await readLint();
var stB = await readParts(); var wsB = await readWires(); var labB = await readLabels(wsB); var f = await stateFp(stB, wsB, labB);
var png = await shot();
return {at:new Date().toISOString(), block:BLOCK, netcheck:{checked:checked, mismatch:mismatch}, drc:drc, lint:lint, fp:f.fp, png:png,
        counts:{parts:f.parts, flags:f.flags, wires:f.wires, segs:f.segs, labels:f.labels}};
'''


def stage_nc(plan, keys):
    return prelude(plan) + '\nvar NC=' + J(keys) + ';\n' + r'''
await openPage(); await sleep(150);
var st=await readParts(); var byRef={}; st.parts.forEach(function(q){byRef[q.ref]=q;});
var attrs=(await eda.sch_PrimitiveAttribute.getAll())||[];
var pinIdBy={};
for(var i=0;i<attrs.length;i++){ if(String(attrs[i].key)!=='Pin Number') continue; var par=String(attrs[i].parentPrimitiveId||''); var ref=null; for(var r in byRef){ if(par.indexOf(byRef[r].id)===0){ ref=r; break; } } if(ref) pinIdBy[ref+'.'+String(attrs[i].value)]=par; }
var done=0, skipped=0, fails=[];
for(var j=0;j<NC.length;j++){
  var k=NC[j]; var pp=k.split('.'); var ref=pp[0], pn=pp.slice(1).join('.');
  var c=byRef[ref]; if(!c){ fails.push(k+':noPart'); continue; }
  var ps=(await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(c.id))||[];
  var cur=null; for(var q=0;q<ps.length;q++){ if(String(ps[q].pinNumber)===pn){ cur=ps[q]; break; } }
  if(!cur){ fails.push(k+':noPin'); continue; }
  if(cur.noConnected){ skipped++; continue; }
  var pid=pinIdBy[k];
  if(!pid){ fails.push(k+':noPinId'); continue; }
  var ok=false;
  for(var at=0; at<3 && !ok; at++){ try{ var rn=await eda.sch_SourcePin.setNoConnect({projectId:PID, schematicName:SCH, pageName:PAGE, primitiveId:c.id, pinId:pid, noConnect:true}); if(rn&&rn.ok) ok=true; }catch(e){} }
  if(ok) done++; else fails.push(k+':setFail');
  await sleep(6);
}
await sleep(100);
try{ await eda.sch_Document.save(); }catch(e){}
try{ await eda.sch_Document.waitForAllDocsConsistent(); }catch(e){}
await sleep(150);
var st2=await readParts(); var byRef2={}; st2.parts.forEach(function(q){byRef2[q.ref]=q;});
var bad=[]; var ncCount=0;
for(var j2=0;j2<NC.length;j2++){
  var k2=NC[j2]; var p2=k2.split('.'); var ref2=p2[0], pn2=p2.slice(1).join('.');
  var c2=byRef2[ref2]; var ps2=c2?(await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(c2.id))||[]:[];
  var cur2=null; for(var q2=0;q2<ps2.length;q2++){ if(String(ps2[q2].pinNumber)===pn2){ cur2=ps2[q2]; break; } }
  if(cur2 && cur2.noConnected) ncCount++; else bad.push(k2);
}
var f=await stateFp();
return {at:new Date().toISOString(), done:done, skipped:skipped, fails:fails, ncCount:ncCount, bad:bad, fp:f.fp, counts:{parts:f.parts, flags:f.flags, wires:f.wires, segs:f.segs, labels:f.labels}};
'''


def stage_attr(plan, refs):
    pos=plan['draft']['parts'] if plan.get('wireMode')=='tree-v1' else {}
    fallback={part['ref']:str(part.get('value') or '').strip() for part in plan['parts']}
    return prelude(plan) + 'var FALLBACK='+J(fallback)+';\nvar POS='+J(pos)+';\nvar ATTRREFS=' + J(list(refs)) + ';\n' + r"""
await openPage(); await sleep(80);
var T={};
var st=await readParts(); var byRef={}; st.parts.forEach(function(q){byRef[q.ref]=q;});
function groupAttrs(all, byRef){
  var g={};
  for(var i=0;i<all.length;i++){ var par=String(all[i].parentPrimitiveId||''); var hit=null;
    for(var r in byRef){ if(par.indexOf(byRef[r].id)===0){ hit=r; break; } }
    if(hit){ (g[hit]=g[hit]||[]).push(all[i]); } }
  return g;
}
function pick(at6){ var nA=null, vA=null; for(var a=0;a<at6.length;a++){ var kk=String(at6[a].key); if(kk==='Name') nA=at6[a]; if(kk==='Value') vA=at6[a]; } return {nA:nA, vA:vA}; }
var t0=Date.now();
var all0=(await eda.sch_PrimitiveAttribute.getAll())||[];
T.readAll=Date.now()-t0;
var ga=groupAttrs(all0, byRef);
var changed=0, skipped=0, noValue=[], problems=[];
var t1=Date.now();
for(var t=0;t<ATTRREFS.length;t++){
  var ref=ATTRREFS[t]; var c=byRef[ref]; if(!c){ problems.push(ref+':noPart'); continue; }
  var at6=ga[ref]||[]; if(!at6.length){ try{ at6=(await eda.sch_PrimitiveAttribute.getAll(c.id))||[]; }catch(e){} }  // fallback only when page-wide grouping misses this ref
  var pk=pick(at6); var nameA=pk.nA, valA=pk.vA;
  if(!nameA){ problems.push(ref+':noName'); continue; }
  if(POS[ref]){
    let box=POS[ref], des=at6.find(a=>a.key==='Designator');
    if(!des) throw Error('DESIGNATOR_MISSING '+ref);
    let opt={rotation:0,alignMode:3,fontSize:7,valueVisible:true,keyVisible:false,x:box[0],y:box[1]+11};
    await eda.sch_PrimitiveAttribute.modify(des.primitiveId,opt);
    let fields={...opt,y:box[1]};
    if(!valA && !String(nameA.value??'').trim()){
      if(!FALLBACK[ref]) throw Error('MISSING_NAME_AND_VALUE '+ref);
      fields.value=FALLBACK[ref];
    }
    await eda.sch_PrimitiveAttribute.modify((valA||nameA).primitiveId,fields);
    changed++;
    if(!valA){ noValue.push(ref);continue; }
  }
  if(!valA){ noValue.push(ref); var needH=(nameA.valueVisible!==false || nameA.keyVisible!==false); if(needH){ try{ await eda.sch_PrimitiveAttribute.modify(nameA.primitiveId,{valueVisible:false,keyVisible:false}); changed++; }catch(e){ problems.push(ref+':modNameFail'); } } else skipped++; await sleep(4); continue; }
  var needName = (String(nameA.value)!==String(valA.value)) || nameA.valueVisible===true || nameA.keyVisible===true;
  var needVal = valA.valueVisible!==true || valA.keyVisible===true;
  if(needName){ try{ await eda.sch_PrimitiveAttribute.modify(nameA.primitiveId, {value:String(valA.value), valueVisible:false, keyVisible:false}); changed++; }catch(e){ problems.push(ref+':nameFail'); } }
  if(needVal){ try{ await eda.sch_PrimitiveAttribute.modify(valA.primitiveId, {valueVisible:true, keyVisible:false}); changed++; }catch(e){ problems.push(ref+':valFail'); } }
  if(!needName && !needVal) skipped++;
  await sleep(4);
}
T.mod=Date.now()-t1;
if(changed>0){
  await sleep(60);
  var ts=Date.now(); try{ await eda.sch_Document.save(); }catch(e){} T.save=Date.now()-ts;
  var tw=Date.now(); try{ await eda.sch_Document.waitForAllDocsConsistent(); }catch(e){} T.wait=Date.now()-tw;
  await sleep(100);
} else { T.save=0; T.wait=0; T.skippedSave=true; }
var tv=Date.now();
var all7=(await eda.sch_PrimitiveAttribute.getAll())||[];
var ga7=groupAttrs(all7, byRef);
T.verify=Date.now()-tv;
var viol=[];
for(var t2=0;t2<ATTRREFS.length;t2++){
  var r2=ATTRREFS[t2]; var c2=byRef[r2]; if(!c2){ viol.push(r2+':missing'); continue; }
  var at7=ga7[r2]||[]; if(!at7.length){ try{ at7=(await eda.sch_PrimitiveAttribute.getAll(c2.id))||[]; }catch(e){} }
  var pk2=pick(at7); var nA=pk2.nA, vA=pk2.vA;
  if(!nA){ viol.push(r2+':noName'); continue; }
  if(!vA){ if(POS[r2] && !String(nA.value??'').trim()) viol.push(r2+':emptyName'); if(nA.valueVisible!==Boolean(POS[r2])) viol.push(r2+':nameVisibleNoValue'); continue; }
  if(String(nA.value)!==String(vA.value) || nA.valueVisible!==false || vA.valueVisible!==true) viol.push(r2+':attrMismatch');
}
var tf=Date.now();
var f=await stateFp();
T.fp=Date.now()-tf; T.total=Date.now()-t0;
return {at:new Date().toISOString(), changed:changed, skipped:skipped, noValue:noValue, problems:problems, violations:viol, timing:T, fp:f.fp, counts:{parts:f.parts, flags:f.flags, wires:f.wires, segs:f.segs, labels:f.labels}};
"""


def stage_final_read(plan):
    return prelude(plan) + r'''
await openPage(); await sleep(500);
if(!(await eda.sch_Document.save())) throw Error('SAVE_FAILED');
var ready=await eda.sch_SourceDocument.waitForPersistReady({projectId:PID});
if(!ready.ok)throw Error('PERSIST_FAILED '+JSON.stringify(ready.error));
TB=await eda.dmt_EditorControl.openDocument(PAGEID);
if(!TB || !await eda.dmt_EditorControl.closeDocument(TB))throw Error('RELOAD_CLOSE_FAILED');
TB=await eda.dmt_EditorControl.openDocument(PAGEID);
if(!TB || !await eda.dmt_EditorControl.activateDocument(TB) || !await eda.dmt_EditorControl.waitForDocumentReady(TB,20000))throw Error('RELOAD_FAILED');
await openPage();
try{ await eda.sch_Document.waitForAllDocsConsistent(); }catch(e){} await sleep(300);
var st = await readParts(); var ws = await readWires(); var labels = await readLabels(ws);
var pinsAll = {}; var attrState = {};
for(var i=0;i<st.parts.length;i++){
  var c=st.parts[i];
  var ps=(await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(c.id))||[];
  var row={}; for(var q=0;q<ps.length;q++){ row[String(ps[q].pinNumber)]={x:ps[q].x, y:ps[q].y, nc: !!ps[q].noConnected}; }
  pinsAll[c.ref]=row;
  var a8=(await eda.sch_PrimitiveAttribute.getAll(c.id))||[];
  var nA=null, vA=null; for(var b=0;b<a8.length;b++){ if(String(a8[b].key)==='Name') nA=a8[b]; if(String(a8[b].key)==='Value') vA=a8[b]; }
  attrState[c.ref]={name:nA?String(nA.value):null, nameVisible:nA?nA.valueVisible:null, value:vA?String(vA.value):null, valueVisible:vA?vA.valueVisible:null};
}
var drc=await readDrc(); var lint=await readLint(); var nl=await readNetlist();
var texts=null; try{ var sn=await edaEsbuildExportName.snapshot(); texts=(sn.texts||[]).map(function(t){ return {text:String(t.text||''), box:t.box, owner:t.owner||null}; }); }catch(e){ texts={err:String(e&&e.message||e).slice(0,100)}; }
var png=await shot();
var pngExport=null;
try{ var ff=await eda.sch_ManufactureData.getPngFile('final.png',{width:2400}); if(ff){ var bb=await ff.arrayBuffer(); var bv=new Uint8Array(bb); var ssx=''; for(var zi=0; zi<bv.length; zi++) ssx+=String.fromCharCode(bv[zi]); pngExport={size:bv.length, b64:btoa(ssx), type:String(ff.type||''), name:String(ff.name||'')}; } }catch(e){ pngExport={err:String(e&&e.message||e).slice(0,160), size:0}; }
var segs=0; for(var i2=0;i2<ws.length;i2++) segs += Math.floor((ws[i2].line||[]).length/4);
var f = await stateFp(st, ws, labels);
var idn = await pageIdentity();
return {at:new Date().toISOString(), fp:f.fp, parts:st.parts, flags:st.flags, wires:ws, labels:labels, pins:pinsAll, attrs:attrState, drc:drc, lint:lint, netlist:nl, texts:texts, segs:segs, png:png, pngExport:pngExport, identity:idn, counts:{parts:st.parts.length, flags:st.flags.length, wires:ws.length, segs:segs, labels:labels.length}};
'''



def stage_label_stub(plan, stubs):
    """v3.24 (#1): add ONE short wire stub (30 long, with the net name) from a pin whose addNetLabel was
    silently not applied.  stubs = [{'net','x1','y1','x2','y2'}]; idempotent by caller (only missing labels)."""
    return prelude(plan) + '\nvar STUBS=' + J(stubs) + ';\n' + r"""
await openPage();
var created=[], fails=[];
for(var i=0;i<STUBS.length;i++){
  var s=STUBS[i]; var ok=false; var le='';
  for(var at=0; at<3 && !ok; at++){
    try{ var wr = s.net ? await eda.sch_PrimitiveWire.create([s.x1,s.y1,s.x2,s.y2], s.net) : await eda.sch_PrimitiveWire.create([s.x1,s.y1,s.x2,s.y2]); ok=true; }catch(e){ le=String(e&&e.message||e).slice(0,80); await sleep(200); }
  }
  if(ok) created.push(i); else fails.push({i:i, err:le});
  await sleep(40);
}
await sleep(80);
try{ await eda.sch_Document.save(); }catch(e){}
try{ await eda.sch_Document.waitForAllDocsConsistent(); }catch(e){}
await sleep(120);
return {at:new Date().toISOString(), created:created, fails:fails, n:STUBS.length};
"""
