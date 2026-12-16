/* Bench observer, not a release detector or power-enable decision.
 * Z samples use the fourth-code units of the 1 kHz V04D monitor.
 * From the two fixed 137 g placements and the empty reference:
 * Z about 1778 mV, reference 1873 mV, rough diagnostic band +/-8 mV.
 * Valid only on this fixture with all bridges off. */
#ifndef V04D_PLACEMENT_H
#define V04D_PLACEMENT_H
enum { VF_WAIT_PLACEMENT=0, VF_NEAR_PROFILE=1, VF_INHIBITED=2 };
typedef struct {unsigned int consecutive,entries;} VfPlacement;
static inline unsigned int vf_tag(VfPlacement *s,unsigned int z4,
                                  unsigned int flags,unsigned int ms){
 if(flags || ms<3u || z4>16380u){
  s->consecutive=0;
  return flags || z4>16380u ? VF_INHIBITED:VF_WAIT_PLACEMENT;
 }
 unsigned int z=z4*3300u;
#ifdef V04D_A12
 /* Includes the approximately 5 mV Z drift seen on this fixed platform. */
 if(z<1768u*16384u || z>1788u*16384u){
#else
 if(z<1770u*16384u || z>1786u*16384u){
#endif
  s->consecutive=0;
  return VF_WAIT_PLACEMENT;
 }
 if(s->consecutive<3u && ++s->consecutive==3u)++s->entries;
 return s->consecutive==3u?VF_NEAR_PROFILE:VF_WAIT_PLACEMENT;
}
#endif
