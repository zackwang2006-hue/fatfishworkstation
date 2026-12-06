import http.client,ssl,socket,json,time,uuid
from pathlib import Path
HOST='106.52.92.29:8443'
invite=Path('/etc/jingjing-demo/invite.txt').read_text().strip()
def request(path,body=None,cookie=None,inv=None):
 c=http.client.HTTPConnection('106.52.92.29',8443,timeout=12)
 c.sock=ssl.create_default_context().wrap_socket(socket.create_connection(('127.0.0.1',8443),timeout=12),server_hostname='106.52.92.29')
 h={'Host':HOST,'Origin':'https://'+HOST,'Content-Type':'application/json'}
 if cookie:h['Cookie']=cookie
 if inv:h['X-Demo-Invite']=inv
 c.request('POST' if body is not None else 'GET',path,json.dumps(body).encode() if body is not None else None,h)
 r=c.getresponse();status=r.status;cookie=r.getheader('Set-Cookie');data=json.loads(r.read());c.close();return status,data,cookie
report={'scope':'server-local trusted TLS on deployed instance, not external reachability','checks':{}}
try:
 assert request('/health/ready')[0]==200
 assert request('/session',{})[0]==403
 status,_,cookie=request('/session',{},inv=invite);assert status==200 and 'Secure' in cookie;cookie=cookie.split(';')[0]
 prompt='这是部署验收的虚构活动，请创建日程草案：标题为服务器部署验收，北京时间2026年12月12日14点到16点，报名截止12月10日18点，地点线上。不设提醒，等用户确认。'
 assert request('/send',{'text':prompt,'request_id':str(uuid.uuid4())},cookie)[0]==200
 deadline=time.time()+195
 while time.time()<deadline:
  state=request('/state',cookie=cookie)[1]
  if all(r['status'] not in ['running','queued'] for r in state['runs']):break
  time.sleep(1)
 assert all(r['status']=='completed' for r in state['runs']),[(r['status'],r.get('error')) for r in state['runs']]
 assert not state['records'];p=next(p for p in state['proposals'] if p['status']=='pending')
 assert p['plan']['mutations'][0]['payload']['event']['checkpoints']
 decision={'id':p['id'],'version':p['version'],'hash':p['review_hash'],'request_id':str(uuid.uuid4()),'decision':'confirm'}
 first=request('/decision',decision,cookie);assert first[0]==200 and first[1]['result']['status']=='completed'
 assert request('/decision',decision,cookie)[1]==first[1]
 state=request('/state',cookie=cookie)[1];assert len(state['records'])==1
 report['checks']={'trusted_tls':True,'invite_required':True,'real_model':True,'no_write_before_confirmation':True,'confirmation_and_replay':True}
 report['passed']=True
except Exception as e:report.update(passed=False,error=str(e))
Path('/var/lib/jingjing-demo/deployment-verification.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
print(json.dumps(report,ensure_ascii=False))
if not report['passed']:raise SystemExit(1)
