"""Offline regression tests. No editor, cloud data or participant projects."""
from pathlib import Path
from tempfile import TemporaryDirectory
import copy
import unittest
import sys
import zipfile
from unittest.mock import patch

root=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(root),str(root/'lceda-pcb/scripts')]
from core import load, digest
from screen import regressions, plane_tap_issue
from native import records, serialize, check_blank
from project import extract, footprint_display, EX
from outline import insert
from router import compete
from summary import collect
from finish import legend
from cluster import synthesize
from reopen_check import compare, groups_match
from lib import composition, neat
import clean


class Revision(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.path=EX/'dsjr13-empty.epro2'
        with zipfile.ZipFile(cls.path) as z:cls.raw=z.read('DSJR13-TEST.epru')
        cls.policy=load(EX/'dsjr13-right.json')
        cls.board,cls.template,(_,cls.i,cls.j)=extract(cls.raw,cls.policy)
        r,s,f=[load(clean.SAMPLE/(name+'.json')) for name in ('dsjr13-revB','dsjr-inspect','dsjr-frame')]
        cls.plan,_=neat.best(composition.expand(r,s,f),r['globalNets'],2,0,r['railGroups'])

    def generic(self):
        b=copy.deepcopy(self.board)
        b.pop('powerCell')
        b['rotateRefs']=sorted(set(b['parts'])-set(b['fixed']))
        b['legend']={'height':.76,'gap':.18}
        b['quality']=dict(near=[['U1.10','C1.1',3],['U1.4','C3.1',3],['U1.1','C6.1',3],['U1.3','R2.2',3.5]])
        b['candidates'],_=synthesize(b,1)
        return b

    def test_prevent_boolean_tap(self):
        b=self.generic()
        b['rules']['planeTap']=True
        self.assertEqual(plane_tap_issue(b)[0],'BAD_PLANE_TAP')
        with patch('router.solve',side_effect=AssertionError('should fail early')):
            d,r=compete(b,4)
            self.assertIsNone(d)
            self.assertEqual(r[0]['stage'],'preflight')

    def test_no_lost_mark_or_gap(self):
        b=self.generic()
        b['minPadGap']=.25
        b['legend'].update(marks=[[1,1,.76,.13,'+']],avoid=[[0,0,1,1]])
        alt=copy.deepcopy(b)
        alt['legend'].update(marks=[],avoid=[])
        alt['minPadGap']=.18
        self.assertEqual({e[0] for e in regressions(b,alt)},
                         {'MARK_REMOVED_OR_CHANGED','LEGEND_AVOID_REMOVED','RULE_LOOSENED'})

    def test_route_alone_is_not_a_draft(self):
        from core import save
        with TemporaryDirectory() as td:
            p=Path(td)/'layout-01'/'pcb'/'evidence'
            p.mkdir(parents=True)
            save(p/'board.json',self.board)
            save(p/'trials.json',[dict(candidate=0,status='PASS',stage='route')])
            report=collect(Path(td))
            self.assertEqual(report['totals']['routePassed'],1)
            self.assertEqual(report['totals']['verifiedDraftFiles'],0)

    def test_input_pullup_keeps_both_nets(self):
        b=self.generic()
        ic=b['parts']['U1']['pads']
        pads=b['parts']['R3']['pads']
        rail=next(p for p in pads.values() if p['net']==ic['4']['net'])
        rail['net']=ic['10']['net']
        before=copy.deepcopy(b['parts'])
        c,report=synthesize(b,1)
        self.assertTrue(c,report)
        self.assertEqual(before,b['parts'])
        rail['net']=b['plane']
        with self.assertRaises(ValueError):synthesize(b,1)

    def test_retry_budget(self):
        b=self.generic()
        b['rules']['step']=.2
        before=digest(b)
        with patch('router.solve',side_effect=ValueError('NO_PORT U1.2 '+b['plane'])):
            _,rows=compete(b,1)
            self.assertEqual(len(rows),1)
            _,rows=compete(b,4)
            self.assertEqual([r['gridStep'] for r in rows[:2]],[.2,.1])
            self.assertTrue(rows[2]['innerPadNets'])
            self.assertLessEqual(len(rows),4)
        self.assertEqual(digest(b),before)

    def test_frontier_limit(self):
        b=self.generic()
        with patch('router.solve',side_effect=ValueError('NO_PATH '+b['plane']+' 24001 A to B')):
            _,r=compete(b,2)
        self.assertEqual(r[1]['searchFromPad'],[b['plane']])

    def test_tight_budget_stays_blocked(self):
        b=self.generic()
        b['quality']['maxLength']={b['plane']:.001}
        before=digest(b)
        d,r=compete(b,4)
        self.assertIsNone(d)
        self.assertEqual(digest(b),before)
        self.assertTrue(all(t['status']=='FAIL' for t in r))

    def test_never_move_explicit_label(self):
        b=self.generic()
        p={**b['fixed'],**b['candidates'][0]}
        b['legend']['positions']={'C3':p['C3'][:2]}
        with self.assertRaisesRegex(ValueError,'SILK_NO_ROOM C3'):
            legend(b,dict(placement=p,vias=[]))

    def test_outline_rejects_existing(self):
        with self.assertRaisesRegex(ValueError,'EXISTING_OUTLINE'):
            insert(self.raw,self.policy,.15)

    def test_missing_outline(self):
        rows=[(h,v) for h,v in records(self.template) if h['type']!='POLY']
        raw=self.raw[:self.i]+serialize(rows)+self.raw[self.j:]
        with self.assertRaisesRegex(ValueError,'MISSING_OUTLINE'):extract(raw,self.policy)
        new,body=insert(raw,self.policy,.15)
        self.assertEqual(body['layerId'],11)
        self.assertEqual(extract(new,self.policy)[0]['parts'],self.board['parts'])

    def test_residual_silk_rejected(self):
        rows=list(records(self.template))+[({'type':'STRING'},{'layerId':3})]
        with self.assertRaisesRegex(ValueError,'EXISTING_SILK'):check_blank(rows,self.board)

    def test_palette_only(self):
        head={'type':'PRIMITIVE','id':'["PRIMITIVE","DRC",0]'}
        rows=[({'type':'DOCHEAD'},dict(docType='FOOTPRINT',uuid='id')),
              (head,{'color':'#ff00ff'}),(head,{'color':'#ffffff','display':False}),
              ({'type':'PAD'},dict(color='x')),({'type':'DOCHEAD'},dict(docType='PCB',uuid='id2')),
              (head,{'color':'#ff00ff'})]
        fixed,changes=footprint_display(serialize(rows))
        self.assertEqual(len(changes),1)
        self.assertEqual(list(records(fixed))[2:],rows[2:])
        self.assertEqual(footprint_display(fixed),(fixed,[]))

    def test_pair_and_missing_wires(self):
        with TemporaryDirectory() as tmp:
            f=Path(tmp)/'second.epro2'
            for missing in (False,True):
                deck=[];page=False
                for h,v in records(self.raw):
                    if h['type']=='DOCHEAD':page=v['docType']=='SCH_PAGE'
                    if not (missing and page and h['type'] in ('WIRE','LINE')):deck.append((h,v))
                with zipfile.ZipFile(f,'w') as z:
                    z.writestr('project2.json','{}');z.writestr('a.epru',serialize(deck))
                result=compare(self.path,f,self.plan)
                self.assertEqual(result['release'],'BLOCKED')
                if missing:
                    self.assertIn('reopened:EMPTY_SCHEMATIC_WIRES',result['issues'])
                    self.assertGreater(result['reopened']['orphanNetAttrs'],0)
                else:self.assertEqual(result['status'],'FILE_PAIR_MATCH_ONLY',result['issues'])

    def test_copied_archive_is_not_a_reopen(self):
        r=compare(self.path,self.path,self.plan)
        self.assertIn('IDENTICAL_BYTES_NO_INDEPENDENT_EVIDENCE',r['issues'])

    def test_same_net_different_trees(self):
        p=dict(wires=[dict(net='X',pts=[0,0,1,0]),dict(net='X',pts=[2,0,3,0])],
               draft=dict(nets=[dict(net='X',indices=[0]),dict(net='X',indices=[1])]))
        rows=[('a','WIRE',{}),('b','WIRE',{})]
        for i,k in enumerate('ab'):
            rows.append((None,'ATTR',dict(parentId=k,key='NET',value='X')))
            rows.append((None,'LINE',dict(lineGroup=k,startX=i*2,endX=i*2+1,startY=0,endY=0)))
        self.assertTrue(groups_match(p,rows))
        rows[-1][2]['lineGroup']='a'
        self.assertFalse(groups_match(p,rows))


if __name__=='__main__':unittest.main(verbosity=2)
