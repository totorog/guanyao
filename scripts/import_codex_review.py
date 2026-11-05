"""Import a real interpretation written by Codex; no model call or API key."""
import argparse
import json
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from app.codex_session import complete

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('request_id');parser.add_argument('result_file',type=Path)
    args=parser.parse_args()
    d=json.loads(args.result_file.read_text(encoding='utf-8'));result=d.get('result',d)
    saved=complete(args.request_id,result)
    print(json.dumps(dict(id=saved['id'],status=saved['status'],origin=saved['interpretation_origin'],question=saved['input']['question']),ensure_ascii=False))

if __name__=='__main__':main()
