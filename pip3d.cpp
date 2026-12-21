#include "stage3d.hpp"
void sea(float t,float b){
    for(int y=0;y<H;y++){
        V sky=mix(rgb(0x101543),rgb(0x925393),ease(y/668.f));
        sky=mix(sky,rgb(0xffac78),ease((y-460)/228.f));
        V water=mix(rgb(0x326789),rgb(0x071632),ease((y-673)/259.f));
        for(int x=0;x<W;x++){
            depth[y][x]=-1e5;
            image[y][x]=y<675?sky:water;
        }
    }
    glow(365,624,330,{78,49,18});
    for(int i=0;i<165;i++){
        float x=noise(i)*540,y=noise(i+444)*570;
        glow(x,y,1+noise(i+53)*5,V{160,171,222}*(.6f+.4f*sinf(t*3+i)));
    }
    for(int i=0;i<45;i++){
        float x=fmodf(i*137+t*(2+i%3),870)-160,y=420+noise(i)*240;
        ball({x,y,-800},140,9+noise(i)*19,12,0x5c4881,.03f,0,0,.21f);
    }
    for(int k=0;k<26;k++){
        float y=675+.47f*k*k;
        for(int i=0;i<16;i++){
            float x=fmodf(i*43+k*137+t*19,680)-70;
            float wave=sinf(t*2+x*.024f+k);
            ball({x,y+wave*k*.55f,-680.f+k},29+k*1.3f,1+.6f*k,6,
                i%5==0?0x327999:0x153551,.1f*wave,0,.16f);
            if(abs(x-355)<24+noise(i*k)*76)
                glow(x,y+wave*k*.55f,6+noise(i)*12,{139,72,22});
        }
    }
    // Fishing vessel and its warm cabin lights.
    float x=425-320*ease((b-1)/4),y=734+8*sinf(2.8f*t),r=.14f*sinf(t*2);
    ball({x,y,-220},65,20,17,0xb32a31,r);
    ball({x,y-10,-211},68,6,7,0xffda99,r);
    ball({x,y-26,-221},34,22,24,0xb15b30,r);
    tube({x,y-38,-222},{x+9*sinf(t),y-91,-222},2,night);
    for(int i=-1;i<=1;i++){
        ball({x+i*16,y-29+i*16*r,-190},6,8,5,0xffc04b,r,1);
        glow(x+16*i,y-29,32,{54,30,4});
    }
    for(int i=0;i<18;i++)ball({x-66+i*8,y+11+4*sinf(t*4+i),-175},10,4,4,0x8cc9d7);
    for(int j:{-1,1}){
        float a=270+j*273;
        ball({a,422,-110},26,790,25,0x6d3023,0,0,.5f);
        for(int i=0;i<5;i++)ball({a,40.f+i*193,-87},38,15,33,0xbc632c,0,0,.65f);
    }
}
void pip(float t,float beat){
    const int shot=int(beat);
    float u=beat-shot;
    float pull=sq(sinf(3.7f*t));
    float effort=shot==2?1:shot==3?1-ease(u*3):0;
    float S[]={1.17f,.73f,.93f,1.17f,.75f,1.23f};
    float scale=S[shot]+.08f*ease(u), lean=.13f*sinf(2*t)+effort*(.28f*pull-.08f);
    float X=250+25*sinf(t*1.7f),Y=387+24*sinf(t*2.7f)+effort*59*pull;
    if(shot==2)X=201+12*sinf(t*1.7f);
    if(shot==1)X=143+ease(u)*130;
    if(shot==3)X-=62*(1-ease(u*2));
    if(shot==4)X=353-135*ease(u);
    float yaw=.18f*sinf(t*1.25f)+effort*.11f;
    auto P=[&](float x,float y,float z){
        float h=x*cosf(yaw)+z*sinf(yaw);
        return V{X+scale*(h*cosf(lean)-y*sinf(lean)),Y+scale*(h*sinf(lean)+y*cosf(lean)),scale*(z*cosf(yaw)-x*sinf(yaw))};
    };
    auto B=[&](float x,float y,float z,float a,float b,float c,int color,float angle=0,float emit=0,float spec=.06f,float alpha=1){
        ball(P(x,y,z),a*scale,b*scale,c*scale,color,angle+lean,emit,spec,alpha);
    };
    auto L=[&](V a,V b,float r,int col){tube(a,b,r*scale,col);};
    // Thin iridescent wings rotate behind the body.
    for(int j:{-1,1})for(int k=0;k<2;k++){
        float flap=.58f+.38f*sinf(t*29+k);
        float angle=j*(k?.45f:-.53f);
        B(j*(72+60*flap),k?144:59,-93,112*flap,33,9,0x94ceff,angle,.46f,.8f,.58f);
        B(j*(72+60*flap),k?144:59,-84,100*flap,2,2,0xffcd91,angle,.6f);
    }
    for(int j:{-1,1}){
        float kick=sinf(t*5+j);
        V knee=P(j*65,188+17*kick,21),boot=P(j*(122+effort*20),232+28*kick,88);
        L(P(j*31,161,5),knee,10,night);L(knee,boot,9,night);
        ball(boot,32*scale,24*scale,28*scale,0x482534,j*.57f);
        ball(boot+V{0,7*scale,16*scale},30*scale,18*scale,15*scale,0xc26836,j*.57f);
    }
    float power=.4f+.3f*sinf(t*4)+.72f*ease(beat-3);
    V tail=P(-45,187,-9);
    B(-45,187,-9,65,66,60,gold,0,power);
    glow(tail.x,tail.y,166*scale,V{173,87,5}*power);
    B(0,115,0,74,81,70,night);
    // Two trailing ends of the scarf.
    for(int k=0;k<2;k++)for(int i=0;i<27;i++)
        B(-34-i*6,76-i*(k?1.8f:4.f)+13*sinf(i*.28f-t*5+k),-20,16,14,9,k?0xac1023:red);
    B(0,74,42,91,26,76,red);
    B(0,-34,0,143,127,109,night);
    B(0,-9,39,128,100,91,0xffac7b);
    for(int j:{-1,1}){
        V root=P(j*53,-138,0);
        for(int i=1;i<=12;i++){
            float f=i/12.f;
            V next=P(j*(53+51*f)+11*f*sinf(t*4+j),-138-83*f-30*sinf(f*3)+7*f*cosf(t*4),4);
            L(root,next,4,night); root=next;
        }
        ball(root,12*scale,17*scale,13*scale,0x583361,j*.5f);
        B(j*78,22,91,33,19,16,0xf88069);
        for(int i=0;i<3;i++) B(j*(68+8*i),20+4*(i%2),108,2,2,2,0xc55538);
    }
    float blink=1-.97f*ease((cosf(t*2.55f)-.977f)/.022f);
    float gaze=sin(t*1.3)*9;
    for(int j:{-1,1}){
        float a=blink*(1-effort*.21f);
        B(j*48,-23,106,44,51*a,34,0xfff7e9,0,0,.22f);
        if(a>.2f){
            float cx=j*40+gaze,cy=-17+6*cosf(t*1.4f);
            B(cx,cy,135,25,29*a,12,0x06525d,0,0,.25f);
            B(cx,cy+3,143,21,22*a,9,0x009ea4);
            B(cx,cy,150,17,21*a,9,0x100d21);
            B(cx-7,cy-9,158,6,7*a,3,0xffffff,0,.6f);
            B(cx+7,cy+6,158,2.5,2.5,2,0xffffff,0,.4f);
        }
        B(j*53,-79+effort*6+j*5*sinf(t*3),130,36,8,10,night,j*(.22f-.67f*effort+.12f*sinf(t*2)));
    }
    B(0,12,132,13,9,10,0xe76650,0,0,.26f);
    float happy=ease(beat-3.35f);
    float mouth=12+happy*22+effort*14;
    B(0,43,119,mouth,10+happy*8,9,0x420d29);
    B(0,49+happy*4,127,mouth*.61f,5,4,0xe55265);
    if(effort+happy>.2f)B(0,38,128,mouth*.86f,5,4,0xfff4dc);
    float ropeX=452+15*sinf(3*t);
    if(shot==2||shot==3){
        float drop=shot==2?0:430*ease(u*2);
        tube({ropeX+drop,60,205},{ropeX-75+drop,670,205},9,0xba6327);
        for(int i=0;i<48;i++)ball({ropeX+drop-i*1.55f,65.f+i*13,211},11,5,6,0xfca944,-.42f);
        ball({ropeX+drop,4,199},118,131,100,0xc4751b,0,0,1);
        ball({ropeX+drop,114,215},152,39,96,gold,0,0,.87f);
        ball({ropeX+drop,134,237},129,19,86,0x632819);
        ball({ropeX+drop,144,240},24,22,34,gold);
    }
    for(int j:{-1,1}){
        float h=119+j*24*sinf(t*4)-happy*103;
        V fist=P(j*130,h,85);
        float grip=shot==2?1:shot==3?1-ease(u*2):0;
        float fy=Y+100+j*38;
        fist=mix(fist,{ropeX-(fy-60)*.123f,fy,236},grip);
        V elbow=mix(P(j*99,144,64),fist,.25f);
        L(P(j*58,100,34),elbow,13,night);L(elbow,fist,12,night);
        ball(fist,25*scale,25*scale,23*scale,0x3c2349);
        for(int i=-1;i<=1;i++)ball(fist+V{float(i*10),-5,14},8*scale,14*scale,9*scale,0x512b54,-.24f);
    }
}
int main(int argc,char** argv){
    if(argc!=8)return 1;
    float times[7];for(int i=0;i<7;i++)times[i]=atof(argv[i+1]);
    for(int n=0;n<int(roundf(times[6]*24));n++){
        float t=n/24.f;int k=0;
        while(k<5&&t>=times[k+1])k++;
        float b=k+(t-times[k])/(times[k+1]-times[k]);
        sea(t,b); pip(t,b);
        for(int i=0;i<135;i++){
            float x=fmodf(noise(i+47)*540+t*15,540),y=fmodf(noise(i+91)*950+960-t*12,960);
            if(i<60&&b>3){
                float f=ease(b-3-i*.009f);
                x+=(270+225*cosf(t+i*.105f)-x)*f;
                y+=(470+292*sinf(t+i*.105f)-y)*f;
            }
            if(abs(x-270)<157&&y>162&&y<550)continue;
            float r=2+noise(i+16)*4;
            glow(x,y,r*5,{39,16,2});glow(x,y,r,{300,207,77});
        }
        for(int y=0;y<H;y++)for(int x=0;x<W;x++){
            float vignette=1-.15f*(sq((x-270)/270.f)+sq((y-480)/480.f));
            V c=image[y][x]*vignette;
            raw[y][x][0]=min(c.x,255.f);raw[y][x][1]=min(c.y,255.f);raw[y][x][2]=min(c.z,255.f);
        }
        if(fwrite(raw,1,sizeof raw,stdout)!=sizeof raw)return 2;
    }
}
