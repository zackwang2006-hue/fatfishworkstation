const p = await eda.dmt_Project.getCurrentProjectInfo();
return {
  client: eda.sys_Environment.isClient(),
  halfOffline: eda.sys_Environment.isHalfOfflineMode(),
  version: eda.sys_Environment.getEditorCurrentVersion(),
  projectPaths: await eda.sys_FileSystem.getProjectsPaths(),
  currentProject: p ? {uuid:p.uuid,name:p.name,friendlyName:p.friendlyName,data:p.data} : null
};
