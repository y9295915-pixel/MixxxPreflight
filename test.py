from preflight import *
import tempfile,subprocess,struct,time,xml.etree.ElementTree as ET
from unittest.mock import patch
from mutagen.id3 import GEOB,TKEY,TBPM
from app import App,tk

def tag(path,ms):
    subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','anullsrc=r=44100:cl=stereo','-t','2',str(path)],check=True)
    if path.suffix=='.wav':return
    a=File(path)
    entry=struct.pack('>BBI7s',0,0,ms,b'\0\xff\x80\x20')
    data=base64.b64encode(b'\1\1CUE\0'+struct.pack('>I',len(entry))+entry+b'\0').rstrip(b'=')
    outer=b'\1\1'+data+b'\0'*20
    if path.suffix in ('.mp3','.aiff'):
        if a.tags is None:a.add_tags()
        a.tags.add(TKEY(encoding=3,text=['Am']))
        a.tags.add(TBPM(encoding=3,text=['120']))
        if ms:a.tags.add(GEOB(encoding=0,mime='application/octet-stream',desc='Serato Markers2',data=outer))
    else:
        a['initialkey']='Am'
        a['bpm']='120'
        if path.suffix=='.flac':
            a['serato_markers_v2']=base64.b64encode(b'application/octet-stream\0\0Serato Markers2\0'+outer).decode()
        else:a['serato_markers2']=data.decode()
    a.save()

def wait():
    end=time.monotonic()+10
    while ui.busy:
        assert time.monotonic()<end
        root.update()
        time.sleep(.02)

with tempfile.TemporaryDirectory() as td:
    base=Path(td)
    db=base/'mixxxdb.sqlite'
    files=[]
    with closing(sqlite3.connect(db)) as con:
        for r in ET.parse(sys.argv[1]).getroot().findall('revision'):con.executescript(r.findtext('sql'))
        con.execute("insert into playlists(id,name) values(1,'现场')")
        con.execute("insert into crates(id,name) values(1,'现场')")
        for i,(ext,ms) in enumerate([('mp3',1000),('mp3',0),('flac',1000),('aiff',1000),('ogg',1000),('mp3',1300),('wav',0),('mp3',1026)],1):
            p=base/f'静音 {i}.{ext}'
            tag(p,ms)
            files.append(p)
            con.execute('insert into track_locations(id,location) values(?,?)',(i,str(p)))
            con.execute("insert into library(id,location,key,bpm,samplerate,mixxx_deleted) values(?,?,'Am',120,44100,0)",(i,i))
            con.execute("insert into cues(track_id,hotcue,position,type) values(?,0,88200,1)",(i,))
            con.execute("insert into playlisttracks(playlist_id,track_id,position) values(1,?,?)",(i,9-i))
            con.execute("insert into crate_tracks values(1,?)",(i,))
        con.commit()
    original={f:f.read_bytes() for f in files+[db]}
    if len(sys.argv)>2:
        from verify_windows import verify
        verify(Path(sys.argv[2]).resolve(),db)
    choices=groups(db)
    assert len(choices)==2
    playlist=tracks(db,next(g for g in choices if g[0]=='歌单'))
    assert [r[0] for r in playlist]==files[::-1]
    rows=tracks(db,next(g for g in choices if g[0]=='曲箱'))
    results=list(map(inspect,rows))
    for r in results:print(r.path.name,r.status,r.note)
    assert [r.status for r in results]==['已匹配','有差异','已匹配','已匹配','已匹配','有差异','待核对','待核对']
    assert inspect((base/'missing',*rows[0][1:])).stamp is None
    assert inspect((files[0],'Bm',135,*rows[0][3:])).status=='待核对'
    assert inspect((files[0],'Am',120,44100,[(8,10,4)],0)).status=='待核对'
    with patch('preflight.tags',return_value=('Am',120,b'broken','id3')):
        assert inspect(rows[0]).status=='待核对'
    dest=base/'test'
    export(results,dest,False)
    assert not dest.exists()
    partial=base/'partial'
    with patch('preflight.shutil.copyfileobj',side_effect=OSError('disk full')):
        try:export(results,partial,True);assert False
        except OSError:pass
    assert not (partial/'playlist.m3u8').exists() and not list(partial.glob('*.mp3')), 'partial files look complete'
    root=tk.Tk()
    root.withdraw()
    with patch.dict('os.environ',LOCALAPPDATA=td):
        ui=App(root)
    ui.open(db)
    ui.scan.invoke()
    wait()
    assert len(ui.tree.get_children())==8
    with patch('app.messagebox.askyesno',return_value=False) as confirm,patch('app.filedialog.askdirectory') as choose:
        ui.copy.invoke()
        assert confirm.called and not choose.called
    with patch('app.messagebox.askyesno',return_value=True),patch('app.filedialog.askdirectory',return_value=td):
        ui.copy.invoke()
        wait()

    target=next(base.glob('Mixxx-*'))
    names=(target/'playlist.m3u8').read_text('utf8').splitlines()
    assert len(names)==8
    assert all((target/n).read_bytes()==original[r.path] for n,r in zip(names,ui.rows))
    assert all(f.read_bytes()==b for f,b in original.items())
    try:export(results,target,True);assert False
    except FileExistsError:pass
    with patch('app.messagebox.askyesno',return_value=True),patch('app.filedialog.askdirectory',return_value=''):
        ui.copy.invoke()
        assert not ui.busy
    with closing(sqlite3.connect(db)) as con:
        con.execute("update cues set position=4200 where track_id=1")
        con.commit()
    with patch('app.messagebox.askyesno',return_value=True),patch('app.filedialog.askdirectory',return_value=td),patch('app.messagebox.showerror') as error,patch('app.export') as copy:
        ui.copy.invoke()
        wait()
        assert error.called and not copy.called, 'stale library accepted'
    root.destroy()
    files[0].write_bytes(b'changed')
    try:export(results,dest,True);assert False
    except ValueError:pass
    assert not dest.exists()
    print('PASS schema, playlists, crates, tags, UI cancel/export, unchanged sources, collision, stale file')
