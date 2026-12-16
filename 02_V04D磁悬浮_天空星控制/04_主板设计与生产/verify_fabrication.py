"""Independently extract copper connectivity from the shipped RS-274X and PTH files."""
import csv, json, math, re, sys, zipfile
from collections import defaultdict, Counter
from itertools import groupby
from pathlib import Path
OUT=Path(__file__).resolve().parent
sys.path.insert(0,str(OUT.parent/'cam_tools'))
from shapely.geometry import Point, Polygon, LineString, box
from shapely.ops import unary_union
from shapely.strtree import STRtree
from gerbonara import GerberFile, ExcellonFile
from gerbonara.graphic_objects import Flash, Line, Region
from gerbonara.apertures import CircleAperture, RectangleAperture
from gerbonara.utils import MM
def copper_obj(o):
 if isinstance(o,Region):
  assert not any(o.arc_centers or [])
  p=Polygon(o.outline);return p if p.is_valid else p.buffer(0)
 if isinstance(o,Line):
  assert isinstance(o.aperture,CircleAperture)
  return LineString([(o.x1,o.y1),(o.x2,o.y2)]).buffer(o.aperture.diameter/2,quad_segs=32)
 assert isinstance(o,Flash)
 a=o.aperture
 if isinstance(a,CircleAperture):return Point(o.x,o.y).buffer(a.diameter/2,quad_segs=32)
 assert isinstance(a,RectangleAperture)
 return box(o.x-a.w/2,o.y-a.h/2,o.x+a.w/2,o.y+a.h/2)
layers=['Gerber_TopLayer.GTL','Gerber_InnerLayer1.G1','Gerber_InnerLayer2.G2','Gerber_BottomLayer.GBL']
native = sys.argv[1:] == ['--native']
archive = 'Gerber_Maglev_Ring4_V04D_NATIVE.zip' if native else 'Gerber_Maglev_Ring4_V04D.zip'
with zipfile.ZipFile(OUT/archive) as z:
 layers_cu=[]
 for name in layers:
  g=GerberFile.from_string(z.read(name).decode()); copper=Polygon()
  for dark,objs in groupby(g.objects,key=lambda o:o.polarity_dark):
   shapes=unary_union([copper_obj(o) for o in objs])
   copper=copper.union(shapes) if dark else copper.difference(shapes)
  layers_cu.append(list(copper.geoms) if copper.geom_type=='MultiPolygon' else [copper])
 drills=[]
 for nm in ['Drill_PTH_Through.DRL','Drill_PTH_Through_Via.DRL']:
  d=ExcellonFile.from_string(z.read(nm).decode())
  holes=[(o.x,o.y,o.tool.diameter) for o in d.objects]
  if nm.endswith('_Via.DRL'):
   assert len(holes)==201 and set(holes).issubset(drills)
  else:drills=holes
 assert len(drills)==277
 source_z=next((OUT.parent/'Maglev_Ring4_V04B'/'Bound_20261119'/'V04C').glob('Gerber*.zip'))
 with zipfile.ZipFile(source_z) as orig:
  assert set(orig.namelist())==set(z.namelist())
  different=[name for name in z.namelist() if z.read(name)!=orig.read(name)]
  if native:
   for name in z.namelist():
    if name.endswith('.DRL'):
     def drill_objects(source):
      parsed=ExcellonFile.from_string(source.read(name).decode())
      return sorted((o.x,o.y,o.tool.diameter) for o in parsed.objects)
     assert drill_objects(z)==drill_objects(orig),name
 if not native:
  assert set(different)=={layers[0],layers[1],'Gerber_TopSilkscreenLayer.GTO'}
trees=[STRtree(polys) for polys in layers_cu]
def pieces(x,y):
 p=Point(x,y);return [(layer,int(i)) for layer,tree in enumerate(trees) for i in tree.query(p,predicate='intersects')]
parent={}
def find(k):
 if k not in parent:parent[k]=k
 if parent[k]!=k:parent[k]=find(parent[k])
 return parent[k]
for x,y,d in drills:
 nodes=pieces(x,y);assert len(nodes)==4,(x,y,nodes)
 for other in nodes[1:]:parent[find(other)]=find(nodes[0])
