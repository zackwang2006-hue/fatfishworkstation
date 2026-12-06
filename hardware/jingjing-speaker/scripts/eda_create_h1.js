// Create a new native working revision. H0 is retained unchanged.
if (!eda.sys_Environment.isHalfOfflineMode() && !eda.sys_Environment.isOfflineMode()) throw new Error('LOCAL_MODE_REQUIRED');
const uuid=await eda.dmt_Project.createProject('Jingjing-Speaker-H1','jingjing-speaker-h1',undefined,undefined,'H1 schematic implementation; NOT FABRICATION READY',undefined,'eprj3');
if(!uuid)throw new Error('CREATE_FAILED');
if(!await eda.dmt_Project.openProject(uuid))throw new Error('OPEN_FAILED');
const wait=ms=>new Promise(r=>setTimeout(r,ms));
await wait(5000);
const boards=await eda.dmt_Board.getAllBoardsInfo();
if(boards.length!==1)throw new Error('EXPECTED_EMPTY_PROJECT');
await eda.dmt_Board.modifyBoardName(boards[0].name,'MainPower');
await wait(1500);
const second=await eda.dmt_Board.createBoard();
await wait(1500);
await eda.dmt_Board.modifyBoardName(second,'AudioFrontEnd');
await wait(3000);
return {uuid,project:await eda.dmt_Project.getCurrentProjectInfo()};
