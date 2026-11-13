import sys
import json

sys.stdout.reconfigure(encoding='utf-8')

transcript_path = r'C:\Users\Vivek\.gemini\antigravity\brain\1434d863-00b4-42d1-81c1-92d91887846e\.system_generated/logs/transcript.jsonl'
with open(transcript_path, 'r', encoding='utf-8') as f:
    for line in f:
        obj = json.loads(line)
        content = str(obj.get('content', ''))
        if any(w in content for w in ["ReportSection2", "Page 2", "four-page", "four page"]) and "churn" in content.lower():
            if obj.get('step_index') < 50:
                print(f"=== STEP {obj.get('step_index')} ===")
                for l in content.split('\n'):
                    if any(w in l.lower() for w in ["page 1", "page 2", "page 3", "page 4", "section", "visual"]):
                        print("  ", l[:140])
