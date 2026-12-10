// Glass Ceiling wrapper proof: dlopen the built .so, check identity,
// 77 params / 24 programs / initialDelay, exact one-step preset moves
// for a data-wheel click (+0.01 of range) and a Q-Link event (1/128)
// in both directions over the whole list, dynamic preset name, chunk
// round-trip, and a loud render inside the ceiling with live meters.
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <math.h>
#include <dlfcn.h>
typedef intptr_t (*dispatcher_t)(void*,int,int,intptr_t,void*,float);
typedef void (*setparam_t)(void*,int,float);
typedef float (*getparam_t)(void*,int);
typedef void (*process_t)(void*,float**,float**,int);
typedef struct{int32_t magic;dispatcher_t dispatcher;void*process;setparam_t setParameter;getparam_t getParameter;
 int32_t numPrograms,numParams,numInputs,numOutputs;int32_t flags;intptr_t r1,r2;int32_t initialDelay,realQ,offQ;
 float ioRatio;void*object;void*user;int32_t uniqueID,version;process_t processReplacing;void*processDouble;char future[56];} AEffect;
static intptr_t hostCb(void*f,int op,int i,intptr_t v,void*p,float o){(void)f;(void)i;(void)v;(void)p;(void)o;if(op==1)return 2400;return 0;}
static AEffect*fx;
static int preset(void){return (int)lroundf(fx->getParameter(fx,0)*23.0f);}
static int fails=0;
static void check(int ok,const char*what){ if(!ok){printf("FAIL %s\n",what);fails++;} }
int main(int argc,char**argv){
 (void)argc;
 void*h=dlopen(argv[1],RTLD_NOW); if(!h){printf("dlopen %s\n",dlerror());return 1;}
 void*(*entry)(void*)=(void*(*)(void*))dlsym(h,"VSTPluginMain");
 fx=(AEffect*)entry((void*)hostCb);
 fx->dispatcher(fx,0,0,0,0,0);
 char name[64]={0},vendor[64]={0};
 fx->dispatcher(fx,45,0,0,name,0); fx->dispatcher(fx,47,0,0,vendor,0);
 printf("uid=0x%x version=%d params=%d programs=%d in=%d out=%d initialDelay=%d name='%s' vendor='%s'\n",
  fx->uniqueID,fx->version,fx->numParams,fx->numPrograms,fx->numInputs,fx->numOutputs,fx->initialDelay,name,vendor);
 check(fx->numParams==77&&fx->numPrograms==24&&fx->initialDelay==300,"surface");
 fx->dispatcher(fx,10,0,0,0,44100.0f); fx->dispatcher(fx,11,0,128,0,0); fx->dispatcher(fx,12,0,1,0,0);
 // program names + dynamic display
 for(int i=0;i<24;i++){ char pn[64]={0}; fx->dispatcher(fx,29,i,0,pn,0);
   if(i<2||i==23) printf("program %d '%s'\n",i,pn); check(pn[0]!=0,"program name"); }
 fx->dispatcher(fx,2,0,0,0,0);
 char disp[64]={0}; fx->dispatcher(fx,7,0,0,disp,0);
 printf("preset dynamic display '%s'\n",disp);
 check(!strcmp(disp,"01  CLEAN MASTER"),"dynamic display");
 // exact one-step: wheel 0.01 and Q-Link 1/128, full list both ways.
 // The host sends current+delta each click (MPC behaviour).
 const char*labels[2]={"wheel +0.01","qlink 1/128"};
 float deltas[2]={0.01f,1.0f/128.0f};
 for(int d=0;d<2;d++){
   fx->dispatcher(fx,2,0,0,0,0); int bad=0;
   for(int i=1;i<=23;i++){ float cur=fx->getParameter(fx,0);
     float n=cur+deltas[d]; if(n>1)n=1; fx->setParameter(fx,0,n);
     if(preset()!=i){bad++;printf("  %s up to %d got %d\n",labels[d],i,preset());} }
   fx->setParameter(fx,0,1.0f); if(preset()!=23)bad++;
   for(int i=22;i>=0;i--){ float cur=fx->getParameter(fx,0);
     float n=cur-deltas[d]; if(n<0)n=0; fx->setParameter(fx,0,n);
     if(preset()!=i){bad++;printf("  %s down to %d got %d\n",labels[d],i,preset());} }
   fx->setParameter(fx,0,0.0f); if(preset()!=0)bad++;
   printf("%s: 23 up + 23 down, %d bad, ends stay put\n",labels[d],bad);
   check(bad==0,"one-step");
 }
 // STOP toggle on param 0 (far end and straight back) keeps edits
 fx->dispatcher(fx,2,0,5,0,0); fx->setParameter(fx,1,0.5f);
 float g=fx->getParameter(fx,1);
 fx->setParameter(fx,0,1.0f); fx->setParameter(fx,0,5.0f/23.0f);
 check(preset()==5&&fabsf(fx->getParameter(fx,1)-g)<1e-6,"stop toggle keeps edits");
 printf("STOP toggle pair on param 0: preset/edit kept\n");
 // chunk round-trip
 void*chunk=0; intptr_t len=fx->dispatcher(fx,23,0,0,&chunk,0);
 char saved[8192]; memcpy(saved,chunk,len);
 fx->dispatcher(fx,2,0,0,0,0);
 fx->dispatcher(fx,24,0,len,saved,0);
 void*chunk2=0; intptr_t len2=fx->dispatcher(fx,23,0,0,&chunk2,0);
 printf("chunk %d bytes, round-trip identical=%d preset=%d\n",(int)len,
   len==len2&&!memcmp(saved,chunk2,len),preset());
 check(len==len2&&!memcmp(saved,chunk2,len)&&preset()==5,"chunk");
 // loud render, program 0, ceiling -1 dB = 0.8913
 fx->dispatcher(fx,2,0,0,0,0); fx->setParameter(fx,1,1.0f); /* gain +18 */
 static float L[128],R[128],IL[128],IR[128];
 float*outs[2]={L,R},*ins[2]={IL,IR};
 double pk=0,s=0; long n=0; int finite=1; unsigned rng=12345;
 for(int b=0;b<700;b++){
   for(int i=0;i<128;i++){ rng=rng*1664525u+1013904223u;
     double t=(b*128+i)/44100.0;
     double x=0.6*sin(6.2831853*50*t)+0.5*(((rng>>9)&0xffff)/32768.0-1.0);
     IL[i]=(float)x; IR[i]=(float)(x*0.9); }
   fx->processReplacing(fx,ins,outs,128);
   for(int i=0;i<128;i++){ if(!isfinite(L[i])||!isfinite(R[i]))finite=0;
     if(fabs(L[i])>pk)pk=fabs(L[i]); if(fabs(R[i])>pk)pk=fabs(R[i]);
     s+=(double)L[i]*L[i]+(double)R[i]*R[i]; n+=2; } }
 printf("render gain+18: peak=%.5f (ceiling 0.89125) rms=%.5f finite=%d\n",pk,sqrt(s/n),finite);
 check(pk<=0.8913&&finite&&pk>0.7,"render ceiling");
 const char*mn[8]={"GR","LUFS","TP","Peak","Loss","Dist","AdaptiveGR","BassGR"};
 printf("meters:"); for(int i=0;i<8;i++){ char d2[64]={0};
   fx->dispatcher(fx,7,21+i,0,d2,0); printf(" %s=%s(norm %.3f)",mn[i],d2,fx->getParameter(fx,21+i)); }
 printf("\nscope_47 norm=%.3f initialDelay=%d\n",fx->getParameter(fx,76),fx->initialDelay);
 check(fx->getParameter(fx,76)>0.2,"scope live");
 fx->dispatcher(fx,1,0,0,0,0);
 printf(fails?"PROOF FAILED %d\n":"PROOF PASSED\n",fails);
 return fails?1:0;
}
