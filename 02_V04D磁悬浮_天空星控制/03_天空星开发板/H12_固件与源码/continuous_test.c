/* Host-only state tests for restrained hold. No board access. */
#ifdef NDEBUG
#error Tests require assertions
#endif
#include <assert.h>
#include <stdio.h>
#include <string.h>
#define V04D_A12 1
#include "a12_logic.h"

static unsigned tick_ms;
enum { NOMINAL = 1354, LONG_RUN = 120000 };

static VaResult position(int x) {
    VaResult r = {0};
    r.near_z = 1;
    r.x = x;
    r.w[0] = -x / 5;
    r.w[1] = x / 5;
    r.w[2] = -r.w[0];
    r.w[3] = -r.w[1];
    return r;
}

static int step(A12 *s, VaResult *r, unsigned key, unsigned vm, unsigned flags) {
    return a12_next(s, r, ++tick_ms, key, vm, a12_in_band(vm), vm < 35, flags);
}

static void silent(A12 *s, VaResult *r, unsigned n, unsigned key, unsigned vm) {
    for (unsigned i = 0; i < n; ++i)
        assert(step(s, r, key, vm, 0) == 0);
}

static void prepare(A12 *s, VaResult *r) {
    tick_ms = 0;
    memset(s, 0, sizeof(*s));
    silent(s, r, 220, 0, 2);
    assert(s->state == PLACE);
    silent(s, r, 200, 1, NOMINAL);
    assert(s->state == PLACE);
    silent(s, r, 1200, 0, NOMINAL);
    assert(s->state == READY);
    silent(s, r, 500, 1, NOMINAL);
    assert(s->state == PRESS);
    silent(s, r, 35, 0, NOMINAL);
    assert(s->state == WAKE);
    silent(s, r, 3, 0, NOMINAL);
}

static void verify_latch(A12 *s) {
    unsigned saved = s->flags, issued = s->issued;
    VaResult r = position(800);
    assert(saved && s->state == STOP);
    for (unsigned i = 0; i < 2000; ++i) {
        unsigned key = i >= 500 && i < 1000;
        assert(step(s, &r, key, i < 220 ? 2 : NOMINAL, 0) == 0);
        assert(s->state == STOP && (s->flags & saved) == saved);
        assert(s->issued == issued);
    }
}

static void centered_and_abort(void) {
    A12 s;
    VaResult r = position(0);
    prepare(&s, &r);
    for (unsigned i = 0; i < LONG_RUN; ++i) {
        assert(step(&s, &r, 0, NOMINAL, 0) == 0);
        assert(s.state == DRIVE && s.issued == 0 && !s.flags);
    }
    assert(!step(&s, &r, 1, NOMINAL, 0));
    verify_latch(&s);
}

static void fault_tests(void) {
    for (unsigned scenario = 0; scenario < 6; ++scenario) {
        A12 s;
        VaResult r = position(0);
        prepare(&s, &r);
        silent(&s, &r, 301, 0, NOMINAL);
        assert(s.state == DRIVE);
        unsigned vm = NOMINAL, flags = 0;
        switch (scenario) {
        case 0: vm = BUS_MIN - 1; break;
        case 1: vm = BUS_MAX + 1; break;
        case 2: r.near_z = 0; break;
        case 3: flags = VF_I; break;
        case 4: flags = VF_NFAULT; break;
        case 5: flags = VF_TIME; break;
        }
        assert(!step(&s, &r, 0, vm, flags));
        verify_latch(&s);
    }
}

static void stalled(void) {
    A12 s;
    VaResult r = position(800);
    prepare(&s, &r);
    unsigned pulses = 0;
    for (unsigned i = 0; i <= 250; ++i) {
        int cmd = step(&s, &r, 0, NOMINAL, 0);
        if (s.state == STOP) {
            assert(cmd == 0 && pulses > 0);
            printf("No response stopped after %u ms, %u pulses\n", i, pulses);
            verify_latch(&s);
            return;
        }
        assert(s.state == DRIVE && !s.flags);
        pulses += (cmd != 0);
    }
    assert(0 && "No response failed to stop by 250 ms");
}

static void returned_to_center(void) {
    A12 s;
    VaResult r = position(800);
    prepare(&s, &r);
    unsigned pulses = 0;
    for (unsigned i = 0; i < LONG_RUN; ++i) {
        r = position(i < 100 ? 800 - 8 * (int)i : 0);
        int cmd = step(&s, &r, 0, NOMINAL, 0);
        assert(s.state == DRIVE && !s.flags);
        pulses += (cmd != 0);
        if (i >= 192) assert(cmd == 0);
    }
    assert(pulses > 0);
    assert(!step(&s, &r, 1, NOMINAL, 0));
    verify_latch(&s);
}

static void rolling_budget(void) {
    VaResult r=position(800);
    A12 s;
    prepare(&s,&r);
    for(unsigned i=0;i<192;i++){
        r=position(800);
        r.w[0]=-1000;r.w[1]=1000;
        step(&s,&r,0,NOMINAL,0);
    }
    assert(s.issued==96 && s.state==DRIVE);
    r=position(0);
    s.fx=s.fy=0;
    silent(&s,&r,80,0,NOMINAL);
    r=position(800);r.w[0]=-1000;r.w[1]=1000;
    for(int i=0;i<32&&s.state==DRIVE;i++)assert(!step(&s,&r,0,NOMINAL,0));
    assert(s.state==STOP && s.flags==LIMIT && s.issued==96);
    verify_latch(&s);
}
static void recurring_corrections(void) {
    VaResult r=position(0);
    A12 s;
    prepare(&s,&r);
    for(int round=0;round<120;round++){
        unsigned was=s.issued;
        for(int i=0;i<1000;i++){
            r=position((round&1?-1:1)*(i<50 ? 800 : i<150 ? 1200-8*i:0));
            step(&s,&r,0,NOMINAL,0);
            assert(s.state==DRIVE && !s.flags);
        }
        if(s.issued==was){fprintf(stderr,"round %d emitted %u\n",round,s.issued-was);} assert(s.issued>was && s.issued-was<=96);
    }
    printf("120 synthetic disturbances, %u scheduled pulses, no restart\n",s.issued);
}
static void short_excursion(void) {
    A12 s;
    VaResult r=position(0);
    prepare(&s,&r);
    silent(&s,&r,1000,0,NOMINAL);
    for(int i=0;i<1000;i++){
        r=position(i<100 ? 800-8*i:0);
        int cmd=step(&s,&r,0,NOMINAL,0);
        assert(s.state==DRIVE && !s.flags);
        if(i>=192)assert(!cmd);
    }
    printf("Self-resolving ramp, %u scheduled pulses\n",s.issued);
}
int main(void) {
    short_excursion();
    rolling_budget();
    recurring_corrections();
    centered_and_abort();
    fault_tests();
    stalled();
    returned_to_center();
    puts("PASS hold, stop, fault latch, stall and return");
    return 0;
}
