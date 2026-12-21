// Procedural character rigs. Numeric identifiers follow story_engine.py.
#include "stage3d.hpp"
#include <fstream>
struct Shot { int end,place,lead,friendId,action,mood,prop,snow; };
enum { FOREST,MOUNTAIN,CITY,BEACH,SKY,ROOM };
enum { FOX,RABBIT,BEAR,ROBOT,CAT,GIRL,BOY,GHOST };
enum { LOOK,RUN,JUMP,WAVE,FLY,DANCE,THROW,SLEEP };
enum { CURIOUS,HAPPY,SCARED,SAD,BRAVE };
constexpr float tau=6.2831853f;
constexpr int ink=0x201431,cream=0xffe2ae;
void world(Shot s,float t,float u) {
    const int tops[]={0x092d45,0x3461ac,0x391e65,0x6f3f91,0x080e3a,0x24112d};
    const int bases[]={0x66bec3,0xffdeae,0xff9768,0xffc668,0x6e52ac,0x734369};
    const int floor[]={0x27605c,0x9aafda,0x432947,0x945044,0x21194e,0x4a283f};
    float pan=95*u+10*sinf(t);
    for(int y=0;y<H;y++){
        V color=mix(rgb(tops[s.place]),rgb(bases[s.place]),ease(y/700.f));
        if(y>660)color=mix(rgb(floor[s.place]),rgb(0x130e27),ease((y-660)/339.f));
        for(int x=0;x<W;x++){depth[y][x]=-10000; image[y][x]=color;}
    }
    if(s.place!=ROOM){
        ball({387-pan*.3f,212,-1500},73,73,71,0xffcd87,0,.86);
        glow(387-pan*.3f,212,215,{97,58,29});
    }
    for(int i=0;i<110;i++){
        float x=noise(i+36)*610-pan*.45f,y=noise(i+123)*592;
        glow(x,y,1+noise(i)*6,V{168,134,82}*(.6f+.39f*cosf(t*2+i)));
    }
    if(s.place==FOREST||s.place==MOUNTAIN){
        for(int k=0;k<10;k++){
            float x=k*95-120-pan*.6f,y=550+noise(k+52)*115;
            ball({x,y,-990.f+k},153,236,120,0x406186,.58f);
            if(s.place==MOUNTAIN)ball({x+97,y-152,-883.f+k},82,59,58,0xd4edff,-.38f);
        }
        for(int i=0;i<16;i++){
            float x=52*i-70-pan,y=610+noise(i+34)*85,h=82+noise(i+5)*232;
            ball({x,y-h*.45f,-740.f+i*12},13,h*.65f,12,0x452642);
            for(int k=0;k<5;k++){
                float a=h*(.3f-.046f*k);
                ball({x+4*sinf(t+i),y-h*(.3f+k*.16f),-721.f+i*12+k},a,h*.23f,a*.65f,
                     s.snow?0x92bdd3:(i%2?0x186862:0x164054),.05f);
            }
        }
    } else if(s.place==CITY){
        for(int j=0;j<2;j++)for(int i=0;i<13;i++){
            float x=i*78-133-pan*(j+1)*.7f,y=305+noise(i*7+j)*212+j*74,z=-970+j*271;
            ball({x,y+262,z},57,327,46,j?0x28234a:0x534374);
            for(int a=-1;a<=1;a++) for(int b=0;b<10;b++)
                if(noise(i*500+b*9+a)>.4f)
                    ball({x+a*21,y+b*32,z+49},5,10,4,0xff9b40,0,.84);
        }
    } else if(s.place==BEACH){
        for(int i=0;i<16;i++)for(int k=0;k<11;k++){
            float x=k*63-40+12*cosf(t+i),y=525+i*11+6*sinf(t*2+i+x*.031f);
            ball({x,y,-740.f+i*15},66,14,12,i==15?0xe6ffff:0x126a99,.035f,0,.4f);
        }
    } else if(s.place==ROOM){
        for(int j:{-1,1}){
            ball({270.f+j*239,374,-760},101,659,97,0x721938,j*.06f);
            for(int i=0;i<7;i++)ball({270.f+j*224,142.f+i*82,-624},19,19,18,gold,0,.6);
        }
        ball({270,354,-880},167,271,54,0xdeb46c);
        ball({270,354,-820},150,248,38,0x4a689c);
    }
    if(s.place!=SKY)for(int i=0;i<6;i++)
        ball({i*145-pan,831,-340.f+i},216,174,75,s.snow?0xc2deff:floor[s.place],0,0,.01);
    for(int i=0;i<75;i++){
        float x=noise(i*23)*612-pan*.64f,y=fmodf(840*noise(i+803)+t*(s.snow?64:8),840);
        float r=noise(399+i)*12+3;
        glow(x,y,r*2,s.snow?V{84,86,110}:V{114,65,26});
    }
}

