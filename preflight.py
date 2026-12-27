from pathlib import Path
import base64, math, shutil, sqlite3, sys
from contextlib import closing
from dataclasses import dataclass

if not getattr(sys,'frozen',False):
    sys.path.insert(0,str(Path(__file__).parent/'vendor'/'mutagen-1.47.0-py3-none-any.whl'))
from mutagen import File, MutagenError
from mutagen.id3 import ID3
from mutagen.flac import FLAC
from mutagen.oggvorbis import OggVorbis

def database(path):
    db=sqlite3.connect(Path(path).resolve().as_uri()+'?mode=ro',uri=True)
    db.execute('pragma trusted_schema=off')
    db.execute('pragma query_only=on')
    db.execute('begin')
    return db

def groups(path):
    with closing(database(path)) as db:
        return list(db.execute("""select '歌单',id,name from playlists where hidden=0
            union all select '曲箱',id,name from crates order by 1,3"""))

def tracks(path,group):
    kind,num,_=group
    table,field,order=('PlaylistTracks','playlist_id','t.position,t.id') if kind=='歌单' else ('crate_tracks','crate_id','f.location')
    with closing(database(path)) as db:
        rows=list(db.execute(f"""select l.id,f.location,l.key,l.bpm,l.samplerate,l.mixxx_deleted
            from {table} t left join library l on t.track_id=l.id
            left join track_locations f on l.location=f.id where t.{field}=? order by {order}""",(num,)))
        cues={}
        for tid,slot,pos,typ in db.execute(f"""select c.track_id,c.hotcue,c.position,c.type from cues c
                where c.hotcue>=0 and c.track_id in (select track_id from {table} where {field}=?)""",(num,)):
            cues.setdefault(tid,[]).append((slot,pos,typ))
    return [(Path(loc) if loc else None,key,bpm,rate,cues.get(tid,[]),deleted) for tid,loc,key,bpm,rate,deleted in rows]

def decode(data):
    s=b''.join(data.rstrip(b'\0').split()).rstrip(b'=')
    # Serato may truncate the last base64 character of a trailing zero.
    if len(s)%4==1:s+=b'A'
    return base64.b64decode(s+b'='*(-len(s)%4),validate=True)

def markers(data,fmt):
    if not data:return {}
    if fmt=='flac':
        data=decode(data.encode())
        header=b'application/octet-stream\0\0Serato Markers2\0'
        if not data.startswith(header):raise ValueError('FLAC Markers2')
        data=data[len(header):]
    if fmt=='ogg':
        raw=decode(data.encode())
    else:
        if not data.startswith(b'\1\1'):raise ValueError('Markers2 外层版本')
        raw=decode(data[2:])
    if not raw.startswith(b'\1\1'):raise ValueError('Markers2 版本')
    i=2
    points={}
    while i<len(raw) and raw[i]:
        j=raw.index(0,i)
        if j+5>len(raw):raise ValueError('条目头不完整')
        kind=raw[i:j]
        size=int.from_bytes(raw[j+1:j+5],'big')
        i=j+5+size
        if i>len(raw):raise ValueError('条目长度异常')
        item=raw[j+5:i]
        if kind==b'CUE':
            if (size<13 or item[0] or item[6] or item[10:12]!=bytes(2)
                    or item[-1] or item[1] in points):raise ValueError('热提示点无效或重复')
            points[item[1]]=int.from_bytes(item[2:6],'big')
    if any(raw[i:]):raise ValueError('尾部数据异常')
    return points

def tags(path):
    audio=File(path,easy=False)
    if audio is None:raise ValueError('无法识别音频')
    t=audio.tags
    if path.suffix.lower() in ('.mp3','.aif','.aiff'):
        if t is None:return '','',None,'id3'
        if not isinstance(t,ID3):raise ValueError('非 ID3 标签')
        geob=t.get('GEOB:Serato Markers2')
        return str(t.get('TKEY','')),str(t.get('TBPM','')),getattr(geob,'data',None),'id3'
    if not isinstance(audio,(FLAC,OggVorbis)):raise ValueError('非 FLAC 或 Ogg Vorbis')
    t=t or {}
    fmt='flac' if isinstance(audio,FLAC) else 'ogg'
    field='serato_markers_v2' if fmt=='flac' else 'serato_markers2'
    return (t.get('initialkey') or t.get('key') or [''])[0],(t.get('bpm') or t.get('tempo') or [''])[0],t.get(field,[None])[0],fmt

