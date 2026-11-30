"""Download the real Zenodo cold-storage logger dataset and normalize one file.
Dataset is from a cold storage room, NOT refrigerated trucks. See DATASET.md.
"""
import urllib.request, zipfile, io, csv, argparse, os, re
from pathlib import Path
from datetime import datetime
BASE=Path(__file__).resolve().parents[1]; DATA=BASE/'data'
URL='https://zenodo.org/records/15130001/files/Preprocessed.zip?download=1'
def main():
 p=argparse.ArgumentParser(); p.add_argument('--sensor-file',help='Filename inside ZIP; default first CSV/TXT found'); p.add_argument('--output',default='zenodo_cold_storage.csv'); args=p.parse_args(); DATA.mkdir(exist_ok=True)
 print('Downloading published Zenodo dataset (approximately 5.8 MB)...')
 req=urllib.request.Request(URL,headers={'User-Agent':'ColdChainGuardian/1.0 research-dataset-client'})
 with urllib.request.urlopen(req,timeout=120) as r: blob=r.read()
 z=zipfile.ZipFile(io.BytesIO(blob)); names=[n for n in z.namelist() if n.lower().endswith(('.csv','.txt'))]
 if not names: raise SystemExit('No CSV/TXT files found in archive; inspect archive format.')
 chosen=next((n for n in names if args.sensor_file and args.sensor_file in n),None) if args.sensor_file else names[0]
 if args.sensor_file and not chosen: raise SystemExit('Requested sensor file not found. Available: '+', '.join(names[:30]))
 if not chosen: chosen=names[0]
 raw=z.read(chosen).decode('utf-8-sig',errors='replace').splitlines(); rows=[]
 for line in raw:
  cells=[x.strip() for x in line.split(';')]
  if len(cells)<3: continue
  try:
   dt=datetime.strptime(cells[0]+' '+cells[1],'%d.%m.%Y %H:%M:%S').isoformat()+'Z'; temp=float(cells[2].replace(',','.'))
   rows.append([temp,dt,Path(chosen).stem,f'{Path(chosen).stem}:{len(rows)+1}'])
  except (ValueError,IndexError): continue
 if not rows: raise SystemExit('No valid rows parsed. Inspect source file format before import; no data was fabricated.')
 out=DATA/args.output
 with out.open('w',newline='',encoding='utf-8') as f:
  w=csv.writer(f); w.writerow(['temperature_c','observed_at','device_id','external_id']); w.writerows(rows)
 print(f'Normalized {len(rows)} measured rows from {chosen} into {out}')
 print('Important: these are real cold-storage-room measurements, not refrigerated-truck shipments.')
if __name__=='__main__': main()
