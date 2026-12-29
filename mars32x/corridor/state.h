/* Alternative input to scene preparation in the state benchmark.
 * Only Master uses these positions. Slave uses the projected command
 * and the immutable graphics, so it never races with the next update. */
#if !MD_LINK || !DETAIL || !DUAL || ROUTE!=1
#error "State requires the two-processor walk with objects and MD_LINK"
#endif
_Static_assert(MD_RECORDS>=COUNT(props) && MD_RECORDS<=127,"invalid record count");
static Prop actors[COUNT(props)];
static void link_error(void){
    COMM[3]=0x7bad;
    for(;;)__asm__ volatile ("nop");
}
static inline void read_state(unsigned n,int *x,int *z,int *angle,int last){
    while(COMM[3]!=0x8000){}
    *x=COMM[2];*z=COMM[5];*angle=COMM[6];
    if(COMM[7]!=(u16)n || *x<7398 || *x>14566 || *z!=10006 || *angle!=246)link_error();
    COMM[3]=0;
    for(int i=0;i<MD_RECORDS;i++){
        while(COMM[3]!=i+1){}
        u16 ax=COMM[2]+*x,ay=COMM[5],az=COMM[6],id=COMM[7];
        if(id!=i)link_error();
        if(i<COUNT(props)){
            actors[i].w=props[i].w;actors[i].h=props[i].h;actors[i].ground=props[i].ground;
            actors[i].x=ax;actors[i].y=ay;actors[i].z=az;
        }else if(ax!=9000+17*i || ay!=33+i || az!=9800+i)link_error();
        if(!last || i+1!=MD_RECORDS)COMM[3]=0;
    }
}
