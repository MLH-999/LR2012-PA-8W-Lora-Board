"""Contract tests for generated code. No session or real editor."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'canonical'))
from lib import jsgen, composition, neat
import clean


class Canvas(unittest.TestCase):
    def test_refuse_other_modes(self):
        with self.assertRaisesRegex(ValueError,'CANVAS_REQUIRES_TREE_PLAN'):
            jsgen.stage_atom_write({}, {}, [], True)

    @unittest.skipUnless(shutil.which('node'),'node is needed for JS contract')
    def test_canvas_tree_roundtrip(self):
        r,s,f=[clean.read(clean.SAMPLE/(name+'.json')) for name in ('recipe','inspect','frame')]
        p,_=neat.best(composition.expand(r,s,f),r['globalNets'],3,0,r['railGroups'])
        js=jsgen.stage_atom_write(p,{},[dict(t='w',i=i) for i in range(len(p['wires']))],True)
        source='const p='+json.dumps(p)+';\nasync function run(){'+js+'}\n'+r"""
const assert=require('node:assert/strict');
let wires=[],attrs=[],mode='';
const eda={
  dmt_Project:{getCurrentProjectInfo:()=>({uuid:p.projectUuid})},
  dmt_Schematic:{getCurrentSchematicPageInfo:()=>({uuid:p.pageUuid,name:p.pageName,parentSchematicUuid:'s'}),
                 getSchematicInfo:()=>({name:p.schematicName})},
  dmt_EditorControl:{getDocumentReadyState:()=>'ready'},
  sch_PrimitiveComponent:{getAll:()=>[]},
  sch_PrimitiveAttribute:{getAll:()=>attrs,modify:(id,a)=>Object.assign(attrs[id],a)},
  sch_PrimitiveWire:{getAll:()=>wires, create:(paths,net)=>{
    assert.ok(paths.length && paths.every(x=>Array.isArray(x) && x.length>=4));
    let id='w'+wires.length;
    const w={getState_PrimitiveId:()=>id,getState_Net:()=>net,getState_Line:()=>paths};
    if(mode!=='lost')wires.push(w);
    attrs.push({parentPrimitiveId:id,primitiveId:attrs.length,key:'Name',value:net});
    if(mode==='duplicate')attrs.push({...attrs.at(-1)});
    return w;
  }},
  sch_Document:{save:()=>true,waitForAllDocsConsistent:()=>({ok:true})}
};
(async()=>{
  let a=await run();
  assert.deepEqual(a.fails,[]);
  assert.equal(wires.length,p.draft.nets.length);
  assert.equal(a.created.length,p.wires.length);
  assert.ok(attrs.every(x=>x.valueVisible && Number.isFinite(x.x)));
  assert.equal((await run()).created.length,0);
  wires[0].getState_Net=()=>'WRONG';
  await assert.rejects(run(),/TREE_GROUP_OR_NET_MISMATCH/);
  wires=[];attrs=[];mode='duplicate';
  await assert.rejects(run(),/TREE_NAME_COUNT/);
  wires=[];attrs=[];mode='lost';
  await assert.rejects(run(),/CANVAS_WRITE_OR_MERGE|CANVAS_READBACK_DIFF/);
})().catch(e=>{console.error(e);process.exitCode=1});
"""
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/'check.cjs'
            path.write_text(source,encoding='utf8')
            r=subprocess.run(['node',str(path)],capture_output=True,timeout=30)
            self.assertEqual(r.returncode,0,r.stderr[:700])


if __name__=='__main__':unittest.main(verbosity=2)
