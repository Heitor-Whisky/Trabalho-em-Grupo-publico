"""Rapid write+replace of a small checkpoint next to larger files being written, counting WinError 5."""
import json, os, sys, time, shutil, threading
from pathlib import Path
root = Path(sys.argv[1]); cycles = int(sys.argv[2])
root.mkdir(parents=True, exist_ok=True)
parts = root / 'partitions'; parts.mkdir(exist_ok=True)
state = {'completed': {}}
fails = []
stop = False
writer_fails = []
def writer(k):  # mimic worker processes writing partitions nearby (own file names per thread)
    i = 0
    while not stop:
        p = parts / f'w{k}_p{i % 50}.partial.bin'
        p.write_bytes(os.urandom(2_000_000))
        try:
            p.replace(parts / f'w{k}_p{i % 50}.bin')
        except PermissionError as e:
            writer_fails.append(str(e)[:40]); time.sleep(0.2)
        i += 1
threads = [threading.Thread(target=writer, args=(k,), daemon=True) for k in range(2)]
for t in threads: t.start()
target = root / 'checkpoints.json'
t0 = time.time()
for n in range(cycles):
    state['completed'][f'f{n}'] = {'sha256': 'x' * 64, 'rows': n}
    tmp = target.with_suffix('.partial.json'); tmp.write_text(json.dumps(state, indent=2), 'utf8')
    try:
        tmp.replace(target)
    except PermissionError as e:
        fails.append((n, round(time.time() - t0, 2), str(e)[:60]))
        time.sleep(0.2); tmp.replace(target)
    if n % 3 == 0:
        time.sleep(0.05)
stop = True
for t in threads: t.join()
print(json.dumps({'root': str(root)[-40:], 'cycles': cycles, 'checkpoint_failures': len(fails), 'writer_failures': len(writer_fails), 'writer_kinds': sorted(set(w[:14] for w in writer_fails)), 'seconds': round(time.time() - t0, 1)}))
shutil.rmtree(root)
