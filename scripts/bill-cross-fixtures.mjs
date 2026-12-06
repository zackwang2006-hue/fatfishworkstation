/** Synthetic complete account/entry payloads for native 0.5 exchange. */
import {billAccountPayload,billEntryPayload} from '../foundation/contracts/bill.mjs';
export function accountPayload(index=0){return billAccountPayload(`跨端测试账户 ${index}`,{institution:'cash',kind:'cash',description:'独立合成数据，不包含真实流水'});}
export function originPayload(accountId){return billEntryPayload('可关联的原始消费',{date:'2026-11-30',amount_minor:50000,account_id:accountId,category:'学习',description:'跨月退款来源'});}
export function billCrossPayload(index,accounts,originId){
  if(index%4<2)return billAccountPayload(`账户同步 ${index+1}`,{institution:index%8<4?'cash':'other',kind:index%8<4?'cash':'other',description:`第 ${index+1} 轮\n<script>文字而非代码</script> & English 🐋`});
  const kind=['expense','income','fee','transfer','refund'][Math.floor(index/4)];
  return billEntryPayload(`账目同步 ${index+1}`,{kind,date:`2026-12-${String(index+1).padStart(2,'0')}`,amount_minor:129+index*37,account_id:accounts[index%2],counter_account_id:kind==='transfer'?accounts[1-index%2]:null,related_entry_id:kind==='refund'?originId:null,category:`测试分类 ${index+1}`,description:`第 ${index+1} 轮原生账目\n精确到分，用户决定分类 🐋`});
}
