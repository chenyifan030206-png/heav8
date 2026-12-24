from pathlib import Path
import xml.etree.ElementTree as ET,hashlib,zipfile,json
out={}
for p in Path('../../../../../comsol——ai/models').glob('*.mph'):
    z=zipfile.ZipFile(p);root=ET.fromstring(z.read('dmodel.xml'))
    r=dict(sha=hashlib.sha256(p.read_bytes()).hexdigest(),version=z.read('fileversion').decode(),blocks=sum(k.startswith('solutionblock') for k in z.namelist()),expressions={},nodes=[])
    out[p.name]=r
    for i in root.iter():
        if i.tag=='expressions':r['expressions'][i.get('name')]=i.get('expr')
        if i.tag in ('PhysicsFeature','Physics','Material','MultiphysicsCoupling','StudyFeature','GeomFeature','FunctionFeature','MeshFeature'):
            e=i.find('selection/explicit')
            obj=dict(kind=i.tag,tag=i.get('tag'),type=i.get('op'),label=i.get('name'),flags=i.findtext('entityFlags'),selection=e.attrib if e!=None else None)
            obj['params']={k.get('param'):k.get('value') for k in i.findall('param') if k.get('value') and len(k.get('value'))<350}
            if i.tag=='Material':obj['props']={k.get('param'):k.get('value') for k in i.iter('param') if k.get('param') in ['dynamicviscosity','density','thermalconductivity','heatcapacity']}
            obj['props2']={k.get('name'):k.get('value',k.get('valueMatrix')) for k in i.findall('propertyValue') if k.get('name') in ['p:tlist','p:expr','p:pos','p:size','p:fununit','p:hmax','p:hmin','p:funcname','p:activate','p:activateCoupling','p:table']}
            if obj['props2'].get('p:table') and 'vis1' not in str(obj['props2'].get('p:funcname','')):obj['props2'].pop('p:table')
            r['nodes'].append(obj)
    print(p.name,r['sha'],r['blocks'])
Path('reference.json').write_text(json.dumps(out,indent=2,ensure_ascii=False),encoding='utf-8')