@dataclass
class Result:
    path:Path
    status:str
    note:str
    stamp:tuple=None

def stamp(p):
    s=p.stat()
    return s.st_size,s.st_mtime_ns,s.st_ino

def check(row):
    p,key,bpm,rate,cues,deleted=row
    if not p or not p.is_absolute() or not p.is_file() or deleted:
        return Result(p,'不可导出','文件缺失、路径无效或已从曲库移除')
    if p.suffix.lower() not in ('.mp3','.aiff','.aif','.flac','.ogg','.m4a','.mp4','.wav','.wv','.opus','.aac','.alac'):
        return Result(p,'不可导出','未识别的音频扩展名')
    before=stamp(p)
    if p.suffix.lower() not in ('.mp3','.aiff','.aif','.flac','.ogg'):
        return Result(p,'待核对','暂不支持该格式',before)
    diff=[]; unsure=[]; ok=[]
    k,b,data,fmt=tags(p)
    if key:
        if not k:diff.append('缺调性 '+key)
        elif key.strip()!=k.strip():unsure.append(f'调性写法 {key} / {k}')
        else:ok.append('调性 '+key)
    if bpm and bpm>0:
        if not b:diff.append('缺 BPM')
        elif not math.isclose(float(b),bpm,abs_tol=.01):unsure.append(f'BPM {bpm:g} / {b}')
        else:ok.append(f'{bpm:g} BPM')
    try:points=markers(data,fmt)
    except ValueError as e:
        points=None
        unsure.append('Markers2 无法解析 '+str(e))
    expected=set()
    for slot,pos,typ in cues:
        name='热键 '+str(slot+1)
        if typ!=1 or slot>7 or pos<0 or not rate:
            unsure.append(name+' 类型、编号或位置超出范围')
            continue
        if slot in expected:
            unsure.append(name+' 曲库编号重复')
            continue
        expected.add(slot)
        if points is None:continue
        if slot not in points:
            diff.append(name+' 未在 Markers2 找到')
            continue
        # Mixxx stores positions as stereo engine samples.
        ms=pos*500/rate
        delta=abs(ms-points[slot])
        if delta<=1:ok.append(name)
        elif delta<=65:unsure.append(f'{name} 相差 {delta:.1f} ms，可能为解码偏移')
        else:diff.append(f'{name} {ms:.0f} / {points[slot]} ms')
    if points and points.keys()-expected:unsure.append('文件含额外热提示点')
    if cues and not data and expected:
        unsure.append('旧版 Serato Markers_ 未核对')
    if not (diff or unsure or ok):unsure.append('曲库没有可比字段')
    if stamp(p)!=before:raise ValueError('文件已变化，请重新检查')
    return Result(p,'有差异' if diff else '待核对' if unsure else '已匹配','；'.join(diff+unsure+ok),before)

def inspect(row):
    try:return check(row)
    except (OSError,ValueError,TypeError,MutagenError,OverflowError) as e:
        return Result(row[0],'不可导出','读取失败 '+str(e))

def export(results,dest,confirmed):
    if not confirmed:return
    if not results or any(r.stamp is None for r in results):raise ValueError('存在无法读取的曲目')
    for r in results:
        if stamp(r.path)!=r.stamp:raise ValueError(f'文件已变化，请重新检查：{r.path}')
    dest.mkdir()
    pending=dest/'playlist.m3u8.part'
    with pending.open('x',encoding='utf8') as playlist:
        for i,r in enumerate(results,1):
            name=f'{i:04d} - {r.path.name}'
            part=dest/f'{i:04d}.part'
            with r.path.open('rb') as src,part.open('xb') as out:
                shutil.copyfileobj(src,out)
            if stamp(r.path)!=r.stamp:raise ValueError('复制期间文件变化：'+str(r.path))
            if part.stat().st_size!=r.stamp[0]:raise OSError('复制长度不符')
            part.rename(dest/name)
            playlist.write(name+'\n')
    pending.rename(dest/'playlist.m3u8')
