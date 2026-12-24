"""Digitization provenance for the published HEA25 Figure 4 calibration."""
from pathlib import Path
import subprocess

import numpy as np
from PIL import Image
from scipy.ndimage import label

from .data import write_csv,digest

def digitize():
    source=Path("data/raw/hea25.pdf")
    rendered=source.parent/"hea25-page8.png"
    subprocess.run(["pdftoppm","-f","8","-l","8","-scale-to","1300",
                    "-png","-singlefile",str(source),str(rendered.with_suffix(""))],check=True)
    image=np.asarray(Image.open(rendered).convert("RGB"))
    crop=image[120:410,320:670]
    red=(crop[:,:,0]>190)&(crop[:,:,1]<65)&(crop[:,:,2]<65)
    components,n=label(red)
    centers=[]
    for i in range(1,n+1):
        y,x=np.where(components==i)
        if len(x)>=20:
            centers.append((x.mean()+320,y.mean()+120))
    centers.sort()
    visual=[.19,.22,.26,.29,.32]
    rates=[]
    for rpm,(x,y),read in zip([3,3.5,4,4.5,5],centers,visual,strict=True):
        value=.18+(402-y)*(.33-.18)/(402-136)
        # Two-pixel scale reading allowance does not describe physical calibration uncertainty.
        delta=2*(.33-.18)/(402-136)
        assert abs(value-read)<=delta
        rates.append([rpm,read,x,y,value,delta,digest(source)])
    write_csv(Path("data/manifests/HEA25-figure4-calibration.csv"),
              ["rpm","visual_g_s","center_x_px","center_y_px","pixel_g_s","read_error_g_s","pdf_sha256"],rates)
