"""Specific authorized host deployment. Never edits existing project configuration."""
from pathlib import Path
import hashlib,json,os,pwd,secrets,shutil,subprocess,urllib.request,zipfile

STAGE=Path('/home/ubuntu/jingjing-deploy-20261207')
ROOT=Path('/opt/jingjing-demo')
assert not ROOT.exists(), 'Existing demo installation: stop and inspect'
assert not Path('/etc/systemd/system/jingjing-demo.service').exists()
for user in ['jingjing-demo','jingjing-demo-https']:
    try: pwd.getpwnam(user)
    except KeyError: subprocess.run(['useradd','--system','--no-create-home','--shell','/usr/sbin/nologin',user],check=True)
appuser=pwd.getpwnam('jingjing-demo');tlsuser=pwd.getpwnam('jingjing-demo-https')
def write(path,text,mode=0o644,owner=None):
    p=Path(path);p.parent.mkdir(parents=True,exist_ok=True);p.write_text(text,encoding='utf-8');p.chmod(mode)
    if owner:os.chown(p,owner.pw_uid,owner.pw_gid)
def owned_dir(path,user,mode=0o700):
    p=Path(path);p.mkdir(parents=True,exist_ok=True);p.chmod(mode);os.chown(p,user.pw_uid,user.pw_gid);return p

ROOT.mkdir(mode=0o755);release=ROOT/'releases/0.8.0-alpha.5';release.mkdir(parents=True)
artifact=STAGE/'jingjing-server-0.8.0-alpha.5.zip'
assert hashlib.sha256(artifact.read_bytes()).hexdigest()=='a8470dce31f13a8fd9ffa00bd428c705853bb0fb41fc3022491e778b15855357'
with zipfile.ZipFile(artifact) as z:
    manifest=json.loads(z.read('SHA256SUMS.json'))
    assert set(z.namelist())==set(manifest)|{'SHA256SUMS.json'}
    for name,digest in manifest.items():
        assert not Path(name).is_absolute() and '..' not in Path(name).parts
        assert hashlib.sha256(z.read(name)).hexdigest()==digest
    z.extractall(release)
