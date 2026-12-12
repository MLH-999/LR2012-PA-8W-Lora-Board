const projectId = '5da3c7180c2b4eb09df36a0045f82e65';
const designators = ['U1','U2','U3','Q1','Q2','Q3','L1','LED1','R17','H1',
  ...Array.from({length:11},(_,i)=>'C'+(i+1)),
  ...Array.from({length:19},(_,i)=>'R'+(i+1))];
const out = {};
for (const designator of designators) {
  const result = await eda.sch_SourcePrimitiveComponent.get({projectId, schematicName:'Schematic1', pageName:'P1', designator});
  out[designator] = result && result.value ? result.value : result;
}
return out;
