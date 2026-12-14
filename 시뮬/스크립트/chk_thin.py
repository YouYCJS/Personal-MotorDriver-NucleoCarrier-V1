from pcbgrid import *
B=pcbnew.LoadBoard(r'..\..\KiCad\Nucleo_Carrier_V1.kicad_pcb')
for net,s,l in (('/USB_5V','J12.8','U3.5'),('/USB_5V_LIM','U3.1','U4.3'),('/NUC_E5V','U4.2+U4.7','J11.6')):
    for h in (0.04,0.03125):
        d,p,j,it=Net(B,net,h).solve(s,{l:0.5}); print(net,h,d,flush=True)
