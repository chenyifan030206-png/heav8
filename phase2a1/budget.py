"""Compare three 12-build budgets using candidate-minus-reference estimability."""
import csv
from pathlib import Path
import numpy as np

SCHEMES = {
    "S1": (3, 0, [(2, 2), (1, 1, 1, 1)]),
    "S2": (2, 1, [(2, 2), (1, 1, 1, 1)]),
    "S3": (3, 1, [(2, 1), (1, 1, 1)]),
}


def results():
    for scheme, (n_dev_ref, n_sealed_ref, layouts) in SCHEMES.items():
        for layout in layouts:
            recipes = np.repeat(np.arange(6+len(layout)), [n_dev_ref+n_sealed_ref,*([1]*5),*layout])
            blocks = np.r_[[0]*n_dev_ref,[1]*n_sealed_ref,[0]*5,[1]*sum(layout)]
            for split in (False, True):
                design = np.eye(6+len(layout))[recipes]
                if split:
                    design = np.column_stack([design,blocks])
                contrast = np.eye(design.shape[1])[6:6+len(layout)]-np.eye(design.shape[1])[0]
                weight, _, rank, _ = np.linalg.lstsq(design.T,contrast.T,rcond=None)
                valid = np.allclose(design.T@weight,contrast.T,atol=1e-10)
                cov = weight.T@weight if valid else np.full((len(layout),len(layout)),np.nan)
                reference_df = (n_dev_ref+n_sealed_ref-1-int(split and n_sealed_ref>0))
                for sigma in (.1,.3,.6):
                    for j,n in enumerate(layout):
                        yield dict(scheme=scheme,layout="+".join(map(str,layout)),
                            block="different" if split else "same",builds=len(recipes),tensile_slots=2*len(recipes),
                            dev_ref=n_dev_ref,dev_contrasts=5,sealed_ref=n_sealed_ref,
                            candidate_builds=sum(layout),candidate_recipes=len(layout),candidate=j+1,
                            builds_at_candidate=n,rank=rank,columns=design.shape[1],estimable=valid,
                            dev_reference_df=n_dev_ref-1,reference_df_after_unseal=reference_df,
                            candidate_pure_error_df=sum(layout)-len(layout),
                            total_pure_error_df=reference_df+sum(layout)-len(layout),
                            variance_per_sigma2=cov[j,j] if valid else "NA",
                            shared_reference_cov_per_sigma2=cov[j,(j+1)%len(layout)] if valid else "NA",
                            assumed_sigma=sigma,se=sigma*np.sqrt(cov[j,j]) if valid else "NA")


if __name__=="__main__":
    rows=list(results())
    path=Path(__file__).with_name("multilayer_budget_sensitivity.csv")
    with path.open("w",encoding="utf-8",newline="") as file:
        writer=csv.DictWriter(file,fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)
