// KAIA — dual 1920 x 1080. A software-rendered skyline, optical assembly and
// a depth-sampled transmission of the desktop portrait. Build with render.sh.
#include <cairo.h>
#include <webp/decode.h>
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <fstream>
#include <iterator>
#include <vector>
using namespace std;
using U = unsigned;
constexpr int W=1920,H=1080;
constexpr double tau=6.28318530718;
constexpr U jade=0x60ffca, ice=0xbbfff0, teal=0x48bdb6, ember=0xff8141, gold=0xffc080;
double sat(double a){return clamp(a,0.,1.);}
double ease(double a,double b,double t){double x=sat((t-a)/(b-a));return x*x*(3-2*x);}
double sq(double a){return a*a;}
struct Random {
    U s;
    double operator()(){s=s*1664525u+1013904223u;return (s>>8)/16777216.;}
};
int pw,ph;
unsigned char *portrait;
struct Layer {
    vector<U> buf=vector<U>(W*H);
    cairo_surface_t *surface=cairo_image_surface_create_for_data((unsigned char*)buf.data(),CAIRO_FORMAT_RGB24,W,H,W*4);
    cairo_t *c=cairo_create(surface);
    ~Layer(){cairo_destroy(c);cairo_surface_destroy(surface);}
    void col(U rgb,double a=1){
        cairo_set_source_rgba(c,(rgb>>16)/255.,(rgb>>8&255)/255.,(rgb&255)/255.,sat(a));
    }
    void rect(double x,double y,double w,double h,U rgb,double a=1){
        col(rgb,a);cairo_rectangle(c,x,y,w,h);cairo_fill(c);
    }
    void line(double x,double y,double u,double v,U rgb,double a=1,double w=1){
        col(rgb,a);cairo_set_line_width(c,w);cairo_move_to(c,x,y);cairo_line_to(c,u,v);cairo_stroke(c);
    }
    void arc(double r,double a,double b,U rgb,double alpha,double w){
        col(rgb,alpha);cairo_set_line_width(c,w);cairo_arc(c,0,0,r,a,b);cairo_stroke(c);
    }
    void glow(double x,double y,double r,U rgb,double a,double squash=1){
        cairo_save(c);cairo_translate(c,x,y);cairo_scale(c,r,r*squash);
        auto p=cairo_pattern_create_radial(0,0,0,0,0,1);
        for(double z:{0.,.18,.5,1.})cairo_pattern_add_color_stop_rgba(p,z,(rgb>>16)/255.,(rgb>>8&255)/255.,(rgb&255)/255.,a*pow(1-z,3.));
        cairo_set_source(c,p);cairo_rectangle(c,-1,-1,2,2);cairo_fill(c);
        cairo_pattern_destroy(p);cairo_restore(c);
    }
    void pin(double x,double y,U rgb,double b,double size){
        glow(x,y,size*13,rgb,b*.65);
        glow(x,y,size*36,rgb,b*.5,.033);
        rect(x-size*.5,y-size*.5,size,size,0xfff1d7,b);
    }
    void tick(double a,double r,double s,U color,double v,double w){
        double x=cos(a),y=sin(a);line(x*r,y*r,x*s,y*s,color,v,w);
    }
    // Counter-rotating encoder rings, shutter blades, optical fibres.
    void lens(double cx,double cy,double scale,double t,double open,double tilt){
        Random rnd{879};
        cairo_save(c);cairo_translate(c,cx,cy);cairo_scale(c,scale*cos(tilt),scale);
        col(0x010808,.92);cairo_arc(c,0,0,219,0,tau);cairo_fill(c);
        glow(0,0,478,teal,.14);
        for(int j=0;j<8;j++){
            double a=(j%2?1:-1)*t*(.18+.035*j)+j*.24;
            int n=4+j*2;
            double r=199+j*7+(j>4?16:0);
            for(int i=0;i<n;i++){
                double p=a+tau*i/n;
                arc(r,p,p+tau/n*(.28+rnd()*.68),j==5?gold:jade,(.08+rnd()*.45)*(j==5?.8:1),j%3==1?3:.85);
            }
        }
        for(int i=0;i<360;i++){
            double a=i*tau/360+t*.08;
            tick(a,219,i%15==0?242:i%5==0?235:225,ice,i%15==0?.97:.25,1);
            if(i%3==0)tick(a,266,271,teal,.44,1);
        }
        double pupil=42+open*34;
        for(int i=0;i<2300;i++){
            double a=tau*rnd()+t*.06, q=sin(a*36)*.5+sin(a*79)*.3;
            double r=pupil+9+rnd()*44+q*8,k=100+94*rnd();
            if(k<r)continue;
            double p=a+.14+.09*sin(13*a)+rnd()*.036;
            col(i%19==0?gold:i%3?jade:teal,.026+.36*pow(rnd(),4));
            cairo_set_line_width(c,.45+1.1*rnd());
            cairo_move_to(c,r*cos(a),r*sin(a));
            cairo_curve_to(c,121*cos(p),121*sin(p),143*cos(a),143*sin(a),k*cos(p),k*sin(p));
            cairo_stroke(c);
        }
        for(int i=0;i<52;i++){
            double a=tau*i/52+t*.13;
            arc(177,a,a+.106,0x031314,.74,20);
            arc(169,a,a+.073,jade,.43,1);
            tick(a,165,190,ice,.55,.9);
            tick(a+.026,175,184,teal,.54,4);
        }
        for(int i=0;i<16;i++){
            double a=tau*i/16-t*.12;
            arc(pupil+7,a,a+.33,ember,.80,3);
            tick(a,pupil+5,pupil+17,ice,.48,1.5);
        }
        col(0x000505);cairo_arc(c,0,0,pupil,0,tau);cairo_fill(c);
        arc(pupil,0,tau,ice,.9,1.2);
        arc(190,0,tau,jade,.63,1.25);
        for(int i=0;i<4;i++){
            double a=t*.24+i*tau/4;
            arc(194,a,a+.43,ice,.95,3);
            glow(192*cos(a),192*sin(a),80,jade,.53);
            tick(tau*i/4,283,310,jade,.55,1);
        }
        pin(0,0,ember,.95,4);
        cairo_restore(c);
    }
    void rain(double t,int seed,double amount){
        Random rnd{(U)seed};
        for(int i=0;i<2100;i++){
            double z=rnd(),x=rnd()*W,y=fmod(rnd()*1300+t*(165+z*660),1300.)-100;
            line(x,y,x-2*z,y+24*z*z,ice,amount*(.03+.09*rnd()),.32+z*.65);
        }
        // Faint columns of machine marks. Heads advance at different speeds.
        for(int i=0;i<105;i++){
            double x=int(rnd()*178)*11,y=fmod(rnd()*1400+t*(30+rnd()*160),1400.)-10;
            double b=rnd()*.4*amount;
            for(int j=0;j<24;j++){
                U pat=U(rnd()*65535);
                for(int k=0;k<15;k++)if(pat&(1<<k))cairo_rectangle(c,x+k%3*2,y-j*12+k/3*2,1.3,1.4);
                col(j?jade:ice,b*sq(1.-j/24.));cairo_fill(c);
            }
        }
    }
    void skyline(double t,double cx,double travel,bool right,bool wall){
        rect(0,0,W,H,0x010709);
        glow(cx,510,1050,0x22847a,.8,.83);
        glow(cx,649,960,0x9ad3ae,.76,.19);
        Random mist{139};
        for(int i=0;i<66;i++){
            double x=mist()*W,y=400+mist()*350;
            glow(x+45*sin(t*.3+i),y,130+mist()*530,i%6?0x53afa2:gold,.04+mist()*.09,.08+mist()*.27);
        }
        lens(cx,wall?389:370+38*sin(t*.5),wall?(right?1.34:.86):.84+travel*.002,t,.39+.23*sin(t),.1*sin(t));
        // Perspective down a service corridor. Each block is seeded in world space.
        double horizon=629-53*sin(t*.42), camX=wall?0:sin(t*.65)*3;
        for(int row=55;row>=0;--row){
            double z=row*21+34-travel;
            if(z<5)continue;
            double s=720/z,far=1-exp(-z*.00235);
            for(int j=-33;j<=33;j++){
                if(!j)continue;
                Random g{U(56893+row*809327+j*152113+(right?3290443:0))};
                g();double X=j*23.+(g()-.5)*6-camX;
                double x=cx+X*s,w=(9+12*g())*s;
                if(x+w<0||x-w>W)continue;
                double h=(g()-.48)*84+pow(g(),6)*70;
                // Keep a sightline to the lens, even with the dolly moving.
                if(abs(j)==1)h=min(h,27.);
                double y=horizon-h*s;
                double l=x-w*.5;
                U city=right?0x46847e:0x47847e;
                rect(l,y,w,2000+abs(y),0x010809);
                rect(l,y,w,2000+abs(y),city,far*(.66+.28*g()));
                rect(l+(j<0?.74:0)*w,y,.26*w,abs(y)+1600,0x00080b,.24);
                rect(l,y,w,1,ice,.21*(1-far));
                double mast=l+w*g(),top=y-s*(4+25*g());
                rect(mast,top,max(.6,.17*s),y-top,0x091d1d,1-far*.6);
                rect(l+.16*w,y-s*2,.52*w,s*2,0x061819,.75-far*.6);
                double bright=pow(1-far,1.25);
                if(g()<.22&&z<540)pin(mast,top,ember,(.6+.4*sin(t*3+row))*bright*1.5,clamp(s*.58,1.,4.));
                if(g()<.31){
                    U neon=g()<.32?ember:jade;
                    rect(l+w*.8,y+3*s,max(.55,.32*s),s*(3+g()*23),neon,bright);
                    rect(l+w*.75,y+3*s,.15*w,s*17,neon,bright*.10);
                }
                U shade=g()<.19?gold:g()<.48?ice:teal;
                if(s>3){
                    for(int k=1;k<12;k++)rect(l+k*w/12,y,.055*s,abs(y)+1450,ice,.085);
                    for(int k=1;k<8;k++)rect(l,y+k*14*s,w,s*.16,0x000403,.61);
                    double at=l+w*(j<0?.87:.13);
                    if(row%3==0){
                        for(int k=0;k<5;k++){
                            double v=y+(6+k*1.3)*s;
                            line(at,v,at+w*.09,v-s*.68,gold,.55,s*.18);
                        }
                    }
                }
                double step=max(2.4,1.58*s);
                for(double Y=y+s*3;Y<H&&Y<y+s*150;Y+=step){
                    double a=g()*bright;
                    if(g()<.37)continue;
                    for(int k=0;k<8;k++)if(g()<.53)
                        cairo_rectangle(c,l+(.04+k*.115)*w,Y,w*.061,max(.68,step*.23));
                    col(shade,a*.94);cairo_fill(c);
                }
            }
        }
        // Converging lines of traffic and aircraft warning lights.
        for(int i=0;i<400;i++){
            Random q{U(45228*i+5472)};
            double side=i%2?1:-1,z=8+fmod(q()*690+t*(side>0?61:-61)+2400,690.);
            double x=side*(4+q()*8),y=9+q()*1.2;
            line(cx+x*720/z,horizon+y*720/z,cx+x*720/(z+4),horizon+y*720/(z+4),side>0?ember:ice,.72,clamp(48/z,.55,3.));
        }
        glow(cx,horizon,340,0xacffdc,.37,.28);
        glow(cx,horizon,220,0xe8ffe2,.36,.032);
        rain(t,458+right,.86);
    }
    // Horizontal sections of the 917 x 840 codec portrait, in source pixels.
    // z is measured forward from the ear plane. Keep the orbits shallow and
    // give the bridge, nasal wings, lips and jaw their own profiles. The last
    // three columns belong to the bob, which continues past the jaw.
    static double depth(double x,double y){
        static constexpr double radius[]={0,20,40,60,80,110,140,165,190,225,265,320};
        struct Section { double y,z[12]; };
        static constexpr Section rows[]={
            { 40,{ 52, 50, 48, 46, 42, 36, 30, 24, 16,  9,  0, -8}},
            {115,{165,165,164,161,157,146,128,103, 74, 38,  8, -4}},
            {205,{198,199,203,206,204,194,173,155,128, 86, 24, -5}},
            {280,{183,183,183,197,207,196,180,155,127, 90, 30, -4}},
            {321,{179,176,174,171,169,163,158,153,127, 86, 26, -8}},
            {365,{179,163,151,149,148,139,126,141,123, 79, 22,-10}},
            {404,{200,171,157,154,152,147,128,107,115, 78, 20,-12}},
            {438,{225,191,163,158,153,144,123, 96,103, 75, 17,-12}},
            {456,{234,212,176,162,154,139,113, 85, 93, 70, 14,-12}},
            {473,{211,199,177,161,151,136,106, 73, 80, 63, 11,-13}},
            {493,{182,179,168,160,149,131, 97, 61, 67, 55,  7,-15}},
            {524,{191,187,172,153,142,121, 83, 46, 50, 42,  1,-15}},
            {540,{187,182,169,150,138,114, 74, 36, 37, 32, -3,-15}},
            {552,{190,185,168,149,136,110, 68, 32, 30, 26, -6,-15}},
            {578,{172,170,161,145,128, 95, 53, 23, 22, 17,-10,-15}},
            {610,{179,175,161,138,111, 73, 38, 18, 16, 10,-14,-15}},
            {641,{148,145,130,110, 89, 56, 28, 16, 11,  6,-14,-15}},
            {681,{ 62, 60, 56, 49, 35, 20, 10,  4,  0,  0,  0,  0}},
            {840,{}}
        };
        int i=0,j=0;
        while(i<10 && x>radius[i+1])++i;
        while(j+2<int(size(rows)) && y>rows[j+1].y)++j;
        auto section=[&](int k){
            double f=sat((x-radius[i])/(radius[i+1]-radius[i]));
            return rows[k].z[i]*(1-f)+rows[k].z[i+1]*f;
        };
        double v=ease(rows[j].y,rows[j+1].y,y);
        return section(j)*(1-v)+section(j+1)*v;
    }
    void transmission(double t,double cx,double cy,double scale,double turn,double reveal){
        cairo_surface_flush(surface);
        // Yaw about the neck with an orthographic lens. At zero yaw every
        // texel returns exactly to the portrait, regardless of its depth.
        auto project=[&](double x,double y,double co,double si){
            return cx+scale*(x*co+depth(abs(x),y)*si);
        };
        double sweep=reveal*ph;
        for(int Y=0;Y<H;Y++){
            double y=(Y-cy)/scale+389;
            if(y<0||y>=ph-1)continue;
            double a=turn*ease(747,615,y),co=cos(a),si=sin(a);
            double resolved=(1-ease(sweep-65,sweep+65,y))*ease(839,763,y);
            if(resolved<=0)continue;
            double scan=1+.035*cos(1.45*Y-7*t)+.45*exp(-sq((y-sweep)/29));
            int j=int(y);
            double fy=y-j;
            // Rasterize horizontal strips in texture order. Sample at
            // screen density, so turning cannot concentrate or thin the light.
            double L=project(-452,y,co,si);
            for(int i=0;i<pw-1;i+=2){
                double R=project(i+2-452,y,co,si);
                for(int X=max(0,int(ceil(L)));X<min(W,int(ceil(R)));X++){
                    double u=i+2*(X-L)/(R-L);
                    int k=int(u);
                    if(k>=pw-1)continue;
                    auto p=portrait+4*(j*pw+k);
                    double fx=u-k;
                    auto sample=[&](int c){
                        auto q=p+4*pw+c;
                        return ((1-fx)*p[c]+fx*p[c+4])*(1-fy)+((1-fx)*q[0]+fx*q[4])*fy;
                    };
                    double alpha=sample(3)/255*resolved;
                    if(alpha<.005)continue;
                    double x=u-452;
                    double l=(.29*sample(0)+.61*sample(1)+.10*sample(2))/212;
                    l=(.24*l+.76*l*l)*scan*(1-.66*si*x/210);
                    // Both irises follow the same surface as the lids.
                    double r2=sq((x<0?x+79:x-80)/14)+sq((y-(x<0?367.6:362))/11);
                    if(l>.62)l=.62+(l-.62)/(1+2.1*(l-.62));
                    double iris=r2<1.3?.82*exp(-sq((r2-.60)*5.4)):0;
                    double glint=r2<1.3?exp(-sq((abs(x+4)-80)/2.2)-sq((y-(x<0?364:358))/2)):0;
                    auto &q=buf[Y*W+X];
                    auto channel=[&](int shift,double value){
                        return U(min(255.,(1-alpha)*(q>>shift&255)+alpha*value))<<shift;
                    };
                    q=channel(16,5+121*l*l+226*iris+222*glint) |
                      channel(8,10+228*l+122*iris+251*glint) |
                      channel(0,11+191*l+49*iris+242*glint);
                }
                L=R;
            }
        }
        // Only the moving scan boundary breaks up into luminous particles.
        for(int j=0;j<ph;j+=2){
            Random g{456u+U(j)*7763};
            double a=turn*ease(747,615,j),co=cos(a),si=sin(a);
            double loose=ease(sweep-78,sweep+146,j);
            if(loose==0)continue;
            double d=loose*395+1,beam=loose*(1-loose)*4;
            for(int i=0;i<pw;i++){
                auto p=portrait+4*(j*pw+i);
                if(p[3]<64)continue;
                int X=int(project(i-452,j,co,si)+d*(g()-.5));
                int Y=int(cy+(j-389)*scale+d*(g()-.5));
                double f=(.12*loose+1.9*beam)*(.25+1.5*g())*sq((.33*p[0]+.6*p[1]+.07*p[2])/191.);
                if(X<0||X>=W-1||Y<0||Y>=H-1)continue;
                for(int n=0;n<2;n++)for(int m=0;m<2;m++){
                    auto &q=buf[(Y+n)*W+X+m];
                    double gain=f*(m?.39:1)*(n?.44:1);
                    q=min(255,int((q&255)+gain*219))|(min(255,int((q>>8&255)+gain*284))<<8)|(min(255,int((q>>16&255)+gain*143))<<16);
                }
            }
        }
        cairo_surface_mark_dirty(surface);
    }
    void title(double x,double y,double b){
        // A custom four-letter stencil, projected in two passes.
        cairo_save(c);cairo_translate(c,x-390,y-72);
        auto stroke=[&](int x,int y,int u,int v){line(x,y,u,v,ice,b,15);};
        stroke(0,0,0,144);stroke(26,77,116,0);stroke(51,62,124,144);
        for(int k:{219,620}){
            stroke(k,144,k+73,0);stroke(k+73,0,k+146,144);
            line(k+53,105,k+93,105,ember,b,9);
        }
        stroke(492,0,492,144);
        cairo_restore(c);
    }
    void shoot(double t,int side,bool wall){
        double cx=960;
        if(wall||t>=15.42){
            double a=wall?1:ease(15.42,17.7,t);
            skyline(1+(1-a)*2,960+(side?-288:-24)*a,0,side,true);
        }else if(t<3.12){
            rect(0,0,W,H,0x010506);
            glow(cx,500,1100,teal,.23);
            double u=ease(0,3.12,t);
            lens(cx+(side?1:-1)*(1-u)*760,540,(side?1.15:1.46)+sq(1-u)*7,t*2.5,u,(side?1:-1)*.85*(1-u));
            rain(t,33+side,.65);
        }else if(t<7.58){
            skyline(t,cx+(side?-1:1)*sin(t*1.25)*198, (t-3.12)*46,side,false);
        }else if(t<12.06){
            rect(0,0,W,H,0x010708);
            glow(cx,460,910,teal,.16);
            double u=ease(7.58,12.06,t);
            if(side){
                lens(cx,540,1.65+u*2.9,t,.36+.29*sin(t*2.74),sin(t*1.5)*.42);
            }else{
                lens(cx,501,1.74,t,.02,0);
                rect(0,0,W,H,0x010608,.78);
                transmission(t,cx,542,1.31+.21*u,-.31+.56*ease(8.95,12.06,t),(t-8)*.48);
                double y=(t-8)*523;
                if(y>0&&y<H)pin(cx,y,jade,.75,18);
            }
            rain(t,787+side,.54);
        }else{
            rect(0,0,W,H,0x000707);
            double u=ease(12.06,14.94,t);
            if(side){
                transmission(t,cx,516,1.23-.18*u,.25-.29*u,1.34-1.76*ease(13.7,15.37,t));
            }else{
                lens(cx,540,1.8-.52*u,t,.7-u*.55,.27*(1-u));
                rect(0,0,W,H,0x020809,.76);
                title(cx,540,ease(12.06,12.78,t));
            }
            rain(t,122+side,.72);
        }
        double gain=wall?1:ease(0,.67,t);
        if(!wall)for(double cut:{3.12,7.58,12.06,15.42})
            gain*=.16+.84*ease(0,.22,abs(t-cut));
        finish(gain,wall?1:ease(15.42,17.7,t),side,wall?0:int(t*30));
    }
    // Two scales of light spill, film grain and a matte where Plasma draws.
    void finish(double gain,double matte,int side,int frame){
        cairo_surface_flush(surface);
        constexpr int w=W/4,h=H/4;
        struct Pixel { float c[3]; };
        vector<Pixel> light(w*h),tmp(w*h);
        for(int y=0;y<H;y++)for(int x=0;x<W;x++){
            U p=buf[y*W+x];
            for(int k=0;k<3;k++)light[(y/4)*w+x/4].c[k]+=max(0,int(p>>(8*k)&255)-57)*.0625f;
        }
        for(int pass=0;pass<3;pass++){
            for(int y=1;y<h-1;y++)for(int x=1;x<w-1;x++){
                int i=y*w+x;
                for(int k=0;k<3;k++)tmp[i].c[k]=(light[i-1].c[k]+light[i+1].c[k]+light[i-w].c[k]+light[i+w].c[k]+light[i].c[k]*2)/6;
            }
            light.swap(tmp);
        }
        Random grain{U(frame*3481+34)};
        double mask[W];
        for(int x=0;x<W;x++){
            double a=side?.68*ease(1364,1220,x):ease(494,661,x)*ease(1378,1210,x);
            mask[x]=gain*(1-matte*(1-a)*.95);
        }
        for(int y=0;y<H;y++)for(int x=0;x<W;x++){
            U p=buf[y*W+x],out=0;
            double m=mask[x]*max(.2,1.-.31*sq((x-960)/960.)-.31*sq((y-520)/548.))*(y%3?.995:.91);
            double n=(grain()-.5)*5*gain;
            int i=min(y/4,h-2)*w+min(x/4,w-2);
            double fx=(x%4)*.25,fy=(y%4)*.25;
            for(int k=0;k<3;k++){
                auto v=[&](int i){return light[i].c[k]*(1-fx)+light[i+1].c[k]*fx;};
                double a=(p>>(8*k)&255)+.91*(v(i)*(1-fy)+v(i+w)*fy);
                out|=U(clamp(a*m+n+(k==2?1:4)*gain,0.,255.))<<(8*k);
            }
            buf[y*W+x]=out;
        }
        cairo_surface_mark_dirty(surface);
    }
};
int main(int argc,char **argv){
    if(argc!=3)return 1;
    ifstream f("portrait/kaia_codec.webp",ios::binary);
    vector<unsigned char> data((istreambuf_iterator<char>(f)),{});
    portrait=WebPDecodeRGBA(data.data(),data.size(),&pw,&ph);
    if(!portrait||pw!=917||ph!=840){
        fprintf(stderr,"Expected the 917 x 840 Kaia codec portrait.\n");
        WebPFree(portrait);
        return 2;
    }
    if(string(argv[1])=="png"){
        for(int side=0;side<2;side++){
            Layer l;double t=atof(argv[2]);l.shoot(t,side,t<0);
            if(cairo_surface_write_to_png(l.surface,side?"right.png":"left.png"))return 3;
        }
    }else{
        int count=atoi(argv[1]),fps=atoi(argv[2]);
        #pragma omp parallel for ordered schedule(dynamic,1) num_threads(5)
        for(int i=0;i<count;i++){
            Layer left,right;
            left.shoot(i/double(fps),0,false);right.shoot(i/double(fps),1,false);
            #pragma omp ordered
            for(int y=0;y<H;y++){
                fwrite(&left.buf[y*W],4,W,stdout);
                fwrite(&right.buf[y*W],4,W,stdout);
            }
        }
    }
    WebPFree(portrait);
}
