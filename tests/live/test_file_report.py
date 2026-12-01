import base64
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest

HERE=Path(__file__).resolve().parents[2]/'live_ot/scenarios/defense'
sys.path.insert(0,str(HERE))
from report_file_downlink import report

class FileReportTests(unittest.TestCase):
    def fixture(self,p):
        (p/'received').mkdir()
        (p/'manifest.json').write_text(json.dumps({'total_bytes':4,'files':[{'name':'record.ds','size':4,'sha256':hashlib.sha256(b'abcd').hexdigest()}]}))
        (p/'run.json').write_text(json.dumps({'condition':'normal','burst':0,'interval_ticks':10,'deadline_s':5,'destination_prefix':'/tmp/run/','start_monotonic_s':100,'saved_verified_s':{}}))
        (p/'cfs.log').write_text('CF: file transfer successfully initiated\n')
        return [dict(monotonic_s=104,transaction={'24':1},kind='CFDP::PDUMetadata',source='/data/record.ds',destination='/tmp/run/a',size=4)]

    def event(self,t,offset,data):
        return dict(monotonic_s=t,transaction={'24':1},kind='CFDP::PDUFileData',offset=offset,data_b64=base64.b64encode(data).decode())

    def test_late_data_not_counted_even_if_saved_file_is_complete(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);events=self.fixture(p)
            events += [self.event(102,0,b'ab'),self.event(103,0,b'ab'),self.event(106,2,b'cd')]
            (p/'ground-events.jsonl').write_text(''.join(json.dumps(e)+'\n' for e in events))
            (p/'received/record.ds').write_bytes(b'abcd')
            s=report(p)
            self.assertEqual(s['reception_pct'],50)
            self.assertEqual(s['usable_files'],0)
            self.assertEqual(s['files'][0]['duplicate_or_overlap_bytes'],2)

    def test_metadata_after_data_and_wrong_hash(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);events=self.fixture(p)
            events += [self.event(102,0,b'abcd')]
            (p/'ground-events.jsonl').write_text(''.join(json.dumps(e)+'\n' for e in events))
            (p/'received/record.ds').write_bytes(b'XXXX')
            s=report(p)
            self.assertEqual(s['reception_pct'],100)
            self.assertEqual(s['usable_files'],0)
            self.assertTrue(s['files'][0]['reconstructed_sha256_matches'])
            self.assertFalse(s['files'][0]['saved_file_sha256_matches'])

if __name__=='__main__':unittest.main()
