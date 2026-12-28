"""Add one reviewed rounded rectangle only to an otherwise empty PCB in a new EPRO2."""
import argparse
from pathlib import Path
import sys
import zipfile
from core import board_area, check, digest, load, save
from native import mil, outline_path, records, serialize, verify_file
from pcb import start
from project import extract

sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from archive_check import verify


def insert(data, policy, width):
    b, template, (uid,i,j) = extract(data,policy,preparing_outline=True)
    board_area(b)
    check(0 < width <= .25,'UNSUPPORTED_OUTLINE_STROKE_MM')
    rows = list(records(template))
    layers = [v for h,v in rows if h['type']=='LAYER' and v.get('layerId')==11]
    check(len(layers)==1 and layers[0]['layerType']=='OUTLINE' and layers[0]['use']
          and not layers[0].get('locked'),'OUTLINE_LAYER_UNAVAILABLE')
    check(not any(h['type']=='POLY' or (h['type']!='LAYER' and v and v.get('layerId')==11)
                  for h,v in rows),'EXISTING_OUTLINE_OR_POLY')
    body=dict(partitionId='',groupId=0,netName='',layerId=11,width=mil(width),
              path=outline_path(b),locked=False,zIndex=-1,specialColor=None,polyType='NORMAL')
    header=dict(type='POLY',ticket=max(h['ticket'] for h,v in rows)+1,id=digest([uid,body])[:16])
    check(all(h.get('id')!=header['id'] for h,v in rows),'OUTLINE_ID_CONFLICT')
    # Same PCB-only default fields as project.extract (preferenceConfig/display).
    # Keep other documents byte-for-byte and move the PCB ticket past its new item.
    rows[0][0]['ticket']=header['ticket']+1
    combined=data[:i]+serialize(rows+[(header,body)])+data[j:]
    after=extract(combined,policy)[0]
    check({k:v for k,v in b.items() if k!='templateHash'}==
          {k:v for k,v in after.items() if k!='templateHash'},'BOARD_CHANGED')
    return combined,body


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('input','plan','policy','out'):p.add_argument('--'+k,type=Path,required=True)
    p.add_argument('--stroke-mm',type=float,required=True)
    a=p.parse_args()
    plan=load(a.plan)
    before=verify(a.input,plan)
    out=start(a.out)
    with zipfile.ZipFile(a.input) as src:
        key=next(n for n in src.namelist() if n.lower().endswith('.epru'))
        combined,outline=insert(src.read(key),load(a.policy),a.stroke_mm)
        doc=out/'combined.epru'
        doc.write_bytes(combined)
        result=verify_file(doc)
        save(out/'format.json',result)
        check(result['status']=='PASS','CHECK_FORMAT_JSON')
        pending=out/'pending.zip'
        with zipfile.ZipFile(pending,'x',compression=zipfile.ZIP_DEFLATED) as z:
            for name in src.namelist():z.writestr(name,combined if name==key else src.read(name))
    after=verify(pending,plan)
    check(all(before[k]==after[k] for k in before if k!='sha256'),'ARCHIVE_DIFF')
    pending.rename(out/'with-outline.epro2')
    save(out/'outline.json',dict(before=before,after=after,added=outline,
         pcbDefaultsIfMissing={'PREFERENCE.preferenceConfig':{},'PRIMITIVE.display':True},release='BLOCKED'))
    print('OFFLINE_COPY_ONLY with-outline.epro2. Review dimensions and screen the new copy. Release BLOCKED.')


if __name__=='__main__':
    try:main()
    except Exception as e:
        print('BLOCKED',str(e)[:300])
        sys.exit(2)
