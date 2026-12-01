"""One bounded analyzer task per subprocess; never serves uploaded files."""
import json
import sys
from pathlib import Path
import zipfile
import analyzer


def run(request):
    source=Path(request['path'])
    doc=analyzer.catalog(source)
    doc['name']=request['name']
    if request['kind']=='catalog':
        doc.pop('objects',None)
        return doc
    fn=analyzer.analyze_slicer_data if request['mode']=='slicer' else analyzer.analyze_plate
    result=fn(source,request['plate'],doc)
    return {'file':doc['name'],'sha256':doc['sha256'],'limitations':doc['limitations'],
            'version':'2.0-beta','analysis':result}


if __name__=='__main__':
    output=Path(sys.argv[2])
    try:
        request=json.loads(Path(sys.argv[1]).read_text(encoding='utf-8'))
        response={'ok':True,'data':run(request)}
    except ValueError as exc:
        response={'ok':False,'error':str(exc)[:350]}
    except (zipfile.BadZipFile,KeyError):
        response={'ok':False,'error':'O arquivo não contém um projeto 3MF válido/suportado.'}
    except Exception:
        response={'ok':False,'error':'Não foi possível analisar este arquivo. Verifique o formato ou use o modo só fatiador.'}
    output.write_text(json.dumps(response,ensure_ascii=False,allow_nan=False),encoding='utf-8')