void actor(int type,Shot s,float x,float foot,float size,float t,float u,int direction){
    const int fur[]={0xee6328,0xe4bbdf,0x995132,0x429ca9,0x615884,0x4d2438,0x482138,0x9ac7ef};
    const int coats[]={0x117f92,0xc33464,0x458666,0x3473bc,0x7e49a6,0xd52530,0xffae24,0x9683ff};
    bool human=type==GIRL||type==BOY;
    bool dance=s.action==DANCE,run=s.action==RUN;
    float cycle=t*(run?10:6),stride=run?sinf(cycle):dance?.42f*sinf(cycle):0;
    float lift=run?abs(cosf(cycle))*19:dance?abs(sinf(cycle))*23:0;
    if(s.action==JUMP) {float p=sat((u-.21f)*1.86f);lift=4*p*(1-p)*137;}
    if(s.action==FLY||type==GHOST)lift=64+24*sinf(t*3);
    if(s.place!=SKY)ball({x,foot,-44},size*(119-lift*.24f),18*size,9,0x170e2c,0,0,0,.65f-lift*.002f);
    float bounce=3*sinf(t*3)+lift;
    float yaw=direction*.17f+.12f*sinf(t*2);
    float roll=.066f*sinf(cycle*.4f)+stride*.12f+(s.mood==SAD?.09f:0);
    auto P=[&](float a,float b,float c){
        float h=a*cosf(yaw)+c*sinf(yaw);
        return V{x+size*(h*cosf(roll)-b*sinf(roll)),foot-size*(211+bounce-b*cosf(roll)-h*sinf(roll)),size*(c*cosf(yaw)-a*sinf(yaw))};
    };
    auto B=[&](float a,float b,float c,float w,float h,float d,int col,float rot=0,float gloss=.06f){
        ball(P(a,b,c),size*w,size*h,size*d,col,rot+roll,0,gloss);
    };
    auto L=[&](V a,V b,float radius,int color){tube(a,b,radius*size,color);};
    int color=fur[type],coat=coats[type];
    if(type==FOX||type==CAT){
        float sway=sin(t*3)*14;
        B(-94,121,-41,74,36,30,color,.64f+sway*.014f);
        B(-143,83+sway,-37,31,25,28,cream,.9f);
    }
    if(type!=GHOST)for(int j:{-1,1}){
        float dx=j*34+j*stride*21,dy=193-max(0.f,j*stride)*30;
        L(P(j*31,128,0),P(dx,dy,23),16,ink);
        B(dx,dy,29,32,20,30,coat,j*.11f);
        B(dx,dy+10,32,31,10,30,cream);
    }
    B(0,98,0,72,81,59,coat);
    B(0,63,24,79,25,62,cream);
    for(int i=0;i<3;i++)B(0,95+i*21,59-i*3,5,5,5,gold);
    for(int j:{-1,1}){
        float h=0;
        if(dance||s.action==FLY)h=1+.2f*cosf(t*6+j);
        if(s.action==WAVE&&j>0)h=1.16f+.22f*sinf(8*t);
        if(s.action==THROW&&j>0)h=1.38f*ease((u-.18f)*5);
        if(s.mood==SCARED)h=.92f;
        V hand=P(j*(92+27*h+10*cosf(cycle)),136-135*h+stride*30*j,64);
        V elbow=P(j*85,117-44*h,20);
        L(P(j*46,78,0),elbow,17,coat);
        L(elbow,hand,14,coat);
        ball(hand,21*size,24*size,20*size,human?0xf6a271:cream,j*.35f);
        if(h>.5f)for(int i=-1;i<=1;i++)
            ball(hand+V{float(i*13),-19,3}*size,7*size,12*size,8*size,cream,i*.33f);
    }
    for(int j:{-1,1}){
        float tilt=j*(.32f+.13f*sinf(t*3));
        if(type==RABBIT){
            B(j*62,-143,0,36,96,31,color,tilt);
            B(j*62,-143,24,21,79,12,0xeb8297,tilt);
        }else if(type==FOX||type==CAT){
            for(int k=0;k<15;k++){
                B(j*(69+k*2),-78-k*5,0,43-k*2.6f,34-k*2,35-k*2,color);
                if(k<11) B(j*(69+k*2),-78-k*5,27-k,27-k*2,19-k,13-k,0xb54958);
            }
        }else if(type==BEAR||human){
            B(j*92,-77,0,45,45,37,color);
            B(j*92,-77,27,30,30,13,0xcc7556);
        }else if(type==ROBOT){
            B(j*113,-39,0,25,49,42,coat);
            B(j*119,-40,34,16,33,14,gold);
        }
    }
    B(0,-31,0,125,109,101,color);
    if(type==ROBOT){
        L(P(0,-105,0),P(0,-178,0),6,ink);
        B(0,-178,0,17,17,17,red);
    }
    B(0,-12,45,110,85,75,human?0xffb081:type==ROBOT?0x14224d:cream);
    if(human){
        for(int j=-2;j<=2;j++)B(j*35,-95+abs(j)*6,63,44,28,44,color,.28f*j);
        if(type==GIRL)for(int j:{-1,1})B(j*102,10,11,30,85,43,color,j*.12f);
    }
    float blink=s.action==SLEEP?.03f:1-.97f*ease((cosf(t*2.2f)-.97f)/.03f);
    for(int j:{-1,1}){
        B(j*69,15,98,22,11,8,0xff8979);
        B(j*43,-22,104,37,43*blink,25,0xfff9ee,0,.26);
        if(blink>.15f){
            float cx=j*38+direction*5+3*sinf(t*2),cy=-18+4*cosf(t*2);
            B(cx,cy,124,24,27*blink,12,0x0b737f,0,.55f);
            B(cx,cy,133,18,21*blink,10,0x0b1024);
            B(cx-6,cy-8,142,6,6*blink,4,0xffffff);
            B(cx+8,cy+4,143,2,2,2,0xfff6ac);
        }
        float brow=s.mood==BRAVE?-.45f:s.mood==SAD?.51f:.18f;
        B(j*49,-74+(s.mood==SCARED?-12:3*sinf(t*3+j)),105,28,6,9,ink,brow*j);
    }
    B(0,10,122,12,8,8,human?0xe86848:ink,0,.4f);
    bool smile=s.mood==HAPPY||dance;
    float open=s.mood==SCARED?16:smile?13:6;
    B(0,36,111,smile?27:12,open,9,ink);
    if(smile){
        B(0,41,119,14,6,4,0xff6867);
        B(0,28,118,23,4,4,0xfffae6);
    }
}

