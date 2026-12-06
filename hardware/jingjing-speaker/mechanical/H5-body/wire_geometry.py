"""Analytic C1 rounded polyline sweep in millimetres, with actual bundle diameter."""
import cadquery as cq,numpy as np,math
def rounded_wire(points,radius,diameter):
 p=np.array(points,dtype=float);edges=[];arcs=[];cuts=[None]*len(p)
 for i in range(1,len(p)-1):
  a=p[i]-p[i-1];a/=np.linalg.norm(a);b=p[i+1]-p[i];b/=np.linalg.norm(b)
  theta=math.acos(float(np.clip(a@b,-1,1)))
  if theta<1e-6:continue
  assert theta<math.pi-1e-5,'U-turn needs explicit intermediate points'
  d=radius*math.tan(theta/2);n=np.cross(a,b);n/=np.linalg.norm(n)
  first=p[i]-d*a;last=p[i]+d*b;centre=first+radius*np.cross(n,a)
  va=(first-centre)/radius;vb=(last-centre)/radius;mid=centre+radius*(va+vb)/np.linalg.norm(va+vb)
  cuts[i]=(first,mid,last,d,theta)
 for i in range(len(p)-1):
  a=p[i] if cuts[i] is None else cuts[i][2];b=p[i+1] if cuts[i+1] is None else cuts[i+1][0]
  orig=p[i+1]-p[i]
  assert np.dot(b-a,orig)>1e-6,('radius too large',i,a,b)
  edges.append(cq.Edge.makeLine(cq.Vector(*a),cq.Vector(*b)))
  if cuts[i+1] is not None:
   first,mid,last,d,theta=cuts[i+1]
   edges.append(cq.Edge.makeThreePointArc(cq.Vector(*first),cq.Vector(*mid),cq.Vector(*last)))
   arcs.append({'vertex':i+1,'radius_mm':radius,'angle_rad':theta,'tangent_start':first.tolist(),'midpoint':mid.tolist(),'tangent_end':last.tolist()})
 path=cq.Wire.assembleEdges(edges);direction=(p[1]-p[0])/np.linalg.norm(p[1]-p[0])
 profile=cq.Workplane(cq.Plane(origin=tuple(p[0]),normal=tuple(direction))).circle(diameter/2).val()
 solid=cq.Solid.sweep(profile,[],path,makeSolid=True,isFrenet=False)
 assert solid.isValid() and len(solid.Solids())==1
 return solid,{'control_points_mm':p.tolist(),'centreline_length_mm':path.Length(),'bundle_diameter_mm':diameter,'centreline_bend_radius_mm':radius,'inner_bundle_radius_mm':radius-diameter/2,'arcs':arcs,'status':'ROUTE_ALLOCATION_ACTUAL_CABLE_BEND_LIMIT_PENDING'}