base=OUT.parent/'Maglev_Ring4_V04B'/'Bound_20261119'/'V04C'
def maps(b):
 pins={};attrs={}
 for q in b['shape']:
  if not q.startswith('LIB~'):continue
  h,*items=q.split('#@$');a=h.split('~');ref=a[6][5:];f=a[3].rstrip('`').split('`');attrs[ref]=dict(zip(f[::2],f[1::2]))
  for i in items:
   v=i.split('~')
   if v[0]=='PAD':pins[ref+'.'+v[8]]=(float(v[2])*.254,-float(v[3])*.254,v[7])
 return pins,attrs
board=json.loads(next((OUT/'EDA').glob('PCB*.json')).read_text(encoding='utf8'))
pins,attrs=maps(board)
oldpins,_=maps(json.loads(next(base.glob('Maglev*.json')).read_text(encoding='utf8')))
isolated=['U'+str(i)+'.7' for i in range(1,5)]
assert pins.keys()==oldpins.keys() and len(pins)==270
assert sorted(k for k in pins if pins[k]!=oldpins[k])==isolated
buckets=defaultdict(set);nets=defaultdict(set);gaps={}
for k,(x,y,net) in pins.items():
 n=[v for v in pieces(x,y) if v[0]==0];assert len(n)==1,k
 root=find(n[0]);net=net or k
 buckets[root].add(net);nets[net].add(root)
 if k in isolated:
  island=layers_cu[0][n[0][1]]
  assert abs(island.area-.675)<.001,(k,island.area)
  gaps[k]=round(min(island.distance(g) for j,g in enumerate(layers_cu[0]) if j!=n[0][1]),5)
shorts=[sorted(v) for v in buckets.values() if len(v)>1]
opens={k:len(v) for k,v in nets.items() if len(v)>1}
schem=json.loads(next((OUT/'EDA').glob('SCH*.json')).read_text(encoding='utf8'))
schpins={};schparts={}
for sheet in schem['schematics']:
 shapes=sheet['dataStr']['shape'];labels={};wires={};no=set()
 for line in shapes:
  v=line.split('~')
  if v[0]=='W':
   xy=list(map(float,v[1].split()));a,b=tuple(xy[:2]),tuple(xy[-2:]);wires[a]=b;wires[b]=a
  if v[0]=='N':labels[tuple(map(float,v[1:3]))]=v[5]
  if v[0]=='O':no.add(tuple(map(float,v[1:3])))
 for line in shapes:
  if not line.startswith('LIB~'):continue
  header,*sub=line.split('#@$');v=header.split('~');ref=v[6][5:];f=v[3].rstrip('`').split('`');schparts[ref]=dict(zip(f[::2],f[1::2]))
  for q in sub:
   if not q.startswith('P~'):continue
   cfg,dot,*_=q.split('^^');pos=tuple(map(float,dot.split('~')));pin=cfg.split('~')[3]
   schpins[ref+'.'+pin]='' if pos in no else labels[wires[pos]]
assert schpins=={k:v[2] for k,v in pins.items()}
with (OUT/'BOM_V04D_ALL.csv').open(encoding='utf-8-sig') as f: bom=list(csv.DictReader(f))
for row in bom:
 for k in ('Supplier Part','Manufacturer Part','Manufacturer'):
  ref=row['Designator'];assert row[k]==attrs[ref][k]==schparts[ref][k],(ref,k)
with (OUT/'CPL_V04D_CAD.csv').open(encoding='utf-8-sig') as f:cpl=list(csv.DictReader(f))
assert len(cpl)==len(bom)==len(attrs)==89 and {v['Designator'] for v in cpl}==set(attrs)
def center(q):
 a=q.split('#@$')[0].split('~');return a[6][5:],(float(a[1])*.254,-float(a[2])*.254)
xy=dict(center(q) for q in board['shape'] if q.startswith('LIB~'))
for row in cpl:
 assert row['Layer']=='T' and math.dist(xy[row['Designator']],(float(row['Mid X']),float(row['Mid Y'])))<.001
report=dict(copper_shorts=shorts,broken_nets=opens,pin7_top_gap_mm=gaps,pin7_contact_area_mm2=.675,
            pcb_schematic_pin_agreements=len(pins),BOM_CPL_agreements=len(bom),board_nets=len(nets)-4,plated_holes=len(drills),
            modified_fabrication_layers=different,mounting=dict(Counter(r['Mounting'] for r in bom)))
print(json.dumps(report,indent=2))
assert not shorts and not opens and min(gaps.values())>=.199
report['archive']=archive
if native:
 report['files_differing_including_headers']=report.pop('modified_fabrication_layers')
(OUT/('CAM_native_verification.json' if native else 'CAM_verification.json')).write_text(json.dumps(report,indent=2),encoding='utf8')

