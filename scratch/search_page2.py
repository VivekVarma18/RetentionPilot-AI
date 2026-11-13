import sys
import json

sys.stdout.reconfigure(encoding='utf-8')

transcript_path = r'C:\Users\Vivek\.gemini\antigravity\brain\1434d863-00b4-42d1-81c1-92d91887846e\.system_generated\logs\transcript.jsonl'
with open(transcript_path, 'r', encoding='utf-8') as f:
    for line in f:
        obj = json.loads(line)
        content = str(obj.get('content', ''))
        if 'Page 2' in content and any(w in content for w in ['Churn Analysis', 'page_2', 'ReportSection2']):
            idx = obj.get('step_index')
            print(f'=== STEP {idx} ===')
            for l in content.split('\n'):
                if any(k.lower() in l.lower() for k in ['page 2', 'churn analysis', 'observed churn', 'churn by']):
                    print('  ', l.strip()[:140])
