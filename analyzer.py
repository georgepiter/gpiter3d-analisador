"""Read-only 3MF/G-code inspection. No printer control or printability certification."""
import hashlib
import io
import json
import math
import posixpath
import re
import zipfile
from collections import Counter, defaultdict, deque
from pathlib import Path
from xml.etree import ElementTree as ET

import numpy as np
from PIL import Image, ImageDraw

NS = 'http://schemas.microsoft.com/3dmanufacturing/core/2015/02'
PROD = 'http://schemas.microsoft.com/3dmanufacturing/production/2015/06'
C = '{' + NS + '}'
MAX_MEMBER = 96 * 1024**2
MAX_TOTAL = 1024**3
MAX_FACES = 450_000
MAX_PLATE_FACES = 1_000_000


def number(value, default=None):
    if isinstance(value, list):
        value = value[0] if value else None
    try:
        result = float(str(value).replace('%', ''))
        return result if math.isfinite(result) else default
    except (ValueError, TypeError):
        return default


def metadata(element):
    return {m.get('key'): m.get('value') for m in element.findall('metadata') if m.get('key')}


def xml(data):
    if len(data) > MAX_MEMBER or b'\0' in data or b'<!DOCTYPE' in data.upper() or b'<!ENTITY' in data.upper():
        raise ValueError('XML muito grande ou com entidades não suportadas.')
    return ET.fromstring(data)


def matrix(value=None):
    result = np.eye(4)
    if value:
        values = np.array([float(v) for v in value.split()])
        if len(values) != 12 or not np.isfinite(values).all():
            raise ValueError('Transformação 3MF inválida.')
        result[:, :3] = values.reshape(4, 3)
    return result


def safe_zip(path):
    z = zipfile.ZipFile(path)
    if len(z.infolist()) > 5000 or sum(i.file_size for i in z.infolist()) > MAX_TOTAL:
        z.close()
        raise ValueError('Projeto excede o limite de 1 GB descompactado / 5.000 membros.')
    for i in z.infolist():
        if i.flag_bits & 1:
            z.close()
            raise ValueError('Arquivo ZIP criptografado não suportado.')
    return z


def read_member(z, name):
    if z.getinfo(name).file_size > MAX_MEMBER:
        raise ValueError(f'Membro muito grande para análise leve: {name}')
    return z.read(name)


def root_model(z):
    if '_rels/.rels' in z.namelist():
        rels = xml(read_member(z, '_rels/.rels'))
        for rel in rels:
            if rel.get('Type', '').endswith('/3dmodel'):
                return rel.get('Target', '').lstrip('/')
    if '3D/3dmodel.model' in z.namelist():
        return '3D/3dmodel.model'
    raise ValueError('3MF sem modelo principal reconhecido.')


def catalog(path):
    path = Path(path)
    base = {'name': path.name, 'bytes': path.stat().st_size,
            'sha256': file_hash(path), 'limitations': [
                'Não prevê adesão real, resistência, precisão dimensional ou movimento físico.',
                'Tempo e gramas só aparecem quando registrados pelo fatiador no arquivo; não são medições reais.',
                'Não envia arquivos nem comandos à impressora. Não altera o 3MF original.']}
    if path.suffix.lower() == '.gcode':
        base.update(kind='gcode', plates=[{'id': 1, 'name': 'G-code importado', 'instances': []}], settings={})
        return base
    with safe_zip(path) as z:
        names = set(z.namelist())
        # Bambu's exported .gcode.3mf may contain sliced paths without editable geometry.
        try:model_path=root_model(z)
        except ValueError:model_path=None
        root=xml(read_member(z,model_path)) if model_path and model_path in names else None
        gcode_ids={int(m.group(1)) for n in names if (m:=re.search(r'(?:^|/)plate_(\d+)\.gcode$',n))}
        recorded=slice_records(z)
        if root is None and not gcode_ids and not recorded:
            raise ValueError('3MF sem modelo ou dados fatiados reconhecidos.')
        settings = json.loads(read_member(z, 'Metadata/project_settings.config')) if 'Metadata/project_settings.config' in names else {}
        config = xml(read_member(z, 'Metadata/model_settings.config')) if 'Metadata/model_settings.config' in names else ET.Element('config')
        plates = []
        for p in config.findall('plate'):
            data = metadata(p)
            plates.append({'id': int(data.get('plater_id', len(plates) + 1)),
                           'name': data.get('plater_name') or f'Bandeja {len(plates)+1}',
                           'instances': [metadata(i) for i in p.findall('model_instance')]})
        if not plates:
            ids=sorted(gcode_ids|{int(k) for k in recorded if str(k).isdigit()}) or [1]
            plates = [{'id':i,'name':f'Bandeja {i}','instances':[]} for i in ids]
        objects = {}
        for o in config.findall('object'):
            objects[o.get('id')] = dict(metadata(o), parts={p.get('id'): dict(metadata(p), subtype=p.get('subtype')) for p in o.findall('part')})
        for p in plates:
            p['recorded'] = recorded.get(str(p['id']), {})
            p['gcode'] = next((n for n in names if re.search(rf'(?:^|/)plate_{p["id"]}\.gcode$', n)), None)
        base.update(kind='3mf', plates=plates, settings=settings, objects=objects,
                    geometry_available=root is not None and bool(root.findall(C+'build/'+C+'item')),
                    unit=root.get('unit', 'millimeter') if root is not None else None,
                    creator=next((m.text for m in root.findall(C+'metadata') if m.get('name') == 'Application'), None) if root is not None else None)
    return base


