from pathlib import Path
import urllib.request,re,json,hashlib,datetime,html
import pymupdf as fitz
ROOT=Path(__file__).resolve().parent
SOURCES=[
 ('tps25947-datasheet','https://www.ti.com/lit/ds/symlink/tps25947.pdf','Texas Instruments'),
 ('type-c-31-m-12','https://www.lcsc.com/datasheet/C165948.pdf','HRO; LCSC mirror'),
 ('idc-c9039','https://www.lcsc.com/datasheet/C9039.pdf','BOOMELE; LCSC mirror'),
 ('mmbt3904-c20526','https://www.lcsc.com/datasheet/C20526.pdf','JSCJ; LCSC mirror'),
 ('speaker-40mm-c50387224','https://atta.szlcsc.com/upload/public/pdf/source/20250826/BB70CACD412CAC152322E5AE610C206F.pdf','XHXDZ; LCSC mirror'),
 ('ss12d07vg3-c2939725','https://datasheet.lcsc.com/datasheet/pdf/e1dc87d242f9d032d2d07babb6bb3963.pdf?productCode=C2939725','HRO; LCSC mirror'),
 ('usblc6-2','https://www.lcsc.com/datasheet/C7519.pdf','STMicroelectronics; LCSC mirror after manufacturer URL failed'),
 ('pesd5v0s1ba','https://www.lcsc.com/datasheet/C19224.pdf','Nexperia; LCSC mirror after manufacturer URL failed'),
 ('jst-ph','https://www.lcsc.com/datasheet/C131337.pdf','JST; LCSC mirror after manufacturer TLS error'),
 ('sm6t','https://www.lcsc.com/datasheet/C84316.pdf','STMicroelectronics; LCSC mirror after manufacturer HTTP 567'),
 ('tactile-c318884','https://www.lcsc.com/datasheet/C318884.pdf','XKB; LCSC mirror'),
 ('usb-vertical-c49261571','https://www.lcsc.com/datasheet/C49261571.pdf','hanxia; LCSC mirror'),
 ('idc-c9144','https://atta.szlcsc.com/upload/public/pdf/source/20250103/91F410755EE890F5F322646B3C21BFAE.pdf','BOOMELE; LCSC mirror'),
 ('bead-blm21pg121sn1d','https://www.lcsc.com/datasheet/C79382.pdf','Murata; LCSC mirror'),
 ('led-kt0805y','https://www.lcsc.com/datasheet/C2296.pdf','KENTO; LCSC mirror'),
 ('uniroyal-0603-resistors','https://www.lcsc.com/datasheet/C21189.pdf','UNI-ROYAL; LCSC mirror'),
]
def get(url):
    with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0'}),timeout=25) as r:return r.read(),r.url
old_path=ROOT/'h1-source-manifest.json'
previous={x['id']:x for x in json.loads(old_path.read_text(encoding='utf-8')).get('sources',[])} if old_path.exists() else {}
records=[]
for sid,url,author in SOURCES:
    rec={'id':sid,'url':url,'author':author,'checked_at_utc':datetime.datetime.now(datetime.timezone.utc).isoformat()}
    if sid in previous:
        if previous[sid]['status']=='failed':rec['prior_attempts']=[previous[sid]]
        elif previous[sid].get('prior_attempts'):rec['prior_attempts']=previous[sid]['prior_attempts']
    try:
        path=ROOT/'pdf'/f'{sid}.pdf'
        if path.exists():data=path.read_bytes();resolved=url
        else:
            data,resolved=get(url)
            if not data.startswith(b'%PDF'):
                content=html.unescape(data.decode('utf-8',errors='replace')).replace('\\/','/')
                urls=re.findall(r'https://datasheet\.lcsc\.com/[^\s"<>]+\.pdf(?:\?[^\s"<>]*)?',content)
                if not urls:
                    (ROOT/'extracted'/f'{sid}-viewer.html').write_text(content,encoding='utf-8')
                    raise ValueError('HTML viewer, no direct PDF found; retained viewer for inspection')
                data,resolved=get(urls[0].split('\\')[0])
            if not data.startswith(b'%PDF'):raise ValueError('Not PDF')
            path.write_bytes(data)
        doc=fitz.open(stream=data,filetype='pdf')
        (ROOT/'extracted'/f'{sid}.txt').write_text('\n\n'.join(f'=== PDF page {i+1} ===\n'+p.get_text(sort=True) for i,p in enumerate(doc)),encoding='utf-8')
        rec.update(status='downloaded_and_parsed',resolved_url=resolved,path=str(path.relative_to(ROOT)),sha256=hashlib.sha256(data).hexdigest(),bytes=len(data),pages=len(doc))
        doc.close()
    except Exception as e:rec.update(status='failed',error=str(e))
    records.append(rec);print(sid,rec['status'],rec.get('pages'),rec.get('error',''))
(ROOT/'h1-source-manifest.json').write_text(json.dumps({'stage':'H0-B/H1','sources':records},ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
