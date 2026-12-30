/* Desktop-only harness. Use the same geometry, raster and overlays that
 * compile for the SH-2. The caller supplies 192*128+192 bytes. */
#include <stdint.h>
typedef uint8_t u8;
typedef int8_t s8;
typedef uint16_t u16;
typedef int16_t s16;
typedef uint32_t u32;
typedef int32_t s32;
#define W 192
#define H 128
#define PITCH W
#define VIEW viewport
static u8 *viewport;
#include "raster.h"
#include "live.h"
#include "lighting.h"
#include "parts.h"
static Face list[4*LIMIT+NEXTRA];
#ifdef _WIN32
__declspec(dllexport)
#endif
int corridor(int x,int z,int ang,u8 *buf){
    if(x<7398 || x>14566 || z<9728 || z>10495 || ang<0 || ang>1022 || ang&1)return -1;
    Camera c={x,z,sine[ang/2],sine[ang/2+128],ang};
    viewport=buf;heading=stripe_heading(c);
    clear_view();
    build(c);illumination(c);
    int n=collect(list,c,1);
    for(int i=0;i<n;i++)paint(&list[i]);
    for(int i=0;i<W;i++)buf[W*H+i]=cover[i];
    return count;
}
