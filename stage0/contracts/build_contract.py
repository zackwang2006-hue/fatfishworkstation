"""Build the reviewable stage-zero contract. No production server is generated."""
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parent
def obj(properties,required=()):return {'type':'object','properties':properties,'required':list(required),'additionalProperties':False}
def ref(name):return {'$ref':'#/components/schemas/'+name}
string={'type':'string'}
uuid={'type':'string','format':'uuid'}
version={'type':'integer','minimum':0}
schema={
 'Error':obj({'code':{'type':'string','enum':['FORBIDDEN','NOT_FOUND','VALIDATION_ERROR','VERSION_CONFLICT','IDEMPOTENCY_CONFLICT','EXPIRED','ALREADY_RESOLVED','UNDO_EXPIRED','PROVIDER_UNAVAILABLE']},'message':string,'request_id':uuid},['code','message']),
 'Source':obj({'channel':{'enum':['windows','android','qq','agent','import']},'source_id':string,'evidence':string},['channel']),
 'Event':obj({'id':uuid,'version':version,'title':string,'date':{'type':'string','format':'date'},'time':{'type':['string','null'],'pattern':'^([01][0-9]|2[0-3]):[0-5][0-9]$'},'timezone':string,'kind':{'enum':['activity','registration_deadline','submission_deadline','task']},'completed':{'type':'boolean'},'source':ref('Source'),'reminder_minutes':{'type':'array','items':{'type':'integer','minimum':0}},'recurrence':{'type':['string','null']}},['id','version','title','date','timezone','kind','completed']),
 'Node':obj({'id':uuid,'version':version,'parent_id':{'type':['string','null']},'title':string,'description':string,'attention':{'type':'integer','minimum':0,'maximum':5},'attachment_ids':{'type':'array','items':uuid}},['id','version','title']),
 'Note':obj({'id':uuid,'version':version,'title':string,'document':{'type':'object','description':'Versioned rich-text tree; sanitizer required'},'document_schema':{'const':1}},['id','version','title','document','document_schema']),
 'Achievement':obj({'id':uuid,'version':version,'title':string,'date':{'type':['string','null']},'description':string,'kind':{'enum':['record','goal']},'unlocked':{'type':'boolean'},'event_ids':{'type':'array','items':uuid},'attachment_ids':{'type':'array','items':uuid}},['id','version','title','kind','unlocked']),
 'Account':obj({'id':uuid,'version':version,'name':string,'kind':{'enum':['bank','wechat_balance','alipay_balance','cash']},'owned_by_user':{'type':'boolean'}},['id','version','name','kind','owned_by_user']),
 'RawFlow':obj({'id':uuid,'batch_id':uuid,'source':ref('Source'),'account_id':uuid,'external_transaction_id':{'type':['string','null']},'amount_minor':{'type':'integer'},'currency':{'const':'CNY'},'occurred_at':{'type':'string','format':'date-time'},'page_or_row':string},['id','batch_id','source','amount_minor','currency']),
 'Transaction':obj({'id':uuid,'version':version,'title':string,'kind':{'enum':['expense','income','transfer','refund']},'amount_minor':{'type':'integer','minimum':0},'currency':{'const':'CNY'},'source_flow_ids':{'type':'array','items':uuid},'refund_of':{'type':['string','null']},'from_account_id':{'type':['string','null']},'to_account_id':{'type':['string','null']}},['id','version','title','kind','amount_minor','currency','source_flow_ids']),
 'Attachment':obj({'id':uuid,'name':string,'mime':string,'size_bytes':{'type':'integer','minimum':0},'sha256':{'type':'string','pattern':'^[a-f0-9]{64}$'},'status':{'enum':['pending','uploaded','verified','failed']}},['id','name','size_bytes','sha256','status']),
 'Memory':obj({'id':uuid,'version':version,'text':string,'source_message_ids':{'type':'array','items':uuid},'state':{'enum':['current','historical','suppressed']},'updated_at':{'type':'string','format':'date-time'}},['id','version','text','state','source_message_ids']),
 'Mutation':obj({'entity':{'enum':['events','nodes','notes','achievements','accounts','transactions','memories']},'entity_id':uuid,'base_version':version,'action':{'enum':['create','update','delete']},'payload':{'type':'object'}},['entity','entity_id','base_version','action','payload']),
 'ProposalRequest':obj({'request_id':uuid,'source':ref('Source'),'mutations':{'type':'array','minItems':1,'items':ref('Mutation')}},['request_id','source','mutations']),
 'Proposal':obj({'id':uuid,'status':{'enum':['pending','cancelled','expired','executing','completed','failed','partial']},'expires_at':{'type':'string','format':'date-time'},'preview':string,'mutations':{'type':'array','items':ref('Mutation')}},['id','status','expires_at','preview','mutations']),
 'Decision':obj({'command_id':uuid,'decision':{'enum':['confirm','cancel']},'proposal_version':version},['command_id','decision','proposal_version']),
 'CommandReceipt':obj({'command_id':uuid,'status':{'enum':['completed','failed','partial','undone']},'committed_at':{'type':'string','format':'date-time'},'undo_until':{'type':'string','format':'date-time'},'changed_ids':{'type':'array','items':uuid}},['command_id','status','changed_ids']),
 'SyncPush':obj({'device_id':uuid,'commands':{'type':'array','items':obj({'command_id':uuid,'mutation':ref('Mutation')},['command_id','mutation'])}},['device_id','commands']),
 'SyncResult':obj({'cursor':string,'changes':{'type':'array','items':{'type':'object'}},'conflicts':{'type':'array','items':{'type':'object'}},'has_more':{'type':'boolean'}},['cursor','changes','conflicts','has_more'])
}
schema['Proposal']['properties']['version']=version
schema['Proposal']['required'].append('version')
schema['CommandReceipt']['properties']['status']['enum'].append('cancelled')
paths={}
def route(url,method,operation,response,body=None):
 p={'operationId':operation,'responses':{'200':{'description':'Successful result','content':{'application/json':{'schema':response}}},'400':{'description':'Invalid input','content':{'application/json':{'schema':ref('Error')}}},'403':{'description':'Not authorized'},'409':{'description':'Version or idempotency conflict','content':{'application/json':{'schema':ref('Error')}}}}}
 if body:p['requestBody']={'required':True,'content':{'application/json':{'schema':body}}}
 import re
 params=[{'name':n,'in':'path','required':True,'schema':uuid} for n in re.findall(r'\{(\w+)\}',url)]
 if params:p['parameters']=params
 paths.setdefault(url,{})[method]=p
