const out={};
out.project=await eda.dmt_Project.getCurrentProjectInfo();
out.boards=await eda.dmt_Board.getAllBoardsInfo();
out.pcbs=await eda.dmt_Pcb.getAllPcbsInfo();
let current=null;
try{current=await eda.dmt_Pcb.getCurrentPcbInfo();}catch(e){current={error:String(e)};}
out.currentPcb=current;
if(current&&current.uuid){
 const tab=await eda.dmt_EditorControl.openDocument(current.uuid);
 await eda.dmt_EditorControl.waitForDocumentReady(tab||current.uuid,60000);
 out.pcb={tab,current:await eda.dmt_Pcb.getCurrentPcbInfo(),origin:await eda.pcb_Document.getCanvasOrigin(),stackup:await eda.pcb_Layer.getStackup(),layers:await eda.pcb_Layer.getAllLayers(),components:await eda.pcb_PrimitiveComponent.getAll(),polylines:await eda.pcb_PrimitivePolyline.getAll(),lines:await eda.pcb_PrimitiveLine.getAll(),pads:await eda.pcb_PrimitivePad.getAll(),vias:await eda.pcb_PrimitiveVia.getAll(),strings:await eda.pcb_PrimitiveString.getAll()};
 out.drc=await eda.pcb_Drc.check();
}
return out;
