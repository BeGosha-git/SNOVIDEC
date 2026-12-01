#!/usr/bin/env python3
"""Export a current complete v2 job; cannot silently omit the destruction layer or weekly schedule."""
from pathlib import Path
import argparse,hashlib,json,shutil,subprocess,sys
ROOT=Path(__file__).resolve().parents[1]
def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--kind',choices=['building','asset','npc','street'],required=True);ap.add_argument('--id',required=True);ap.add_argument('--output',type=Path);ap.add_argument('--rebuild',action='store_true');a=ap.parse_args()
    source=ROOT/'11_GENERATION_PROMPTS/complete_jobs'/a.kind/(a.id+'_complete.txt')
    if a.rebuild or not source.exists(): subprocess.run([sys.executable,str(ROOT/'tools/build_complete_jobs.py'),'--kind',a.kind,'--id',a.id],check=True)
    output=a.output or ROOT/'11_GENERATION_PROMPTS/jobs'/(a.id+'_complete_job.txt');output.parent.mkdir(parents=True,exist_ok=True)
    if output.resolve()!=source.resolve():shutil.copy2(source,output)
    print(json.dumps({'file':str(output),'sha256':hashlib.sha256(output.read_bytes()).hexdigest(),'bytes':output.stat().st_size,'version':'2.0'},ensure_ascii=False))
if __name__=='__main__':main()

