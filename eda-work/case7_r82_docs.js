const docs = await eda.sch_Document.getAll('5da3c7180c2b4eb09df36a0045f82e65','SCH_Handheld_Mainboard');
return (docs||[]).map(d=>({name:d.name, uuid:d.uuid, url:d.url}));
