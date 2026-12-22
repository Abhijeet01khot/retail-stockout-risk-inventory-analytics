"""Make a local Desktop-compatible build for versions without enhanced PBIR enabled."""
import json
from pathlib import Path
from build_powerbi import OUT, REPORT, DEFINITION, MODEL, save

dest = OUT.parent / 'tmp' / 'powerbi' / 'final'


def read(f):
    return json.loads(f.read_text(encoding='utf8'))


def encode(v):
    return json.dumps(v, ensure_ascii=False, separators=(',', ':'))


def legacy(item):
    v=item['visual']
    pos=item['position']
    config={'name':item['name'],'layouts':[{'id':0,'position':pos}]}
    single=dict(visualType=v['visualType'],drillFilterOtherVisuals=True,objects=v['objects'],vcObjects=v['visualContainerObjects'])
    if 'query' in v:
        projections={}
        tables={}
        selects=[]
        def convert(field):
            t=next(iter(field.values()))
            ref=t['Expression']['SourceRef']
            name=ref.pop('Entity')
            ref['Source']=tables.setdefault(name, 't'+str(len(tables)))
            return field
        for role,proj in v['query']['queryState'].items():
            projections[role]=[]
            for p in proj['projections']:
                selects.append(dict(convert(p['field']),Name=p['queryRef'],NativeReferenceName=p['nativeQueryRef']))
                ref={'queryRef':p['queryRef']}
                if p.get('active'):ref['active']=True
                projections[role].append(ref)
        proto={'Version':2,'From':[dict(Name=a,Entity=n,Type=0) for n,a in tables.items()],'Select':selects}
        if 'sortDefinition' in v['query']:
            order=v['query']['sortDefinition']['sort'][0]
            proto['OrderBy']=[{'Direction':1 if order['direction']=='Ascending' else 2,'Expression':convert(order['field'])}]
        single.update(projections=projections,prototypeQuery=proto)
    config["singleVisual"]=single
    return dict(pos,config=encode(config),filters="[]")


def build():
    sections=[]
    for i,name in enumerate(read(DEFINITION/'pages/pages.json')['pageOrder']):
        folder=DEFINITION/'pages'/name
        p=read(folder/'page.json')
        visuals=[legacy(read(v)) for v in sorted(folder.glob('visuals/*/visual.json'))]
        sections.append(dict(name=name,displayName=p['displayName'],ordinal=i,filters='[]',
                             config=encode(dict(objects=p['objects'])),displayOption=1,
                             width=p['width'],height=p['height'],visualContainers=visuals))
    base=read(DEFINITION/'report.json')
    config=dict(version='5.60',themeCollection={'baseTheme':dict(name='CY24SU10',version='5.60',type=2)},
                activeSectionIndex=0,defaultDrillFilterOtherVisuals=True,settings=base['settings'])
    config['settings']['exportDataMode']=1
    save(dest/REPORT.name/'report.json',dict(config=encode(config),sections=sections,filters='[]',resourcePackages=[],layoutOptimization=0))
    for file in (OUT/'StockSight.pbip',REPORT/'definition.pbir',MODEL/'definition.pbism',MODEL/'model.bim'):
        obj=read(file)
        if file.suffix=='.pbir':obj['version']='1.0'
        save(dest / ('StockSight Executive.pbip' if file.suffix == '.pbip' else file.relative_to(OUT)), obj)


if __name__=='__main__':
    build()
