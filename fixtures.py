"""Synthetic fixtures; contains no user artwork or model."""
import json
import zipfile
from pathlib import Path

FACES=[(0,2,1),(0,3,2),(4,5,6),(4,6,7),(0,1,5),(0,5,4),(1,2,6),(1,6,5),(2,3,7),(2,7,6),(3,0,4),(3,4,7)]


def box(oid,x=10,y=10,z=10):
    v=[(0,0,0),(x,0,0),(x,y,0),(0,y,0),(0,0,z),(x,0,z),(x,y,z),(0,y,z)]
    return f'<object id="{oid}" type="model"><mesh><vertices>'+''.join(f'<vertex x="{a}" y="{b}" z="{c}"/>' for a,b,c in v)+'</vertices><triangles>'+''.join(f'<triangle v1="{a}" v2="{b}" v3="{c}"/>' for a,b,c in FACES)+'</triangles></mesh></object>'


def make_fixture(path,unit='millimeter',instance='0',mixed=True):
    core='http://schemas.microsoft.com/3dmanufacturing/core/2015/02'
    resource=box(1,16,16,5)+box(2,6,6,32)
    model=f'<model xmlns="{core}" unit="{unit}"><resources>{resource}<object id="3" type="model"><components><component objectid="1"/><component objectid="2" transform="1 0 0 0 1 0 0 0 1 5 5 5"/></components></object></resources><build><item objectid="3" transform="1 0 0 0 1 0 0 0 1 20 30 0"/></build></model>'
    config=f'<config><object id="3"><metadata key="name" value="Amostra geométrica"/><metadata key="extruder" value="1"/><part id="1" subtype="normal_part"><metadata key="name" value="Base"/><metadata key="extruder" value="1"/></part><part id="2" subtype="normal_part"><metadata key="name" value="Coluna"/><metadata key="extruder" value="{2 if mixed else 1}"/></part></object><plate><metadata key="plater_id" value="1"/><metadata key="plater_name" value="Amostra geométrica — não é projeto de fabricação"/><model_instance><metadata key="object_id" value="3"/><metadata key="instance_id" value="{instance}"/></model_instance></plate></config>'
    with zipfile.ZipFile(path,'w',zipfile.ZIP_DEFLATED) as z:
        z.writestr('3D/3dmodel.model',model)
        z.writestr('Metadata/model_settings.config',config)
        z.writestr('Metadata/project_settings.config',json.dumps({'printer_model':'Bambu Lab A1','filament_colour':['#F27A30','#1675B8'],'layer_height':'0.2','initial_layer_speed':'20','brim_type':'outer_only','brim_width':'2'}))
    return Path(path)


if __name__=='__main__':make_fixture(Path(__file__).parent/'exemplo.3mf')