(ROOT/'current').symlink_to(release)
runtime=ROOT/'runtime';runtime.mkdir()
archive=STAGE/'node-v24.23.0-linux-x64.tar.xz'
with urllib.request.urlopen('https://nodejs.org/dist/v24.23.0/node-v24.23.0-linux-x64.tar.xz',timeout=45) as response,archive.open('wb') as target:shutil.copyfileobj(response,target)
assert hashlib.sha256(archive.read_bytes()).hexdigest()=='2fc22187ff0f84142061112bb34fa8e1f5161172f0735b8aa98ba45917fa2369'
subprocess.run(['tar','-xJf',str(archive),'-C',str(runtime)],check=True)
shutil.copy2('/opt/scheduleline/https/caddy',runtime/'caddy')
config=owned_dir('/etc/jingjing-demo',appuser,0o750)
owned_dir('/var/lib/jingjing-demo',appuser)
owned_dir('/var/lib/jingjing-demo-https',tlsuser)
owned_dir('/etc/jingjing-demo-tls',tlsuser)
key=(STAGE/'deepseek-key.txt').read_text().strip();assert key.startswith('sk-') and not any(c.isspace() for c in key)
write(config/'deepseek-key.txt',key,0o600,appuser)
provider={'version':1,'providers':[{'id':'deepseek-main','name':'鲸鲸 DeepSeek Flash','kind':'openai_chat','base_url':'https://api.deepseek.com/v1','model':'deepseek-flash','api_key_file':str(config/'deepseek-key.txt'),'timeout_ms':120000,'include_usage':True,'max_completion_tokens':4096}]}
write(config/'providers.local.json',json.dumps(provider,ensure_ascii=False),0o600,appuser)
invite=secrets.token_urlsafe(24)
write(config/'demo.env',f'JINGJING_DEMO_DATA=/var/lib/jingjing-demo\nJINGJING_DEMO_PORT=4280\nJINGJING_DEMO_ORIGIN=https://106.52.92.29:8443\nJINGJING_DEMO_INVITE={invite}\nJINGJING_PROVIDERS_FILE=/etc/jingjing-demo/providers.local.json\nNODE_OPTIONS=--max-old-space-size=256\n',0o600)
write(config/'invite.txt',invite+'\n',0o600)
sync=r'''from pathlib import Path
import hashlib,os,pwd,shutil,subprocess
source=Path('/var/lib/private/scheduleline-https/data/caddy/certificates/acme-v02.api.letsencrypt.org-directory/106.52.92.29')
cert=(source/'106.52.92.29.crt').read_bytes();key=(source/'106.52.92.29.key').read_bytes()
digest=hashlib.sha256(cert+key).hexdigest()
root=Path('/etc/jingjing-demo-tls');current=root/'current'
if current.is_symlink() and Path(os.readlink(current)).name==digest:raise SystemExit(0)
dest=root/digest;dest.mkdir(mode=0o700,exist_ok=True);user=pwd.getpwnam('jingjing-demo-https');os.chown(dest,user.pw_uid,user.pw_gid)
for name,data in [('server.crt',cert),('server.key',key)]:
 p=dest/name;p.write_bytes(data);p.chmod(0o600);os.chown(p,user.pw_uid,user.pw_gid)
subprocess.run(['openssl','x509','-in',str(dest/'server.crt'),'-noout','-checkend','3600'],check=True,stdout=subprocess.DEVNULL)
certpub=subprocess.check_output(['openssl','x509','-in',str(dest/'server.crt'),'-pubkey','-noout'])
keypub=subprocess.check_output(['openssl','pkey','-in',str(dest/'server.key'),'-pubout'])
assert certpub==keypub,'Certificate/key mismatch'
temp=root/'next';temp.symlink_to(dest);temp.replace(current)
if subprocess.run(['systemctl','is-active','--quiet','jingjing-demo-https.service']).returncode==0:
 subprocess.run(['/opt/jingjing-demo/runtime/caddy','reload','--config','/etc/jingjing-demo/Caddyfile','--adapter','caddyfile','--address','unix//run/jingjing-demo-https/admin.sock','--force'],check=True)
'''
write(ROOT/'sync-certificate.py',sync)
subprocess.run(['python3',str(ROOT/'sync-certificate.py')],check=True)
write(config/'Caddyfile','''{
 admin unix//run/jingjing-demo-https/admin.sock
 auto_https off
 default_sni 106.52.92.29
 servers {
  protocols h1 h2
 }
}
https://106.52.92.29:8443 {
 tls /etc/jingjing-demo-tls/current/server.crt /etc/jingjing-demo-tls/current/server.key
 request_body {
  max_size 20KB
 }
 reverse_proxy 127.0.0.1:4280
}
''')
# TLS service needs only this one non-secret configuration file, not app keys.
# Put its config in its own directory, avoiding access to the app's secret directory.
shutil.copy2(config/'Caddyfile','/etc/jingjing-demo-tls/Caddyfile')
os.chown('/etc/jingjing-demo-tls/Caddyfile',tlsuser.pw_uid,tlsuser.pw_gid)
# Root sync command uses the app config copy; both are identical and owned by this deployment.
unit=(release/'apps/web-demo/jingjing-demo.service').read_text().replace('/usr/bin/node','/opt/jingjing-demo/runtime/node-v24.23.0-linux-x64/bin/node')
unit=unit.replace('/opt/jingjing-demo/current/apps/web-demo/server.mjs','/opt/jingjing-demo/releases/0.8.0-alpha.5/apps/web-demo/server.mjs')
unit=unit.replace('UMask=0077','MemoryMax=512M\nCPUQuota=75%\nUMask=0077')
write('/etc/systemd/system/jingjing-demo.service',unit)
write('/etc/systemd/system/jingjing-demo-https.service','''[Unit]
Description=Isolated Jingjing HTTPS on 8443
After=network-online.target jingjing-demo.service
[Service]
User=jingjing-demo-https
Group=jingjing-demo-https
RuntimeDirectory=jingjing-demo-https
RuntimeDirectoryMode=0700
WorkingDirectory=/var/lib/jingjing-demo-https
Environment=XDG_DATA_HOME=/var/lib/jingjing-demo-https/data
Environment=XDG_CONFIG_HOME=/var/lib/jingjing-demo-https/config
ExecStart=/opt/jingjing-demo/runtime/caddy run --config /etc/jingjing-demo-tls/Caddyfile --adapter caddyfile
Restart=on-failure
MemoryMax=192M
CPUQuota=25%
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=strict
ReadWritePaths=/var/lib/jingjing-demo-https /run/jingjing-demo-https
[Install]
WantedBy=multi-user.target
''')
write('/etc/systemd/system/jingjing-demo-cert-sync.service','''[Unit]
Description=Copy renewed IP certificate into Jingjing-only TLS directory
[Service]
Type=oneshot
ExecStart=/usr/bin/python3 /opt/jingjing-demo/sync-certificate.py
''')
write('/etc/systemd/system/jingjing-demo-cert-sync.timer','''[Unit]
Description=Check Jingjing IP certificate renewal
[Timer]
OnBootSec=5min
OnUnitActiveSec=1h
Persistent=true
[Install]
WantedBy=timers.target
''')
subprocess.run([str(runtime/'caddy'),'validate','--config','/etc/jingjing-demo-tls/Caddyfile','--adapter','caddyfile'],check=True)
subprocess.run(['systemctl','daemon-reload'],check=True)
subprocess.run(['systemctl','enable','--now','jingjing-demo.service','jingjing-demo-https.service','jingjing-demo-cert-sync.timer'],check=True)
# Remove only the known uploaded secret after installing it; not user desktop key.
(STAGE/'deepseek-key.txt').unlink()
print(json.dumps({'deployed':True,'origin':'https://106.52.92.29:8443','existing_projects_modified':False,'credentials_printed':False}))
