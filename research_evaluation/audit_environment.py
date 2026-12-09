"""Record reproducibility metadata without recording credentials or private data."""
import ast
import hashlib
import importlib.metadata
import json
import os
import platform
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'research_evaluation' / 'raw'

def main():
    OUT.mkdir(parents=True, exist_ok=True)
    paths = subprocess.check_output(['rg', '--files', '--hidden', '-g', '!.git/**', '-g', '!.env*', '-g', '!.local_data/**', '-g', '!.tmp/**', '-g', '!research_evaluation/**'], cwd=ROOT, text=True).splitlines()
    inventory = []
    for name in sorted(paths):
        p = ROOT / name
        data = p.read_bytes()
        entry = {'path': p.relative_to(ROOT).as_posix(), 'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}
        if p.suffix == '.py':
            try:
                tree = ast.parse(data)
                entry['definitions'] = [{'name': n.name, 'line': n.lineno, 'type': type(n).__name__} for n in ast.walk(tree) if isinstance(n, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef))]
                entry['imports'] = sorted({n.module or '' for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)})
            except Exception as e:
                entry['parse_error'] = type(e).__name__
        inventory.append(entry)
    (OUT / 'source_inventory.json').write_text(json.dumps(inventory, indent=2), encoding='utf-8')
    dotenv_names = []
    envfile = ROOT / '.env'
    if envfile.exists():
        for line in envfile.read_text(encoding='utf-8-sig').splitlines():
            if '=' in line and not line.lstrip().startswith('#'):
                name, value = line.split('=', 1)
                dotenv_names.append({'name': name.strip(), 'nonempty': bool(value.strip().strip('\"\''))})
    meta = {
        'utc': datetime.now(timezone.utc).isoformat(), 'python': sys.version, 'executable': sys.executable,
        'platform': platform.platform(), 'processor': platform.processor(), 'cpu_count': os.cpu_count(),
        'git_head': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip(),
        'git_status': subprocess.check_output(['git', 'status', '--short'], cwd=ROOT, text=True).splitlines(),
        'packages': {d.metadata['Name']: d.version for d in importlib.metadata.distributions()},
        'credential_presence_only': {n: bool(os.getenv(n)) for n in ('GEMINI_API_KEY', 'GOOGLE_API_KEY', 'OPENAI_API_KEY')},
        'dotenv_names_only': dotenv_names, 'configured_model': os.getenv('GEMINI_MODEL'),
        'source_file_count': len(inventory),
    }
    (OUT / 'environment.json').write_text(json.dumps(meta, indent=2), encoding='utf-8')
    print(json.dumps({k: meta[k] for k in ('utc', 'python', 'source_file_count', 'credential_presence_only', 'dotenv_names_only', 'configured_model')}, indent=2))

if __name__ == '__main__':
    main()
