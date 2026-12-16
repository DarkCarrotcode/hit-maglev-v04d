// M2 prototype in mm. Change measured values before releasing drawings.
// part: assembly, carrier, frame, cap, shim, probe. F6 then export as needed.
part="assembly";
ring_od=100; ring_id=60; ring_h=10; coil_d=19; coil_h=12;
shim_h=2; radial_clearance=0.30; axial_clearance=0.30; lip=2;
bore=ring_od+2*radial_clearance; opening=ring_od-2*lip;
frame_h=ring_h+shim_h+axial_clearance;
pcb_xy=46.5; foot_xy=54; coil_xy=13.5;
$fn=128;
assert(bore<116 && opening>ring_id && ring_id/2-sqrt(2)*coil_xy-coil_d/2>0);
module square_plate(b,h){translate([-b/2,-b/2,0]) cube([b,b,h]);}
module cut(x,y,d,h){translate([x,y,-0.1]) cylinder(d=d,h=h+.2);}
module four(a,d,h){for(x=[-a,a],y=[-a,a]) cut(x,y,d,h);}
module annulus(od,id,h){difference(){cylinder(d=od,h=h);cut(0,0,id,h);}}
module carrier(){difference(){square_plate(120,4);four(foot_xy,3.4,4);four(pcb_xy,3.4,4);four(coil_xy,3.4,4);
for(x=[-24,24],y=[-6,6]) cut(x,y,4,4);cut(0,0,10,4);for(x=[-8,8])cut(x,0,2.2,4);}}
module facing(h,d){difference(){square_plate(116,h);cut(0,0,d,h);four(foot_xy,3.4,h);four(pcb_xy,8.5,h);}}
module shim(){annulus(ring_od-1,ring_id+1,shim_h);}
module slot(x){hull(){for(y=[-1.85,1.85]) cut(x,y,2.3,2);}}
module probe(){difference(){translate([-12,-6,0]) cube([24,12,2]);slot(-8);slot(8);cut(0,0,6,2);}}
module pcb(){difference(){square_plate(99,1.6);four(pcb_xy,3.2,1.6);}}
if(part=="carrier")carrier();
if(part=="frame")facing(frame_h,bore);
if(part=="cap")facing(2,opening);
if(part=="probe")probe();
if(part=="shim")shim();
if(part=="assembly"){
color("DarkSeaGreen")carrier();
translate([0,0,4]){color("wheat",0.7)facing(frame_h,bore);color("khaki")shim();
 translate([0,0,shim_h])color("dimgray")annulus(ring_od,ring_id,ring_h);
 for(x=[-coil_xy,coil_xy],y=[-coil_xy,coil_xy])translate([x,y,0])color("peru") cylinder(d=coil_d,h=coil_h);
 translate([0,0,frame_h])color("teal",.4)facing(2,opening);}
translate([0,0,-2])color("LightSkyBlue")probe();
translate([0,0,-41.6])color("SeaGreen")pcb();
for(x=[-pcb_xy,pcb_xy],y=[-pcb_xy,pcb_xy]) translate([x,y,-40])color("Silver")annulus(6,3,40);
for(x=[-foot_xy,foot_xy],y=[-foot_xy,foot_xy]) translate([x,y,-60])color("Gainsboro")annulus(6,3,60);
}
