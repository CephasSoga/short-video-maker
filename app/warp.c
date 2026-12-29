// Fast per-pixel camera move + caption blending. Built as a small DLL so the app needs no big graphics library.
#include <stdint.h>
#include <stddef.h>
#include <math.h>
#ifdef _WIN32
#define API __declspec(dllexport)
#else
#define API
#endif
static inline float cl(float v,float a,float b){return v<a?a:(v>b?b:v);}
// src: sw*sh RGB, dep: dw*dh bytes (255 = near). Output rows y0..y1 of w*h RGB.
// zoom: overall magnification; px,py: camera pan (fraction of size); ax,ay: parallax shift by depth; az: extra zoom of near things; rot: radians
API void warp(const uint8_t*src,int sw,int sh,const uint8_t*dep,int dw,int dh,uint8_t*dst,int w,int h,int y0,int y1,
              float zoom,float px,float py,float ax,float ay,float az,float rot){
  float cs=cosf(rot),sn=sinf(rot),asp=(float)w/h;
  for(int y=y0;y<y1;y++){
    uint8_t*o=dst+(size_t)y*w*3;
    for(int x=0;x<w;x++){
      float u=((x+.5f)/w-.5f),v=((y+.5f)/h-.5f);
      float ur=u*cs-v*sn/asp, vr=u*sn*asp+v*cs; u=ur; v=vr;
      float d=.5f,su=0,sv=0;
      for(int k=0;k<3;k++){
        float iz=1.f/(zoom+(d-.5f)*az);
        su=u*iz+px+(d-.5f)*ax+.5f; sv=v*iz+py+(d-.5f)*ay+.5f;
        float fx=cl(su,0,1)*(dw-1),fy=cl(sv,0,1)*(dh-1); int ix=(int)fx,iy=(int)fy;
        int ix1=ix<dw-1?ix+1:ix,iy1=iy<dh-1?iy+1:iy; fx-=ix;fy-=iy;
        float a=dep[iy*dw+ix]*(1-fx)+dep[iy*dw+ix1]*fx,b=dep[iy1*dw+ix]*(1-fx)+dep[iy1*dw+ix1]*fx;
        d=(a*(1-fy)+b*fy)*(1.f/255);
      }
      float fx=cl(su*sw-.5f,0,sw-1.001f),fy=cl(sv*sh-.5f,0,sh-1.001f);
      int ix=(int)fx,iy=(int)fy; int wx=(int)((fx-ix)*256),wy=(int)((fy-iy)*256);
      const uint8_t*p=src+((size_t)iy*sw+ix)*3,*q=p+(size_t)sw*3;
      for(int c=0;c<3;c++){
        int a=p[c]*(256-wx)+p[c+3]*wx,b=q[c]*(256-wx)+q[c+3]*wx;
        o[c]=(uint8_t)((a*(256-wy)+b*wy+32768)>>16);
      }
      o+=3;
    }
  }
}
API void mix(uint8_t*a,const uint8_t*b,int n,int t){ // a = a*(256-t)+b*t
  for(int i=0;i<n;i++) a[i]=(uint8_t)((a[i]*(256-t)+b[i]*t+128)>>8);
}
API void blend(uint8_t*f,int w,int h,const uint8_t*rgba,int ow,int oh,int x0,int y0,int alpha){
  for(int y=0;y<oh;y++){ int Y=y+y0; if(Y<0||Y>=h)continue;
    for(int x=0;x<ow;x++){ int X=x+x0; if(X<0||X>=w)continue;
      const uint8_t*s=rgba+((size_t)y*ow+x)*4; int a=s[3]*alpha>>8; if(!a)continue; a+=a>>7;
      uint8_t*d=f+((size_t)Y*w+X)*3;
      for(int c=0;c<3;c++) d[c]=(uint8_t)((d[c]*(256-a)+s[c]*a)>>8);
    }}
}
