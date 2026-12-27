import base64
import struct
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import preflight as pf

def entry(slot,ms):
    payload=struct.pack('>BBI4BHB',0,slot,ms,0,255,128,0,0,0)
    return b'CUE\0'+len(payload).to_bytes(4,'big')+payload

def packet(entries):
    return b'\1\1'+base64.b64encode(b'\1\1'+entries+b'\0').rstrip(b'=')+bytes(10)

class Checks(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base=Path(temp.name)
        self.file=self.base/'测试 #1.mp3'
        self.file.write_bytes(b'audio')
        self.row=(self.file,'Am',120,48000,[(0,96000,1)],0)

    def status(self,ms=1000,key='Am',bpm='120',row=None):
        with patch('preflight.tags',return_value=(key,bpm,packet(entry(0,ms)),'id3')):
            return pf.inspect(row or self.row).status

    def test_offsets(self):
        for delta,state in [(0,'已匹配'),(1,'已匹配'),(2,'待核对'),(65,'待核对'),(66,'有差异'),(-90,'有差异')]:
            with self.subTest(delta=delta):self.assertEqual(self.status(ms=1000+delta),state)

    def test_tags(self):
        self.assertEqual(self.status(key=''),'有差异')
        self.assertEqual(self.status(bpm=''),'有差异')
        self.assertEqual(self.status(key='8A'),'待核对')
        self.assertEqual(self.status(bpm='120.005'),'已匹配')
        self.assertEqual(self.status(bpm='120.1'),'待核对')
        self.assertEqual(self.status(bpm='invalid'),'不可导出')

    def test_eight_slots(self):
        entries=b''.join(entry(n,1000*n) for n in range(8))
        self.assertEqual(pf.markers(packet(entries),'id3'),{n:1000*n for n in range(8)})

    def test_truncated_and_duplicate(self):
        for data in [b'bad',b'\1\1***',packet(entry(0,1)*2),packet(entry(0,1)[:-4]),packet(b'CUE\0')]:
            with self.subTest(data=data),self.assertRaises(ValueError):pf.markers(data,'id3')

    def test_invalid_fields(self):
        bad=bytearray(entry(0,1000))
        bad[14]=1
        with self.assertRaises(ValueError):pf.markers(packet(bad),'id3')

    def test_duplicate_slots(self):
        row=(*self.row[:4],self.row[4]*2,0)
        self.assertNotEqual(self.status(row=row),'已匹配')

    def test_unknown_and_missing(self):
        self.assertEqual(self.status(row=(*self.row[:-1],1)),'不可导出')
        self.assertEqual(self.status(row=(*self.row[:3],0,self.row[4],0)),'待核对')
        self.assertEqual(self.status(row=(*self.row[:4],[],0)),'待核对')
        self.assertEqual(pf.inspect(self.row).status,'不可导出')
        self.assertEqual(pf.inspect((None,*self.row[1:])).status,'不可导出')

    def test_invalid_db(self):
        for p in [self.file,self.base/'missing.sqlite']:
            with self.assertRaises(pf.sqlite3.Error):pf.groups(p)
        self.assertFalse((self.base/'missing.sqlite').exists())

    def test_empty_and_blocked(self):
        for rows in [[],[pf.inspect(self.row)]]:
            with self.assertRaises(ValueError):pf.export(rows,self.base/'out',True)
        self.assertFalse((self.base/'out').exists())

    def test_duplicates_and_collision(self):
        r=pf.Result(self.file,'待核对','',pf.stamp(self.file))
        dest=self.base/'DJ'
        pf.export([r,r],dest,True)
        names=(dest/'playlist.m3u8').read_text('utf8').splitlines()
        self.assertEqual(len(set(names)),2)
        self.assertTrue(all((dest/n).read_bytes()==b'audio' for n in names))
        with self.assertRaises(FileExistsError):pf.export([r],dest,True)

    def test_change_during_copy(self):
        r=pf.Result(self.file,'待核对','',pf.stamp(self.file))
        dest=self.base/'DJ'
        def change(src,out):
            out.write(src.read())
            self.file.write_bytes(b'new audio')
        with patch('preflight.shutil.copyfileobj',side_effect=change),self.assertRaises(ValueError):
            pf.export([r],dest,True)
        self.assertFalse((dest/'playlist.m3u8').exists())
        self.assertFalse(list(dest.glob('*.mp3')))

if __name__=='__main__':unittest.main()