void object(Shot s,float t,float u){
    if(!s.prop)return;
    float x=401+16*sinf(t*2),y=346+23*cosf(t*2);
    if(s.action==THROW){float p=sat((u-.25f)*1.6f); y=538-410*4*p*(1-p);x=400-260*p;}
    if(s.action==FLY)y=590-480*ease(u);
    if(s.friendId>=0){x=270;y=285;}
    V pos{x,y,370};
    int color=s.prop==2?red:s.prop==3?0x35b4dc:gold;
    if(s.prop==1)for(int i=0;i<5;i++){
        float angle=i*tau/5+t*.45f;
        for(int k=0;k<11;k++)
            ball(pos+V{cosf(angle),sinf(angle),0}*(k*4.f),19-1.5f*k,19-1.5f*k,13,color,0,.46);
    }
    if(s.prop==2)for(int j:{-1,1})ball(pos+V{j*13.f,0,0},22,37,16,color,j*.66f);
    else ball(pos,26,26,23,color,0,.52);
    if(s.prop==1||s.prop==4)glow(x,y,102,{119,62,4});
}
int main(int argc,char** argv){
    if(argc!=2)return 1;
    std::ifstream plan(argv[1]);
    int start=0;
    Shot s;
    while(plan>>s.end>>s.place>>s.lead>>s.friendId>>s.action>>s.mood>>s.prop>>s.snow){
        if(s.end<start||s.end>1440||s.place<0||s.place>ROOM||s.lead<0||s.lead>GHOST||s.friendId>GHOST)return 2;
        for(int n=start;n<s.end;n++){
            float t=n/24.f,u=float(n-start)/(s.end-start);
            world(s,t,u);
            if(s.friendId>=0){
                actor(s.lead,s,140,663,.85f+.08f*u,t,u,1);
                actor(s.friendId,s,392,663,.82f+.08f*u,t+.36f,u,-1);
            }else{
                float x=s.action==RUN?145+240*u:s.prop?211:270;
                actor(s.lead,s,x,692,1.12f+.18f*ease(u),t,u,1);
            }
            object(s,t,u);
            for(int y=0;y<H;y++)for(int x=0;x<W;x++){
                float v=1-.19f*(sq((x-270)/270.f)+sq((y-480)/480.f));
                V c=image[y][x]*v;
                raw[y][x][0]=min(c.x,255.f);raw[y][x][1]=min(c.y,255.f);raw[y][x][2]=min(c.z,255.f);
            }
            if(fwrite(raw,1,sizeof raw,stdout)!=sizeof raw)return 3;
        }
        start=s.end;
    }
    return start==1440?0:4;
}