for entity,typ in [('events','Event'),('nodes','Node'),('notes','Note'),('achievements','Achievement'),('accounts','Account'),('transactions','Transaction'),('memories','Memory')]:
 route('/v1/'+entity,'get','list_'+entity,obj({'items':{'type':'array','items':ref(typ)},'next_cursor':{'type':['string','null']}},['items','next_cursor']))
 paths['/v1/'+entity]['get']['parameters']=[{'name':'cursor','in':'query','schema':string},{'name':'limit','in':'query','schema':{'type':'integer','minimum':1,'maximum':100,'default':50}}]
 route('/v1/'+entity+'/{id}','get','get_'+entity,ref(typ))
route('/v1/proposals','post','create_proposal',ref('Proposal'),ref('ProposalRequest'))
route('/v1/proposals/{id}/decision','post','decide_proposal',ref('CommandReceipt'),ref('Decision'))
route('/v1/commands/{id}/undo','post','undo_command',ref('CommandReceipt'),obj({'command_id':uuid},['command_id']))
route('/v1/sync/push','post','push_offline_commands',ref('SyncResult'),ref('SyncPush'))
route('/v1/sync/pull','get','pull_changes',ref('SyncResult'))
paths['/v1/sync/pull']['get']['parameters']=[{'name':'cursor','in':'query','required':True,'schema':string}]
route('/v1/attachments','post','prepare_attachment',ref('Attachment'),obj({'name':string,'mime':string,'size_bytes':{'type':'integer'},'sha256':string},['name','mime','size_bytes','sha256']))
route('/v1/imports','post','prepare_import',ref('Proposal'),obj({'attachment_id':uuid,'source':{'enum':['wechat','alipay','boc','cmb','jxrcb']}},['attachment_id','source']))
doc={'openapi':'3.1.0','info':{'title':'鲸鲸工作台核心业务接口草案','version':'0.0.1','description':'Stage-zero contract proposal. Not a deployed API. Auth/session, provider and QQ wire protocols require separate adapters. Payloads must be validated against their entity schema.'},'servers':[{'url':'https://api.example.invalid'}],'security':[{'bearerAuth':[]}],'paths':paths,'components':{'securitySchemes':{'bearerAuth':{'type':'http','scheme':'bearer'}},'schemas':schema}}
(ROOT/'openapi.json').write_text(json.dumps(doc,ensure_ascii=False,indent=2),encoding='utf8')
print(f'Wrote {len(paths)} paths and {len(schema)} schemas')
