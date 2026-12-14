"""닫힌 고리: 칩 몸통을 끊지 않고 가운데 가지에 전압을 넣어 1A 로 맞춤 (열린 틈의 빠진 전류 조각이 GND 면 값에 섞이지 않게)"""
from peec import *
def load(pb): B=pcbnew.LoadBoard(pb); return {n:raster(B,n,.05) for n in ('GND','/12V_BK','+5V')}
def emf(p,br,f=1e8):
    w=2*math.pi*f; rsq=math.sqrt(math.pi*f*MU*RHO25*1.15); m=len(p.a); Z=1j*w*p.L; Z[np.arange(m),np.arange(m)]+=np.r_[np.full(p.nh,rsq),np.full(m-p.nh,1e-3)]
    A=np.zeros((m,p.n)); A[np.arange(m),p.a]+=1; A[np.arange(m),p.b]-=1; E=np.zeros(m); E[br]=1.; Y=np.linalg.solve(Z,np.c_[A,E]); YE=Y[:,-1]; Y=Y[:,:-1]; Yn=A.T@Y; J=-A.T@YE
    c=p.comp(np.arange(p.n),p.n); keep=np.ones(p.n,bool)
    for k in np.unique(c): keep[np.nonzero(c==k)[0][0]]=False
    V=np.zeros(p.n,complex); V[keep]=np.linalg.solve(Yn[np.ix_(keep,keep)],J[keep]); cur=Y@V+YE; I=cur[br].sum(); p.V=V/I; z=1/I; return z.imag/w,z.real,cur/I
def run(M,box,vin,cap,ic,h,hs=None):
    x0,y0,x1,y1=box; nx,ny=round((x1-x0)/h),round((y1-y0)/h); X=x0+(np.arange(nx)+.5)*h; Y=y0+(np.arange(ny)+.5)*h; yy,xx=(Y/.05).astype(int),(X/.05).astype(int)
    g=M['GND'][0][:,yy][:,:,xx]; v=M[vin][0][:,yy][:,:,xx]; top=g[0]+2*v[0]; bot=g[1].astype(int); body=np.zeros((ny,nx),int); vt=[]
    bx=lambda b:(np.nonzero((Y>b[1])&(Y<b[3]))[0],np.nonzero((X>b[0])&(X<b[2]))[0]); e=max(1,round(.5/h))
    for n_,(cb,vert) in enumerate(cap):
        iy,ix=bx(cb); body[np.ix_(iy,ix)]=10+n_
        for y in (list(iy[:e])+list(iy[-e:]) if vert else iy):
            for x in (ix if vert else list(ix[:e])+list(ix[-e:])): vt.append((0,2,y,x,h/4))
    iy,ix=bx(ic['box']); body[np.ix_(iy,ix)]=4; mid=(ic['box'][0]+ic['box'][2])/2; k0=ix[X[ix]<mid][-1]
    for pin in ic['pins']:
        a,b=bx(pin)
        for y in a:
            for x in b:
                if body[y,x]: vt.append((0,2,y,x,h/4))
    for hx,hy,dr in (hs if hs is not None else M['GND'][1]):
        if x0<hx<x1 and y0<hy<y1: vt.append((0,1,int((hy-y0)/h),int((hx-x0)/h),dr/2))
    s=set(); vt=[q for q in vt if not ((q[0],q[1],int(q[2]),int(q[3])) in s or s.add((q[0],q[1],int(q[2]),int(q[3]))))]
    p=Peec([(0.,top),(-1.6,bot),(.5,body)],vt,h); P=p.P; br=np.nonzero((P[:,0]==0)&(P[:,1]==2)&np.isin(P[:,2],iy)&(P[:,3]==k0))[0]
    L,R,cur=emf(p,br); gb=p.id[1]; f=lambda k:np.nanmean(np.where(k>=0,p.V[k],np.nan)); w=2*math.pi*1e8; m=p.moment(cur)
    return dict(x=round(float(abs(f(gb[:,1])-f(gb[:,-2])))/w*1e9,4),y=round(float(abs(f(gb[1])-f(gb[-2])))/w*1e9,4),L=round(L*1e9,2),m=round(float(np.linalg.norm(abs(m)))*1e6,2))
