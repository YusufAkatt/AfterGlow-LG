import base64,gzip,pathlib,subprocess
import sys, tempfile
P=pathlib.Path
root=P(__file__).resolve().parent
hub=root.parent/"hub"
files=['hub.py','web/tv.html','web/phone.html']
lines=[]
for f in files:
 data=(hub/f).read_bytes()
 lines.append(f'Path({f!r}).write_bytes(gzip.decompress(base64.b64decode({base64.b64encode(gzip.compress(data,mtime=0))!r})))')
s=(root/'template.sh').read_text().replace('# FILES','\n'.join(lines))
(root/'AfterGlow-Android.sh').write_bytes(s.encode())
tmp=tempfile.TemporaryDirectory()
test=P(tmp.name)
(test/'web').mkdir(exist_ok=True,parents=True)
subprocess.run([sys.executable,'-c',s.split("<<\'PY\'\n")[1].split('\nPY\n')[0]],cwd=test,check=True)
assert all((test/f).read_bytes()==(hub/f).read_bytes() for f in files)
print('payload verified')
