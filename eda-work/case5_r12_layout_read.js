const project=await eda.dmt_Project.getCurrentProjectInfo();
if(!project||project.uuid!=='5da3c7180c2b4eb09df36a0045f82e65')throw new Error('Unexpected project');
const tabId=await eda.dmt_EditorControl.openDocument('1643c4caa4ecc645');
await eda.dmt_EditorControl.waitForDocumentReady(tabId,30000);
const parts=(await eda.sch_PrimitiveComponent.getAll())||[];
const wires=(await eda.sch_PrimitiveWire.getAll())||[];
return {parts:parts.filter(p=>p.designator).map(p=>({designator:p.designator,primitiveId:p.primitiveId,x:p.x,y:p.y})),usbWires:wires.filter(w=>{const a=w.line||[];for(let i=0;i<a.length;i+=2)if(a[i]>=750&&a[i]<=1120&&a[i+1]>=170&&a[i+1]<=330)return true;return false;}),flags:parts.filter(p=>p.componentType==='netflag'&&p.x>=750&&p.x<=1120&&p.y>=170&&p.y<=330).map(p=>({primitiveId:p.primitiveId,net:p.net,x:p.x,y:p.y}))};
