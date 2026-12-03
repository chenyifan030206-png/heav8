"""Untrained synthetic simulator preview. No empirical material labels are used."""
import numpy as np

from .energy_mass import line_budgets
from .geometry import section_proxy
from .latent_material_state import HELD_OUT, TRAIN_FAMILIES, latent
from .mechanical_response import decode
from .observation import Observation
from .thermal_memory import memory


def sample(seed, split, n=12):
    rng = np.random.default_rng(seed)
    family = str(rng.choice({"train":TRAIN_FAMILIES,"dev":TRAIN_FAMILIES,"stress":HELD_OUT}[split]))
    length, noise = rng.uniform(.2,3), rng.uniform(.02,.30)
    hetero = rng.random() < .30
    coupling = 0 if rng.random() < .35 else rng.uniform(-1,1)
    p, v, feed = rng.uniform(.5,1.5,(3,n))
    nominal, absorbed, _, captured = line_budgets(p,v,feed,rng.uniform(.2,.8),rng.uniform(.25,.9))
    # Each row is an independent recipe/build, with separate event clocks.
    heat = np.array([memory(np.repeat(e,4), np.repeat(.5,4),rng.uniform(.5,2))[-1] for e in absorbed])
    geometry = section_proxy(captured, 1.0, rng.normal(0,.12,n), True)
    primary = latent(np.column_stack([nominal,captured,heat]),family,length,rng)
    noise_sd = noise * (0.7+0.6*(p-.5)) if hetero else np.full(n,noise)
    helper = coupling*primary+latent(np.column_stack([feed,v]),family,length,rng)
    z = np.column_stack([6+.15*primary, .2+.4*helper, 2+.2*primary])
    labels = decode(z + rng.normal(size=z.shape)*noise_sd[:,None])
    observations = []
    for i in range(n):
        for j,name in enumerate(("geometry","state_proxy","YS","UTS","EL")):
            scale = ("single_track","multilayer","tensile","tensile","tensile")[j]
            values = (geometry[i],helper[i],*labels[i])
            present = bool(rng.random()>.2)
            observations.append(Observation(f"{split}-{seed}",str(i),str(i),str(i) if j==0 else "",
                                            str(i) if j>=2 else "",f"{i}:{j}",name,scale,present,
                                            float(noise_sd[i]),f"synthetic/{family}/{i}/{name}",
                                            float(values[j]) if present else float("nan")))
    return dict(family=family,length=length,noise=noise,heteroscedastic=hetero,coupling=coupling,
                process=np.column_stack([p,v,feed]),observations=observations)
