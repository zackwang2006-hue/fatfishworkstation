"""B-face microphone solder tails, separately routed around the lower M2 fastener."""
from wire_geometry import rounded_wire
def mic_tails(target_u=3,diameter=.7):
 out=[]
 for k,u in enumerate([1.095,2.365,3.635,4.905]):
  edge=.1 if k<2 else 5.9;we=-1.5 if k%2==0 else -2.3
  fu=target_u+(-.4 if k<2 else .4);fw=-2.6 if k%2==0 else -3.4
  p=[(u,1.25,we),(u,.4,we),(edge,-2.3,we),(edge,-6.6,we),(fu,-10.5,fw),(fu,-12,fw)]
  s,r=rounded_wire(p,1.2,diameter);out.append((s,r))
 return out
