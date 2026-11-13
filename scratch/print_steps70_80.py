import sys
import json

sys.stdout.reconfigure(encoding='utf-8')

transcript_path = r'C:\Users\Vivek\.gemini\antigravity\brain\1434d863-00b4-42d1-81c1-92d91887846e\.system_generated/logs/transcript.jsonl'
with open(transcript_path, 'r', encoding='utf-8') as f:
    for line in f:
        obj = json.loads(line)
        idx = obj.get('step_index')
        if idx in range(70, 80):
            print(f"Step {idx}: type={obj.get('type')}, source={obj.get('source')}")
            for tc in obj.get('tool_calls', []):
                print(f"   Tool Call: {tc.get('name')} with args {list(tc.get('args', {}).keys())}")
                if 'CommandLine' in tc.get('args', {}):
                    print(f"   Cmd: {tc['args']['CommandLine']}")
