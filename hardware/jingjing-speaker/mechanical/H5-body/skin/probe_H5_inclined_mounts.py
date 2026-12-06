from pathlib import Path
import json,numpy as np,math
from mathutils import Vector
from mathutils.bvhtree import BVHTree
R=Path(__file__).resolve().parent;ns={'__file__':str(R/'probe_H5_mics.py')};exec(compile((R/'probe_H5_mics.py').read_text().split('rows=[]\nfor half')[0],str(R/'probe_H5_mics.py'),'exec'),ns);first=ns['first'];body=next(o for o in ns['chars']if o['source_object']=='Body');bt=next(t for n,t in ns['trees']if n=='Body');body.data.calc_loop_triangles();viscache={};rows=[]
lo=np.array([-.9,-5.6,-6.3]);hi=np.array([6.9,9.2,1.25]);local=np.array([[x,y,z]for x in[lo[0],hi[0]]for y in[lo[1],hi[1]]for z in[lo[2],hi[2]]]);faces=[(0,4,6,2),(1,3,7,5),(0,1,5,4),(2,6,7,3),(0,2,3,1),(4,5,7,6)]
def crossing(T):
 world=local@T[:3,:3].T+T[:3,3];tree=BVHTree.FromPolygons([Vector(p/1000)for p in world],faces);indices=sorted(set(i for i,j in bt.overlap(tree)));visible=[]
 for i in indices:
  if i not in viscache:
   p=[body.data.vertices[j].co for j in body.data.loop_triangles[i].vertices];c=sum(p,Vector())/3;n=(p[1]-p[0]).cross(p[2]-p[0]).normalized();seen=False
   for sign in[-1,1]:
    hit=bt.ray_cast(c+n*sign*.1,-n*sign,.1001);seen|=hit[0]is not None and(hit[0]-c).length<.0002
   viscache[i]=seen
  if viscache[i]:visible.append(i)
 return indices,visible
for half in[22,23,24,25,26,27,28]:
 for z in[208,210,212,214,216,218,220]:
  for yaw in[0,20,35,50]:
   for tilt in[15,30,45]:
    for depth in[5.5,6.5,7.5]:
     pair=[];outside=0
     for side in[-1,1]:
      h=first([half*side,-100,z],[0,1,0],source='Body')
      if not h:break
      P=np.array(h['point_mm']);t=math.radians(tilt);a=math.radians(yaw);w=np.array([side*math.sin(a)*math.cos(t),-math.cos(a)*math.cos(t),math.sin(t)]);u=np.array([math.cos(a),side*math.sin(a),0]);v=np.cross(w,u);T=np.eye(4);T[:3,:3]=np.stack([u,v,w],axis=1);T[:3,3]=P-w*depth-u*3-v*5.125;total,vis=crossing(T);outside+=len(vis);pair.append({'side':'left'if side<0 else'right','port_world_mm':P.tolist(),'outward_axis':w.tolist(),'source_surface_normal':h['normal'],'board_local_to_world':T.tolist(),'actual_microphone_top_port_world_mm':(P-w*(depth-1.1)).tolist(),'assembled_top_port_world_mm':(P-w*(depth-1.25)).tolist(),'straight_duct_length_mm':depth-1.1,'assembled_straight_air_path_mm':depth-1.25,'body_triangle_intersections':len(total),'potential_visible_Body_triangle_indices':vis})
     if len(pair)<2:continue
     spacing=float(np.linalg.norm(np.array(pair[0]['actual_microphone_top_port_world_mm'])-pair[1]['actual_microphone_top_port_world_mm']))
     if spacing<40 or spacing>51:continue
     if outside>0:continue
     minclear=50.
     for p in pair:
      P=np.array(p['port_world_mm']);w=np.array(p['outward_axis']);T=np.array(p['board_local_to_world']);n=np.array(p['source_surface_normal']);n=n if n[1]<0 else-n;dirs=[('forward',np.array([0,-1,0.])),('normal',n),('duct_axis',w)]
      for axisname,axis,bu,bv in[('world',np.array([0,-1,0.]),np.array([1,0,0]),np.array([0,0,1])),('duct',w,T[:3,0],T[:3,1])]:
       for angle in[15,30]:
        for az in range(0,360,45):
         aa=math.radians(angle);az=math.radians(az);dirs.append((axisname+str(angle),axis*math.cos(aa)+(bu*math.cos(az)+bv*math.sin(az))*math.sin(aa)))
      hits=[]
      for name,d in dirs:
       d=d/np.linalg.norm(d);h=first(P+d*.05,d,.05);hits.append({'direction':name,'axis':d.tolist(),'hit':h})
      p['outward_rays']=hits;p['minimum_clearance']=min([h['hit']['distance_mm']+.05 for h in hits if h['hit']],default=50.);minclear=min(minclear,p['minimum_clearance'])
     rows.append({'half':half,'z':z,'yaw':yaw,'tilt':tilt,'depth':depth,'spacing':spacing,'minimum_clearance':minclear,'external_crossed_triangles':outside,'placements':pair})
rows.sort(key=lambda a:(a['minimum_clearance']<10,a['depth'],-a['minimum_clearance']));(R/'evidence/H5-inclined-tight-mount-probes.json').write_text(json.dumps({'status':'ACTUAL_TRIANGLE_AND_MULTICONE_SCREEN_NEW_TIGHT_MOUNT','local_box':[lo.tolist(),hi.tolist()],'candidates':rows},indent=2));print(json.dumps([{k:v for k,v in r.items()if k!='placements'}for r in rows[:15]],indent=2))
