"""Declared point-grid Gaussian abstraction; deterministic stable-ID optimal tie policy."""
import numpy as np,math

def simulate(n,runs,seed,sigma=.4,dt=None,horizon=24):
 rng=np.random.default_rng(seed);temp=np.full((runs,n),16.);occ=np.ones((runs,n),bool);mode=np.full((runs,n),2);energy=np.zeros(runs);discomfort=np.zeros(runs);budget=np.zeros(runs,bool);comfort=np.zeros(runs,bool);clipped=0
 for t in range(horizon):
  comfy=temp>=21;cold=temp<18;eligible=occ&~comfy
  # Source utility Math.round(100-4*T); retained effects first and IDs break optimal ties by declared policy.
  utility=np.floor(100-4*temp+.5)
  key=-utility*10+(mode!=0)+np.arange(n)[None,:]/(n+1)*.5
  order=np.argsort(np.where(eligible,key,np.inf),axis=1)
  for j in range(min(2,n)):
   ids=order[:,j];yes=eligible[np.arange(runs),ids];mode[np.arange(runs)[yes],ids[yes]]=0
  mode=np.where(~occ&cold,1,np.where((mode==0)&~comfy,0,2))
  power=np.where(mode==0,1,np.where(mode==1,.5,0));budget|=(mode==0).sum(axis=1)>2;energy+=power.sum(axis=1);discomfort+=(occ&cold).sum(axis=1)
  new=temp-.08*(temp-5)+2.5*power+rng.normal(0,sigma,(runs,n));clipped+=int(((new<6)|(new>36)).sum());temp=np.clip(new,6,36)
  if dt is not None:temp=6+dt*np.floor((temp-6)/dt+.5)
  u=rng.random((runs,n));occ=np.where(occ,u>=.08,u<.25)
  if t<8:comfort|=(temp>=21).all(axis=1)
 return {'SH1':budget,'SH2':energy,'SH3':discomfort,'SH4':comfort},clipped

def gaussian_row(t,power,dt,sigma):
 points=np.arange(6,36+dt/2,dt);mean=t-.08*(t-5)+2.5*power
 if sigma==0:
  row=np.zeros(len(points));row[int(np.clip(math.floor((mean-6)/dt+.5),0,len(points)-1))]=1.;return row
 cdf=lambda x:.5*math.erfc(-(x-mean)/(sigma*math.sqrt(2)))
 edges=[-math.inf]+list(points[:-1]+dt/2)+[math.inf]
 row=np.array([cdf(b)-cdf(a) for a,b in zip(edges,edges[1:])]);return row
