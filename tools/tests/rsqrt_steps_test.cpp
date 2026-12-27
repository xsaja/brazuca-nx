// every mantissa and both parities of d: the game's length (d * 1/sqrt(d) after its two rounds) from different first estimates,
// against the 360's own (its table's estimate, then the same two rounds, fused)
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <cmath>
#include <immintrin.h>
#include <thread>
#include <vector>
#include <atomic>
#include "rex/ppc/vmx_est360.h"
static float F(uint32_t u){float f;memcpy(&f,&u,4);return f;} static uint32_t U(float f){uint32_t u;memcpy(&u,&f,4);return u;}
static float fma1(float a,float b,float c){return _mm_cvtss_f32(_mm_fmadd_ss(_mm_set_ss(a),_mm_set_ss(b),_mm_set_ss(c)));}
static float fnms(float a,float b,float c){return _mm_cvtss_f32(_mm_fnmadd_ss(_mm_set_ss(a),_mm_set_ss(b),_mm_set_ss(c)));} // c - a*b
// Arm's FRSQRTE (architecture's RecipSqrtEstimate, 8 bits)
static float frsqrte(float x){ uint32_t u=U(x); int e=(u>>23)&255; uint32_t m=u&0x7FFFFF; uint32_t a; // a: 128..511, units 1/512
  if(e&1) a=128+(m>>17) /* 0.25..0.5: exp odd (biased) -> even power */; else a=256+((m>>16)&0xFE)+0;
  // architecture: scaled = '01':frac<51:44> when exp<0>=='1'?...  integer form:
  uint32_t s = (e&1) ? (128+(m>>16)) >> 0 : 0; (void)s;
  uint32_t v; if(e&1){ v=(128u<<0)+(m>>16); v=128+((m>>16)&0x7F); } else v=256+((m>>16)&0x7F)*2;  // see check in main
  if(v<256) v=v*2+1; else { v=(v>>1)<<1; v=(v+1)*2; }
  uint32_t b=512; while((uint64_t)v*(b+1)*(b+1)<(1u<<28)) b++; uint32_t r=(b+1)/2;
  int re=(380-e)/2; return F((uint32_t(re)<<23)|((r&255)<<15)); }
static float rsqrts(float a,float b){ double p=double(a)*double(b); return float((3.0-p)*0.5); }
static float step(float d,float x){ return x*rsqrts(d*x,x); }
static float step2(float d,float x){ return x*rsqrts(x*x,d); }
static float G(float d,float x){ float s=x*x,h=x*0.5f; return fma1(h,fnms(d,s,1.0f),x); }
int main(){ // the estimate against the one of vmx: relative error under 1/256 everywhere
  double worst=0; for(uint32_t p=0;p<2;++p) for(uint32_t m=0;m<(1u<<23);m+=97){ float d=F((126+p)<<23|m); worst=fmax(worst,fabs(frsqrte(d)*sqrt((double)d)-1)); } printf("frsqrte worst relative error %g (1/256 = %g)\n",worst,1/256.0);
  const int N=9; const char* nm[N]={"now: 2 steps, G, G","1 step, G, G","0 steps, G, G","2 steps, G","1 step, G","2 steps, no G","0 steps, G, G, G","correct root","1 step (x*x), G, G"};
  std::atomic<uint64_t> sl[N]={},sx[N]={},nowl[N]={},nowx[N]={}; std::atomic<int> mx[N]={}; std::atomic<uint64_t> exact[N]={}; std::vector<std::thread> T;
  for(int t=0;t<8;++t) T.emplace_back([&,t]{ uint64_t a[N]={},b[N]={},c[N]={},g[N]={},ex[N]={}; int w[N]={};
    for(uint32_t q=t;q<(2u<<23);q+=8){ float d=F((126u<<23)+q); float e0=F(rex::ppc::vmx_est360::RsqrteLane(U(d))); float r=G(d,G(d,e0)),L=d*r;
      float e=frsqrte(d),s1=step(d,e),s2=step(d,s1); float g1=G(d,s2); float v[N]={G(d,g1),G(d,G(d,s1)),G(d,G(d,e)),g1,G(d,s1),s2,G(d,G(d,G(d,e))),0,G(d,G(d,step2(d,e)))}; float tr=float(sqrt((double)d));
      v[7]=float(1/sqrt((double)d));
      for(int i=0;i<N;++i){ float l=i==7?tr:d*v[i]; a[i]+=U(l)==U(L); b[i]+=U(v[i])==U(r); c[i]+=U(l)==U(d*v[0]); g[i]+=U(v[i])==U(v[0]); int k=abs(int(U(l))-int(U(tr))); if(k>w[i]) w[i]=k; ex[i]+=k==0; } }
    for(int i=0;i<N;++i){ sl[i]+=a[i]; sx[i]+=b[i]; nowl[i]+=c[i]; nowx[i]+=g[i]; exact[i]+=ex[i]; int o=mx[i]; while(w[i]>o&&!mx[i].compare_exchange_weak(o,w[i])); } });
  for(auto&t:T) t.join(); double n=double(2u<<23);
  printf("%-22s %9s %9s | %9s %9s | %9s worst ulp\n","","=360 len","=360 1/r","=now len","=now 1/r","=true len"); for(int i=0;i<N;++i) printf("%-22s %8.3f%% %8.3f%% | %8.3f%% %8.3f%% | %8.3f%% %d\n",nm[i],100*sl[i]/n,100*sx[i]/n,100*nowl[i]/n,100*nowx[i]/n,100*exact[i]/n,(int)mx[i]); }
