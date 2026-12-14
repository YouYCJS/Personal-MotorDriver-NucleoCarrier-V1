import sys; from pcbgrid import *
# 검산: 폭 0.25/0.5mm, 길이 40mm 직선과 45도 선
for w in (0.25,0.5,1.0):
  for ang in (0,45):
    h=0.05; n=900; im=Image.new('1',(n*SS,n*SS)); c,s=math.cos(math.radians(ang)),math.sin(math.radians(ang)); L=40/h if ang==0 else 40/h
    x0,y0=50,50; W=w/h/2; pts=[((x0+a*L*c-b*W*s)*SS-.5,(y0+a*L*s+b*W*c)*SS-.5) for a,b in ((0,-1),(1,-1),(1,1),(0,1))]
    ImageDraw.Draw(im).polygon(pts,fill=1); m=np.zeros((2,n,n),bool); m[0]=np.array(im,bool)[SS//2::SS,SS//2::SS]; N=Net(None,None,h,25,m)
    yy,xx=np.mgrid[:n,:n]; t=((xx-x0)*c+(yy-y0)*s)*h
    A=N.id[0][m[0]&(abs(t-5)<.15)]; B=N.id[0][m[0]&(abs(t-35)<.15)]; I=np.zeros(m.sum()); I[A]=1/len(A); I[B]-=1/len(B)
    v,k=cg(N.a,N.bb,N.g,I); R=v[A].mean()-v[B].mean(); print(w,ang,'R %.2f mohm, 이론 %.2f, 비 %.3f'%(R*1e3,rs(25)*30/w*1e3,R/(rs(25)*30/w)),k)
