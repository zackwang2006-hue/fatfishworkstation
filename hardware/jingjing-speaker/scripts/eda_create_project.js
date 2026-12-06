if (!eda.sys_Environment.isHalfOfflineMode() && !eda.sys_Environment.isOfflineMode()) {
  throw new Error('LOCAL_MODE_REQUIRED');
}
const uuid = await eda.dmt_Project.createProject(
  'Jingjing-Speaker-H0', 'jingjing-speaker-h0', undefined, undefined,
  'H0 engineering baseline; NOT FABRICATION READY; Q-version character speaker',
  undefined, 'eprj3'
);
if (!uuid) throw new Error('PROJECT_CREATE_FAILED');
const opened = await eda.dmt_Project.openProject(uuid);
if (!opened) throw new Error('PROJECT_OPEN_FAILED');
await new Promise(resolve => setTimeout(resolve, 5000));
return {uuid,opened,project:await eda.dmt_Project.getCurrentProjectInfo()};