def file_hash(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for block in iter(lambda: f.read(1024**2), b''):
            h.update(block)
    return h.hexdigest()


def slice_records(z):
    result = {}
    if 'Metadata/slice_info.config' not in z.namelist():
        return result
    r = xml(read_member(z, 'Metadata/slice_info.config'))
    for p in r.findall('.//plate'):
        d = metadata(p)
        idx = d.get('index', d.get('plate_index', d.get('plate_id')))
        if idx is None:
            continue
        record = {'source': 'Metadata/slice_info.config', 'status': 'Registro do arquivo; não recalculado'}
        t = number(d.get('prediction'))
        if t is not None:
            record['seconds'] = t
        weights = [number(f.get('used_g')) for f in p.findall('filament')]
        if weights and all(w is not None and w >= 0 for w in weights):
            record['grams'] = sum(weights)
        result[str(idx)] = record
    return result


def parse_duration(text):
    units = {'d': 86400, 'h': 3600, 'm': 60, 's': 1}
    matches = re.findall(r'(\d+(?:\.\d+)?)\s*([dhms])', text.lower())
    return sum(float(v)*units[u] for v, u in matches) if matches else None


def parse_gcode(stream, size=0):
    stats = {'source': 'Cabeçalho do G-code', 'status': 'Estimativa registrada pelo fatiador; não é tempo real'}
    positions = {'X': 0., 'Y': 0., 'Z': 0.}
    extrusion = defaultdict(float)
    tool_e = defaultdict(float)
    tool = 0
    absolute_e = True
    absolute_xyz = True
    feature = 'outros'
    flushing = False
    segments = []
    per_layer = Counter()
    extrusion_count = 0
    dropped = 0
    changes = 0
    feed = 0.
    sample_step = max(1, int(size / 4_000_000))
    line_count = 0
    for raw in stream:
        line_count += 1
        if line_count > 8_000_000:
            raise ValueError('G-code excede o limite de 8 milhões de linhas.')
        s = raw.decode('utf-8', 'replace') if isinstance(raw, bytes) else raw
        s = s.strip()
        if s.startswith(';'):
            low = s.lower()
            if 'estimated printing time (normal mode)' in low or 'total estimated time' in low or 'estimated printing time =' in low:
                # Bambu puts model time and total time on the same line.
                time_text = re.split(r'total estimated time\s*[:=]', s, flags=re.I)[-1] if 'total estimated time' in low else re.split(r'[:=]', s, maxsplit=1)[-1]
                t = parse_duration(time_text.split(';',1)[0])
                if t is not None:
                    stats['seconds'] = t
            if re.search(r'filament (?:used|weight).*?(?:\[g\]|\(g\))\s*[=:]', low):
                values = re.findall(r'\d+(?:\.\d+)?', re.split(r'[=:]', s, maxsplit=1)[-1])
                if values:
                    stats['grams'] = sum(float(v) for v in values)
            if 'flush_start' in low:
                flushing = True
            if 'flush_end' in low:
                flushing = False
            fm = re.search(r';\s*(?:feature|type)\s*:\s*(.*)', low)
            if fm:
                f = fm.group(1)
                feature = ('suporte' if 'support' in f else 'brim' if 'brim' in f or 'skirt' in f else
                           'torre' if 'tower' in f or 'wipe' in f or 'prime' in f else 'modelo')
            continue
        cmdline = s.split(';', 1)[0].strip()
        if not cmdline:
            continue
        command = cmdline.split()[0].upper()
        params = {k: float(v) for k, v in re.findall(r'([XYZEF])\s*([+-]?(?:\d+(?:\.\d*)?|\.\d+))', cmdline.upper())}
        if not all(math.isfinite(v) and abs(v)<=1e8 for v in params.values()):
            raise ValueError('G-code com coordenadas/parâmetros fora dos limites suportados.')
        if command=='G20': raise ValueError('G-code em polegadas não suportado nesta versão. Exporte em milímetros.')
        if command == 'M82': absolute_e = True
        elif command == 'M83': absolute_e = False
        elif command == 'G90': absolute_xyz = True
        elif command == 'G91': absolute_xyz = False
        elif command == 'G92':
            if 'E' in params: tool_e[tool] = params['E']
            for k in positions:
                if k in params: positions[k] = params[k]
        elif re.fullmatch(r'T\d+', command):
            new = int(command[1:])
            if new < 100 and new != tool:
                changes += 1
                tool = new
        elif command in ('G0', 'G1', 'G2', 'G3'):
            old = positions.copy()
            for k in positions:
                if k in params: positions[k] = params[k] if absolute_xyz else positions[k] + params[k]
            feed = params.get('F', feed)
            e = params.get('E')
            delta = (e - tool_e[tool] if absolute_e else e) if e is not None else 0.
            if e is not None: tool_e[tool] = e if absolute_e else tool_e[tool] + e
            if delta > 0:
                category = 'purga' if flushing else feature
                extrusion[category] += delta
                extrusion_count += 1
                layer = round(positions['Z'], 3)
                first = positions['Z'] <= .4 and positions['Z'] > 0
                moving = abs(old['X'] - positions['X']) + abs(old['Y'] - positions['Y']) > .001
                if moving and positions['Z'] >= 0 and (first or extrusion_count % sample_step == 0) and len(segments) < 100_000 and per_layer[layer] < 6000:
                    # G2/G3 are endpoint approximations, explicitly disclosed in UI.
                    segments.append([round(old['X'],3), round(old['Y'],3), round(positions['X'],3), round(positions['Y'],3), layer, category])
                    per_layer[layer] += 1
                elif moving:
                    dropped += 1
    stats.update(tool_changes_commands=changes, extrusion_mm=dict(extrusion))
    return {'stats': stats, 'segments': segments, 'sampled': dropped > 0,
            'preview_note': 'Trajetória ilustrativa/amostrada. Arcos G2/G3 aparecem pelos extremos. Não é emulação da máquina.',
            'layers': sorted(per_layer), 'line_count': line_count}


def analyze_slicer_data(path, plate_id, doc=None):
    doc = doc or catalog(path)
    plate = next((p for p in doc['plates'] if p['id'] == int(plate_id)), None)
    if not plate: raise ValueError('Bandeja inexistente.')
    if doc['kind']=='gcode': return analyze_plate(path,plate_id,doc)
    stats=dict(plate.get('recorded',{}));gcode=None
    if plate.get('gcode'):
        with safe_zip(path) as z:
            info=z.getinfo(plate['gcode'])
            if info.file_size>160*1024**2: raise ValueError('G-code da bandeja excede 160 MB.')
            with z.open(plate['gcode']) as stream:gcode=parse_gcode(stream,info.file_size)
        stats.update(gcode['stats'])
    return {'plate':plate,'stats':stats,'gcode':gcode,'objects':[],'triangles':[],
            'checks':[check('info','Somente dados do fatiador','Malhas, contato e slots não foram analisados neste modo. Os números são estimativas registradas no arquivo.')],
            'settings':{},'analysis_mode':'slicer'}


def analyze_plate(path, plate_id, doc=None):
    doc = doc or catalog(path)
    plate = next((p for p in doc['plates'] if p['id'] == int(plate_id)), None)
    if not plate:
        raise ValueError('Bandeja inexistente.')
    if doc['kind'] == 'gcode':
        with open(path, 'rb') as f:
            g = parse_gcode(f, Path(path).stat().st_size)
        return {'plate': plate, 'gcode': g, 'stats': g['stats'], 'checks': [], 'objects': [], 'triangles': [], 'settings': {}}
    if doc.get('geometry_available') is False:
        result=analyze_slicer_data(path,plate_id,doc)
        result['checks'].append(check('info','Arquivo fatiado sem malha editável','Tempo, consumo e percursos disponíveis foram lidos. Para inspecionar geometria e contato, importe também o projeto 3MF original como outro arquivo.'))
        return result
    with safe_zip(path) as z:
        model_name = root_model(z)
        root = xml(read_member(z, model_name))
        units = {'millimeter':1, 'micron':.001, 'centimeter':10, 'meter':1000, 'inch':25.4, 'foot':304.8}
        if doc['unit'] not in units:
            raise ValueError('Unidade 3MF não suportada.')
        scale = units[doc['unit']]
        cache = {model_name: root}
        build = defaultdict(list)
        for item in root.findall(C+'build/'+C+'item'):
            if item.get('printable', '1') != '0':
                build[item.get('objectid')].append(matrix(item.get('transform')))
        instances = plate['instances'] or [{'object_id': k, 'instance_id': str(i)} for k, v in build.items() for i in range(len(v))]
        meshes = []
        skipped = Counter()
        face_count = 0

        def walk(file, oid, transform, root_id, depth=0, ancestry=()):
            nonlocal face_count
            if depth > 12 or (file, oid) in ancestry:
                raise ValueError('Componentes 3MF cíclicos ou profundos demais.')
            if file not in cache:
                # Bounded XML cache; repeated objects are read sequentially.
                if len(cache) > 3:
                    for key in list(cache):
                        if key != model_name:
                            del cache[key]
                            break
                cache[file] = xml(read_member(z, file))
            obj = cache[file].find(C+'resources/'+C+f'object[@id="{oid}"]')
            if obj is None: raise ValueError(f'Componente ausente: {oid}')
            part = doc.get('objects', {}).get(root_id, {}).get('parts', {}).get(oid, {})
            subtype = part.get('subtype', 'normal_part')
            if subtype != 'normal_part':
                skipped[subtype] += 1
                return
            mesh = obj.find(C+'mesh')
            if mesh is not None:
                verts = mesh.find(C+'vertices'); faces = mesh.find(C+'triangles')
                if verts is None or faces is None: return
                if len(verts)>350_000: raise ValueError('Limite leve de 350 mil vértices por malha excedido.')
                if len(faces) > MAX_FACES or face_count + len(faces) > MAX_PLATE_FACES:
                    raise ValueError('Limite leve de faces excedido. Simplifique a malha ou analise um objeto menor.')
                face_count += len(faces)
                v = np.array([[float(e.get(k)) for k in ('x','y','z')] for e in verts], dtype=np.float64)
                f = np.array([[int(e.get(k)) for k in ('v1','v2','v3')] for e in faces], dtype=np.int32)
                if len(f) == 0 or len(v) == 0: return
                if f.min() < 0 or f.max() >= len(v) or not np.isfinite(v).all():
                    raise ValueError('Índices ou coordenadas inválidos na malha.')
                v = (np.c_[v, np.ones(len(v))] @ transform)[:, :3] * scale
                meshes.append((v, f, root_id, part.get('name', obj.get('name', f'Peça {oid}')), part))
            for comp in obj.findall(C+'components/'+C+'component'):
                target = comp.get('{'+PROD+'}path')
                target = target.lstrip('/') if target and target.startswith('/') else posixpath.normpath(posixpath.join(posixpath.dirname(file), target)) if target else file
                walk(target, comp.get('objectid'), matrix(comp.get('transform')) @ transform, root_id, depth+1, ancestry+((file,oid),))

        roots = []
        for inst in instances:
            oid = inst.get('object_id'); iid = int(inst.get('instance_id', 0))
            if oid not in build or iid < 0 or iid >= len(build[oid]):
                raise ValueError('Instância da bandeja não corresponde ao build do 3MF.')
            roots.append(oid)
            walk(model_name, oid, build[oid][iid], oid)
        if not meshes: raise ValueError('Nenhuma malha imprimível encontrada nesta bandeja.')
        bounds = np.array([[v.min(0), v.max(0)] for v,_,_,_,_ in meshes])
        lo = bounds[:,0].min(0); hi = bounds[:,1].max(0); size = hi-lo
        preview = []
        findings = []
        object_info = []
        colors = doc['settings'].get('filament_colour', ['#E8A34A'])
        if not isinstance(colors, list): colors = [colors]
        color_slots = set()
        full_contact = []
        # Downsample preview only. Contact checks always use every triangle within the explicit limit.
        stride = max(1, math.ceil(face_count / 60000))
        contact_area = 0.
        color_evidence = []
        for v,f,oid,name,part in meshes:
            config = dict(doc['settings']); config.update({k:v for k,v in doc.get('objects',{}).get(oid,{}).items() if k != 'parts'})
            config.update({k:v for k,v in part.items() if k not in ('name','subtype')})
            color_evidence.append(number(config.get('extruder')) is not None)
            slot = int(number(config.get('extruder'), 1)); color_slots.add(slot)
            color = colors[(slot-1) % len(colors)] if colors else '#E8A34A'
            tri = v[f]
            cross = np.cross(tri[:,1]-tri[:,0], tri[:,2]-tri[:,0])
            areas = np.linalg.norm(cross,axis=1)/2
            degenerate = int((areas < 1e-9).sum())
            bottom = np.max(np.abs(tri[:,:,2]),axis=1) < .025
            projected = np.abs(cross[bottom,2])/2
            area = float(projected.sum()); contact_area += area
            if bottom.any(): full_contact.append(tri[bottom,:,:2])
            bmin=v.min(0);bmax=v.max(0); dims=bmax-bmin
            item={'name':name,'object_id':oid,'slot':slot,'faces':len(f),'dimensions':np.round(dims,3).tolist(),
                  'contact_mm2_sum':round(area,3),'bottom_z':round(float(bmin[2]),4),
                  'brim_type':config.get('brim_type','não informado'),'brim_width':number(config.get('brim_width')),
                  'brim_gap':number(config.get('brim_object_gap')),'support':config.get('enable_support') == '1'}
            object_info.append(item)
            if bmin[2] > .05: findings.append(check('high','Peça acima da mesa',f'{name}: base em Z={bmin[2]:.2f} mm. Pode depender de suportes; verificar fatiamento.'))
            if bmin[2] < -.05: findings.append(check('high','Geometria abaixo do plano',f'{name}: Z mínimo {bmin[2]:.2f} mm. Pode haver recorte na mesa.'))
            if area < 8 and bmin[2] <= .05: findings.append(check('watch','Contato pequeno ou não resolvido',f'{name}: soma de faces no plano ≈ {area:.2f} mm². Superfícies curvas/negativas podem exigir análise adicional.'))
            if dims[2] / max(.1, min(dims[:2])) > 4: findings.append(check('watch','Peça alta e estreita',f'{name}: proporção altura/base elevada; observar estabilidade durante a impressão.'))
            if degenerate: findings.append(check('watch','Triângulos degenerados',f'{name}: {degenerate} faces de área quase nula.'))
            if len(f) <= 150_000:
                _, inv = np.unique(np.round(v,5),axis=0,return_inverse=True)
                fi = inv[f]; edges = np.sort(np.concatenate([fi[:,[0,1]],fi[:,[1,2]],fi[:,[2,0]]]),axis=1)
                _, counts = np.unique(edges,axis=0,return_counts=True)
                item['boundary_edges']=int((counts==1).sum());item['nonmanifold_edges']=int((counts>2).sum())
                if item['boundary_edges'] or item['nonmanifold_edges']:
                    findings.append(check('watch','Bordas de malha a revisar',f'{name}: {item["boundary_edges"]} bordas abertas e {item["nonmanifold_edges"]} arestas com mais de duas faces. Não equivale a teste de autointerseção.'))
            else: item['topology']='Não calculada: limite de 150 mil faces por malha.'
            for t in tri[::stride]: preview.append([*[round(float(x),3) for x in t.ravel()],color])
        contact = contact_map(full_contact,lo[:2],hi[:2])
        if contact['small_islands']:
            findings.append(check('watch','Ilhas pequenas na base',f'{contact["small_islands"]} regiões desconectadas com área raster menor que 8 mm². Brim/apoio local pode ser necessário.'))
        if contact['holes'] >= 3 and any(o['brim_type']=='outer_only' for o in object_info):
            findings.append(check('watch','Contornos internos sem brim',f'A base contém {contact["holes"]} vazios detectados. Brim só externo pode deixar regiões internas de cartelas sem reforço.'))
        if np.any(size > 256.05): findings.append(check('high','Envelope maior que a A1',f'Dimensões agrupadas {size.round(2).tolist()} mm. Conferir posicionamento/orientação na mesa de 256 mm.'))
        if len(color_slots)>4: findings.append(check('high','Mais de quatro filamentos',f'{len(color_slots)} slots nas peças da bandeja. AMS Lite tem quatro entradas; confirmar plano de trocas.'))
        speed=number(doc['settings'].get('initial_layer_speed'))
        if speed is not None and speed > 30: findings.append(check('watch','Primeira camada rápida',f'{speed:g} mm/s no perfil global. Indicador heurístico para peças pequenas; não determina falha.'))
        if skipped.get('negative_part'):
            findings.append(check('watch','Volumes negativos presentes','A análise leve não aplica operações booleanas dos volumes negativos. Área/contato são inconclusivos nessas regiões.'))
        gcode = None
        if plate.get('gcode'):
            info=z.getinfo(plate['gcode'])
            if info.file_size>400*1024**2: raise ValueError('G-code da bandeja excede 400 MB.')
            with z.open(plate['gcode']) as stream:gcode=parse_gcode(stream,info.file_size)
        stats=dict(plate.get('recorded',{}))
        if gcode:stats.update(gcode['stats'])
        findings.append(check('info','Aderência não certificada','Contato e brim são indicadores geométricos. Limpeza, superfície, material, temperatura e calibração não foram medidos.'))
        return {'plate':plate,'objects':object_info,'triangles':preview,'bounds':[lo.tolist(),hi.tolist()],
                'dimensions':np.round(size,3).tolist(),'faces':face_count,'slots':sorted(color_slots),
                'contact':dict(contact,face_area_sum_mm2=round(contact_area,3)),
                'checks':findings,'stats':stats,'gcode':gcode,
                'color_evidence': 'Slots por objeto/peça; pintura por face não interpretada. Não certifica todas as cores.' if all(color_evidence) else 'Há slots inferidos como 1: mapeamento incompleto. Pintura por face e materiais genéricos não interpretados.',
                'skipped_volumes':dict(skipped),'settings':{k:doc['settings'].get(k) for k in
                    ['printer_model','nozzle_diameter','layer_height','initial_layer_print_height','initial_layer_speed','initial_layer_infill_speed','brim_type','brim_width','brim_object_gap','enable_support','support_type','support_on_build_plate_only','sparse_infill_density','wall_loops','textured_plate_temp_initial_layer','filament_type']}}


def check(level,title,detail):
    return {'level':level,'title':title,'detail':detail}


def contact_map(polys,lo,hi):
    w=512; span=np.maximum(hi-lo,.1); ratio=(w-12)/max(span)
    h=max(20,int(span[1]*ratio)+12)
    im=Image.new('1',(w,h));draw=ImageDraw.Draw(im)
    for group in polys:
        for p in group:
            draw.polygon([((float(x)-lo[0])*ratio+6,(float(y)-lo[1])*ratio+6) for x,y in p],fill=1)
    data=np.asarray(im,dtype=np.uint8)
    def regions(target):
        seen=np.zeros(data.shape,dtype=bool); result=[]
        for y,x in zip(*np.where(data==target)):
            if seen[y,x]:continue
            seen[y,x]=1;q=deque([(int(y),int(x))]);n=0;edge=False
            while q:
                a,b=q.popleft();n+=1;edge|=a==0 or b==0 or a==h-1 or b==w-1
                for aa,bb in ((a-1,b),(a+1,b),(a,b-1),(a,b+1)):
                    if 0<=aa<h and 0<=bb<w and not seen[aa,bb] and data[aa,bb]==target:
                        seen[aa,bb]=1;q.append((aa,bb))
            result.append((n/ratio**2,edge))
        return result
    islands=regions(1); holes=regions(0)
    buf=io.BytesIO();im.convert('RGB').save(buf,format='PNG')
    import base64
    return {'raster_area_mm2':round(float(data.sum())/ratio**2,2),'pixel_mm':round(1/ratio,4),
            'islands':len(islands),'small_islands':int(sum(a<8 for a,_ in islands)),
            'holes':int(sum(not edge and a>1 for a,edge in holes)),
            'image':'data:image/png;base64,'+base64.b64encode(buf.getvalue()).decode(),
            'note':'Mapa raster aproximado de faces no plano Z=0 ±0,025 mm. Não inclui brim, suportes ou compensação do fatiador. Não é força de adesão.'}
