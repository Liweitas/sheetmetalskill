"""Rectangular-lid operation order from measured native flat bend lines, not native IDs."""
import copy,math

def plan(bends,tolerance_mm=1e-4,outline_spans_xy=None):
 if len(bends)!=4:raise ValueError('long-first rectangular lid requires exactly four native bends')
 rows=[]
 for b in bends:
  a,z=b['flat_line_mm'];length=math.dist(a,z)
  if length<=tolerance_mm:raise ValueError('nonzero native fold line required')
  axis=0 if abs(z[0]-a[0])>=abs(z[1]-a[1]) else 1
  if min(abs(z[0]-a[0]),abs(z[1]-a[1]))>tolerance_mm:raise ValueError('rectangular adapter requires axial native fold lines')
  rows.append((length,axis,[(a[i]+z[i])/2 for i in range(2)],b))
 first_axis=None
 if outline_spans_xy is not None:
  if len(outline_spans_xy)!=2 or min(outline_spans_xy)<=0:raise ValueError('positive measured outline spans required')
  first_axis=0 if outline_spans_xy[0]>=outline_spans_xy[1] else 1
 rows.sort(key=lambda r:((r[1]!=first_axis) if first_axis is not None else -round(r[0]/tolerance_mm),r[1],r[2][1],r[2][0]))
 if abs(rows[0][0]-rows[1][0])>tolerance_mm or abs(rows[2][0]-rows[3][0])>tolerance_mm or rows[0][1]!=rows[1][1] or rows[2][1]!=rows[3][1] or rows[0][1]==rows[2][1]:raise ValueError('two equal opposite pairs required; use separate geometry adapter')
 equal=abs(outline_spans_xy[0]-outline_spans_xy[1])<=tolerance_mm if outline_spans_xy is not None else abs(rows[0][0]-rows[3][0])<=tolerance_mm
 out=[]
 for i,(length,axis,mid,b)in enumerate(rows,1):
  r=copy.deepcopy(b);r.update(native_id=b.get('native_id',b.get('id')),id='B'+str(i),operation_sequence=i,fold_group='equal_axis_pair_'+str(axis) if equal else 'long' if i<=2 else 'short',measured_fold_line_length_mm=length,fold_order_policy='long_first',equal_side_lengths=equal);out.append(r)
 return out
