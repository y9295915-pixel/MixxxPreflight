from pathlib import Path
import zipfile,sys,subprocess
wheel=next(Path('vendor').glob('mutagen-1.47.0-*.whl'))
with zipfile.ZipFile(wheel) as z:
    z.extractall('build/deps')
    Path('COPYING').write_bytes(z.read('mutagen-1.47.0.dist-info/COPYING'))
subprocess.run([sys.executable,'-m','PyInstaller','--noconfirm','--windowed','--onefile','--log-level','WARN','--paths','build/deps','--name','MixxxPreflight','app.py'],check=True)
