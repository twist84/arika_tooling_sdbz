"""A stage file whose objects can be moved, with undo."""
import math
from pathlib import Path
import struct
from arika.formats.stages import parse_stg
from arika.formats.models import require
from arika.formats.importing import write_output


class c_stage_document:
    def __init__(self,path=None,data=None,name=None,virtual_files=None):
        if data is not None:
            self.m_path=Path(name) if name else None
            self.m_original=data
            self.m_data=data
            self.m_scene=parse_stg(data)
            self.m_virtual_files=dict(virtual_files or {})
            self.m_virtual=True
        else:
            self.m_path=Path(path);self.m_original=self.m_path.read_bytes();self.m_data=self.m_original
            self.m_scene=parse_stg(self.m_data)
            self.m_virtual_files={}
            self.m_virtual=False
        self.m_undo=[];self.m_redo=[]

    def set_transform(self,index,values):
        node=self.m_scene['nodes'][index]
        require(node['kind'] in (1,2,3),'this record has no editable transform')
        require(len(values)==9 and all(math.isfinite(v) for v in values),'expected nine finite values')
        body=struct.pack('<9f',*values);require(all(math.isfinite(v) for v in struct.unpack('<9f',body)),'float32 overflow')
        data=bytearray(self.m_data);data[node['offset']+8:node['offset']+44]=body
        parsed=parse_stg(data)
        if bytes(data)==self.m_data:return
        self.m_undo.append(self.m_data);self.m_undo=self.m_undo[-100:];self.m_redo=[]
        self.m_data=bytes(data);self.m_scene=parsed

    def undo(self):
        if self.m_undo:
            self.m_redo.append(self.m_data);self.m_data=self.m_undo.pop();self.m_scene=parse_stg(self.m_data)

    def redo(self):
        if self.m_redo:
            self.m_undo.append(self.m_data);self.m_data=self.m_redo.pop();self.m_scene=parse_stg(self.m_data)

    def save_as(self,path):
        parse_stg(self.m_data);write_output(path,self.m_data,[self.m_path])
