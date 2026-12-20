#!/usr/bin/env python3
"""Exercise the real allocation and group parsers with inert or disposable inputs."""
import ast, fcntl, os, struct, tempfile
from pathlib import Path
from unittest.mock import patch
root=Path(__file__).resolve().parents[1]
source=(root/'admin/gns3-storage-browser.in').read_text()
ns={'__name__':'fixture'}
tree=ast.parse(source)
exec(compile(ast.Module(body=[n for n in tree.body if isinstance(n,(ast.Import,ast.ImportFrom,ast.FunctionDef))],type_ignores=[]),'fixture','exec'),ns)
info='Block count: 64\nFirst block: 0\nBlocks per group: 32\nGroup 0: (Blocks 0-31) csum 0xa [ITABLE_ZEROED]\nGroup 1: (Blocks 32-63) csum 0xb [INODE_UNINIT, ITABLE_ZEROED]\n'
assert ns['inode_tables_initialized'](info)
for bad in (info.replace(', ITABLE_ZEROED',''),info.replace('Group 1:','Group 0:'),info.split('Group 1:')[0],info.replace('Block count: 64','Block count: 96')):
    assert not ns['inode_tables_initialized'](bad)
assert "os.environ['RESIZE2FS_FORCE_ITABLE_INIT']='1'" in source
assert "os.environ.pop('RESIZE2FS_FORCE_LAZY_ITABLE_INIT',None)" in source
assert 'lazy_itable_init=0,lazy_journal_init=0' in (root/'prepare-storage.sh').read_text()
assert ',X-fstrim.notrim' in (root/'prepare-storage.sh').read_text()
assert ',X-fstrim.notrim' in (root/'remove.py').read_text()
print('[PASS] Complete initialized inode group list required; eager initialization and scheduled TRIM exclusion configured')
header=struct.Struct('=QQIIII'); extent=struct.Struct('=QQQQQIIII')
def exercise(batches,expected,size=8192):
    it=iter(batches)
    def ioctl(fd,op,buf,mutate):
        assert op==0xC020660B and mutate
        start,length,flags,_,count,_=header.unpack_from(buf)
        assert count==256 and flags==1
        rows=next(it);header.pack_into(buf,0,start,length,flags,len(rows),count,0)
        for i,row in enumerate(rows):
            logical,physical,length,flags=row
            extent.pack_into(buf,header.size+i*extent.size,logical,physical,length,0,0,flags,0,0,0)
    with patch.object(fcntl,'ioctl',ioctl):
        assert ns['extent_coverage'](99,size)==expected
exercise([[(0,4096,8192,0x801)]],True) # allocated but unwritten
exercise([[(0,4096,4096,0)],[(4096,8192,4096,1)]],True) # fragmented across ioctl calls
exercise([[(0,4096,4096,0),(8192,16384,4096,1)]],False,12288) # middle hole
exercise([[(4096,4096,4096,1)]],False) # leading hole
exercise([[(0,4096,4096,1)]],False) # trailing hole
exercise([[]],False)
for flag in (2,4,8,0x2000,0x200):
    exercise([[(0,4096,8192,flag|1)]],False)
print('[PASS] FIEMAP accepts complete written/unwritten mappings; refuses holes, unknown, delayed and shared extents')
with tempfile.TemporaryDirectory(prefix='nlm-extent-',dir=root) as d:
    file=Path(d)/'disposable';size=1024*1024
    with file.open('wb') as f:
        f.truncate(size)
    assert not ns['allocation_ok'](file,size)
    with file.open('r+b') as f:
        os.posix_fallocate(f.fileno(),0,size)
        os.fsync(f.fileno())
    assert ns['allocation_ok'](file,size), 'host must support Linux FIEMAP on private allocated regular files'
    assert not ns['allocation_ok'](file,size+4096)
    # Real punch-hole test on the disposable file, not a loop or managed disk.
    import ctypes
    libc=ctypes.CDLL(None,use_errno=True)
    with file.open('r+b') as f:
        assert libc.fallocate(f.fileno(),3,ctypes.c_longlong(4096),ctypes.c_longlong(4096))==0
        os.fsync(f.fileno())
    assert not ns['allocation_ok'](file,size)
print('[PASS] Real disposable private file: sparse refused, fully allocated accepted, punched hole refused')
print('[INFO] No loop device, managed disk, host mount or privileged resize was used')
