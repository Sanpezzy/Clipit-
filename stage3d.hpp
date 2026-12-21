#pragma once
// CLIPIT miniature stage. Orthographic ellipsoids, per-pixel normals and depth.
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdlib>
using namespace std;
constexpr int W=540,H=960;
struct V {
    float x,y,z;
    V operator+(V b)const{return {x+b.x,y+b.y,z+b.z};}
    V operator-(V b)const{return {x-b.x,y-b.y,z-b.z};}
    V operator*(float f)const{return {x*f,y*f,z*f};}
};
V rgb(int c){return {float(c>>16),float(c>>8&255),float(c&255)};}
V mix(V a,V b,float f){return a+(b-a)*f;}
float sat(float x){return clamp(x,0.f,1.f);}
float ease(float f){f=sat(f);return f*f*(3-2*f);}
float sq(float f){return f*f;}
float noise(unsigned x){x^=x>>16;x*=0x7feb352d;x^=x>>15;x*=0x846ca68b;x^=x>>16;return (x&65535)/65536.f;}
V image[H][W];
float depth[H][W];
unsigned char raw[H][W][3];
void glow(float x,float y,float r,V color){
    for(int j=max(0,int(y-r));j<min(H,int(y+r+1));j++)
    for(int i=max(0,int(x-r));i<min(W,int(x+r+1));i++){
        float a=sat(1-(sq(i-x)+sq(j-y))/(r*r));
        image[j][i]=image[j][i]+color*(a*a*a);
    }
}
void ball(V pos,float a,float b,float c,int hex,float angle=0,float emit=0,float gloss=.08f,float opacity=1){
    float co=cosf(angle),si=sinf(angle);
    float rx=sqrtf(sq(a*co)+sq(b*si)),ry=sqrtf(sq(b*co)+sq(a*si));
    V base=rgb(hex);
    for(int y=max(0,int(pos.y-ry));y<min(H,int(pos.y+ry+1));y++)
    for(int x=max(0,int(pos.x-rx));x<min(W,int(pos.x+rx+1));x++){
        float dx=x-pos.x,dy=y-pos.y,u=(dx*co+dy*si)/a,v=(dy*co-dx*si)/b;
        float q=1-u*u-v*v;
        if(q<=0)continue;
        float w=sqrtf(q),z=pos.z+c*w;
        if(z<depth[y][x])continue;
        depth[y][x]=z;
        float nx=u/a,ny=v/b,nz=w/c;
        float m=1/sqrtf(nx*nx+ny*ny+nz*nz);
        float X=(co*nx-si*ny)*m,Y=(si*nx+co*ny)*m,Z=nz*m;
        float sun=sat(.48f-.33f*X-.52f*Y+.33f*Z);
        float rim=sq(1-Z),warm=sat(.58f*X+.9f*Y-.28f*Z);
        float spec=sat(-.37f*X-.5f*Y+.782f*Z);
        spec=sq(sq(sq(sq(spec))));
        V col=base*(.32f+.71f*sun+emit)+V{6,6,19}*(1-sun)
          +V{255,218,171}*(gloss*spec)+V{124,67,22}*(warm*warm)
          +mix(V{117,155,255},V{255,144,58},sat(.48f+X*.55f+Y*.45f))*rim;
        image[y][x]=mix(image[y][x],col,opacity);
    }
}
void tube(V p,V q,float r,int col){
    int steps=1+int((abs(p.x-q.x)+abs(p.y-q.y)+abs(p.z-q.z))/(r*.62f));
    for(int i=0;i<=steps;i++)ball(mix(p,q,float(i)/steps),r,r,r,col);
}
constexpr int night=0x29193f,red=0xea2630,gold=0xffae34;
