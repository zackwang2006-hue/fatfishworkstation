const project=await eda.dmt_Project.getCurrentProjectInfo();
if(project?.friendlyName!=='Jingjing-Speaker-H1')throw new Error('WRONG_PROJECT');
const codes=['C25804','C25803','C21190','C21189','C23162','C23345','C22775','C4190','C14663','C15849','C19702','C15850','C57112','C1623','C3662807','C112137'];
const out=[];
for(const code of codes){
 const found=await eda.lib_Device.search(code,undefined,undefined,undefined,5,1);
 const d=found.find(x=>x.supplierId===code);
 out.push({code,found:!!d,device:d||null});
}
return out;
