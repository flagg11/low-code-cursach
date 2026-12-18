"""Загрузка весов Qwen один раз, с проверкой SHA-256."""
import hashlib
from pathlib import Path
import requests

NAME = 'qwen2.5-1.5b-instruct-q4_k_m.gguf'
URL = 'https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF/resolve/main/' + NAME
SHA = '6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e'
MODEL = Path(__file__).with_name(NAME)

def check(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest() == SHA

if __name__ == '__main__':
    if MODEL.exists():
        if not check(MODEL):
            raise ValueError('SHA-256 не совпадает. Проверьте файл модели.')
        print('OK')
    else:
        tmp = MODEL.with_suffix('.part')
        with requests.get(URL, stream=True, timeout=90) as r, tmp.open('wb') as out:
            r.raise_for_status()
            for chunk in r.iter_content(1024 * 1024):
                out.write(chunk)
                if out.tell() % (50 * 1024 * 1024) == 0:
                    print(out.tell() // (1024*1024), 'MiB', flush=True)
        if not check(tmp):
            raise ValueError('Файл неполный или не совпадает SHA-256.')
        tmp.replace(MODEL)
        print('OK')

