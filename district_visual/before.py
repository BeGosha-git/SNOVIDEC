"""Verify the preserved, immediately preceding D01 frames without overwriting them."""
import hashlib
import json
from pathlib import Path

HERE=Path(__file__).resolve().parent

def verify_pairs():
    baseline=json.loads((HERE/'baseline.json').read_bytes())
    current=json.loads((HERE/'district.json').read_bytes())['cameras']
    assert len(baseline['cameras'])==len(current)
    for i,(old,new) in enumerate(zip(baseline['cameras'],current),1):
        for key in ('name','eye','target','lens'):
            assert old[key]==new[key],(i,key)
        path=HERE/f'before-{i:02}.jpg'
        assert hashlib.sha256(path.read_bytes()).hexdigest()==old['sha256'],path.name
    return baseline

if __name__=='__main__':
    record=verify_pairs()
    print('MATCHED PREVIOUS DISTRICT',record['revision'],len(record['cameras']))
