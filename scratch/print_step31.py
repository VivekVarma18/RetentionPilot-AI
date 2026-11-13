import sys
import json

sys.stdout.reconfigure(encoding='utf-8')

transcript_path = r'C:\Users\Vivek\.gemini\antigravity\brain\1434d863-00b4-42d1-81c1-92d91887846e\.system_generated\logs\transcript.jsonl'
with open(transcript_path, 'r', encoding='utf-8') as f:
    for line in f:
        obj = json.loads(line)
        if obj.get('step_index') in [31, 32, 33]:
            print(f"=== STEP {obj.get('step_index')} ===")
            print(obj.get('content', ''))
