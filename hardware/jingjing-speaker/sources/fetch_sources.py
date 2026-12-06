"""Fetch public manufacturer-authored references; no GUI or package installation."""
from pathlib import Path
import hashlib, json, urllib.request, datetime
import pymupdf as fitz

ROOT = Path(__file__).resolve().parent
SOURCES = [
    ('korvo-2-v3.1.2-schematic', 'https://dl.espressif.com/dl/schematics/SCH_ESP32-S3-Korvo-2_V3.1.2_20240116.pdf', 'Espressif', 'manufacturer', '3.1.2 / 2024-01-16'),
    ('esp32-s3-wroom-1-datasheet', 'https://documentation.espressif.com/esp32-s3-wroom-1_wroom-1u_datasheet_en.pdf', 'Espressif', 'manufacturer', 'downloaded revision; inspect PDF'),
    ('es7210-rev22-datasheet', 'https://files.waveshare.com/wiki/common/ES7210-datasheet.pdf', 'Everest Semiconductor', 'manufacturer-authored document hosted by Waveshare', '22.0 / May 2023'),
    ('es7210-rev21-registers', 'https://files.waveshare.com/wiki/common/ES7210_DS.pdf', 'Everest Semiconductor', 'manufacturer-authored document hosted by Waveshare', '21.0 / January 2023'),
    ('es8311-rev10-datasheet', 'https://files.waveshare.com/wiki/common/ES8311.DS.pdf', 'Everest Semiconductor', 'manufacturer-authored document hosted by Waveshare', '10.0 / January 2021'),
    ('ns4150b-datasheet', 'https://datasheet.lcsc.com/datasheet/pdf/75c9de26d1ce6a24e56ace3c6df586e7.pdf?productCode=C189961', 'Nsiway', 'manufacturer-authored document hosted by LCSC', 'inspect downloaded PDF'),
    ('zts6216-datasheet', 'https://atta.szlcsc.com/upload/public/pdf/source/20200316/C481302_3CBECE2A7DED4DFD53CEA082844189F4.pdf', 'ZillTek', 'manufacturer-authored document hosted by LCSC', 'DS-1.4'),
    ('tlv62569-datasheet', 'https://www.ti.com/lit/ds/symlink/tlv62569.pdf', 'Texas Instruments', 'manufacturer', 'inspect downloaded PDF'),
    ('lp5907-datasheet', 'https://www.ti.com/lit/ds/symlink/lp5907.pdf', 'Texas Instruments', 'manufacturer', 'inspect downloaded PDF'),
    ('tusb320lai-datasheet', 'https://www.ti.com/lit/ds/symlink/tusb320lai.pdf', 'Texas Instruments', 'manufacturer', 'inspect downloaded PDF'),
    ('pam8302a-datasheet', 'https://www.diodes.com/datasheet/download/PAM8302A.pdf', 'Diodes Incorporated', 'manufacturer', 'DS41333 Rev. 6-2 / May 2021'),
]

def main():
    for sub in ('pdf', 'extracted', 'previews'):
        (ROOT/sub).mkdir(exist_ok=True, parents=True)
    manifest_path = ROOT/'source-manifest.json'
    previous = {r['id']: r for r in json.loads(manifest_path.read_text(encoding='utf-8')).get('sources', [])} if manifest_path.exists() else {}
    records = []
    for sid, url, author, provenance, revision in SOURCES:
        record = dict(id=sid, url=url, author=author, provenance=provenance, revision=revision,
                      research_date='2026-12-05', fetched_at_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
                      distribution_note='Reference evidence; preserve original copyright. Public availability is not an open-hardware license.')
        path = ROOT/'pdf'/f'{sid}.pdf'
        if sid in previous and previous[sid].get('status') == 'failed':
            record['prior_attempts'] = [previous[sid]]
        elif sid in previous and previous[sid].get('prior_attempts'):
            record['prior_attempts'] = previous[sid]['prior_attempts']
        try:
            if path.exists():
                data = path.read_bytes()
                record['retrieval']='existing local copy retained'
            else:
                req = urllib.request.Request(url, headers={'User-Agent':'Mozilla/5.0'})
                with urllib.request.urlopen(req, timeout=35) as response:
                    data = response.read()
                    record['resolved_url']=response.url
                    record['http_status']=response.status
                if not data.startswith(b'%PDF'):
                    raise ValueError('Response is not a PDF; no file written')
                path.write_bytes(data)
                record['retrieval']='downloaded'
            doc = fitz.open(path)
            record.update(status='downloaded_and_parsed', path=str(path.relative_to(ROOT)),
                          sha256=hashlib.sha256(data).hexdigest(), bytes=len(data), pages=len(doc))
            text_path = ROOT/'extracted'/f'{sid}.txt'
            text_path.write_text('\n\n'.join(f'=== PDF page {i+1} ===\n'+page.get_text(sort=True) for i,page in enumerate(doc)),encoding='utf-8')
            record['text_path']=str(text_path.relative_to(ROOT))
            doc.close()
        except Exception as error:
            record.update(status='failed', error=f'{type(error).__name__}: {error}')
        records.append(record)
        print(sid, record['status'], record.get('sha256', record.get('error')))
    (ROOT/'source-manifest.json').write_text(json.dumps({'schema_version':1,'scope':'H0/H1 reference evidence, not a completed schematic','sources':records},ensure_ascii=False,indent=2)+'\n',encoding='utf-8')

if __name__ == '__main__':
    main()
