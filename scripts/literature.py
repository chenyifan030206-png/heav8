"""Resolve locked literature citations with Crossref and retain verification stage."""
from concurrent.futures import ThreadPoolExecutor
import csv
import json
from urllib.request import Request,urlopen
from pathlib import Path

ITEMS = [
("10.3390/ma18194463","HEA25 experimental single-pass tables","Tables 4/5 and Figure 4","FULL_TEXT"),
("10.3390/ma17174243","HEA16 independent-domain conditions and labels","Table 4 and methods","FULL_TEXT"),
("10.1007/s40194-026-02629-2","IN718 whole-track profile representation","Appendix Tables 4/5","FULL_TEXT"),
("https://pmc.ncbi.nlm.nih.gov/articles/PMC12351335/","SS316L parameter and geometry benchmark","Tables 2/3","FULL_TEXT"),
("10.1184/R1/26065804","SS316L repository identity and rights","DataCite registry, file access blocked","METADATA"),
("10.1016/j.jmapro.2025.01.039","Companion SS316L publication, same experiment","Publisher landing page","METADATA"),
("10.5281/zenodo.19727700","Ti64 candidate recipes and selected macrographs","v1 parameter archive and record metadata","DATA"),
("https://www.sciencedirect.com/science/article/pii/S0017931023008621","Scaling-law literature anchor","Publisher PII","PENDING"),
("https://www.sciencedirect.com/science/article/abs/pii/S0030399226017950","Multi-fidelity single-track geometry anchor","Publisher PII","PENDING"),
("10.1038/s41586-024-08328-6","TabPFN v2 model family","Nature article","METADATA"),
("https://arxiv.org/abs/2609.17895","TabPFN 3.5 technical report","Technical report","METADATA"),
("https://huggingface.co/Prior-Labs/tabpfn_3_5","Official checkpoint inventory","Model card and LICENSE","FULL_TEXT"),
("10.1038/s41524-026-02089-8","In-context learning in materials","Publisher landing page","METADATA"),
("10.1002/qre.70293","Functional responses in AM","Publisher landing page","METADATA"),
("10.1038/s43588-025-00822-9","Multi-fidelity BO practice, expansion only","Publisher landing page","METADATA"),
("https://www.sciencedirect.com/science/article/pii/S2213846322001870","Process-window entropy acquisition context","Publisher PII","PENDING"),
("10.1038/s41524-026-02226-3","Bgolearn active learning context","Publisher landing page","METADATA"),
("https://arxiv.org/abs/2611.12491","Tabular foundation models in BO","Preprint","METADATA"),
("https://scikit-learn.org/stable/auto_examples/model_selection/plot_nested_cross_validation_iris.html","Nested CV rationale","Official documentation","REFERENCE"),
("10.1016/j.jmrt.2025.09.119","CoCrFeNiMn morphology optimization context","Publisher landing page","METADATA"),
("https://www.mdpi.com/2079-6412/14/11/1394","Hardness profiles under different cladding regimes","Publisher abstract/method snippets","CANDIDATE"),
("https://www.mdpi.com/2079-6412/11/11/1402","Review lead for feed effects at matched power and speed","Publisher abstract/method snippets","CANDIDATE"),
("https://www.sciencedirect.com/science/article/pii/S0030402620312833","Separate variation of power, speed and feed","Publisher abstract","CANDIDATE"),
("https://research.monash.edu/files/242350725/242350472_oa.pdf","Single-track design and energy descriptors in HEA DLD","Author repository PDF","CANDIDATE"),
]
STATIC={
ITEMS[3][0]:("Dataset of process parameters, melt track geometry, powder catchment, and particle stream measurements for the laser beam directed energy deposition of AISI 316L","Colin Ancalmo; Sneha Prabha Narra","2025","published article"),
ITEMS[4][0]:("Dataset of AISI 316L melt track dimensions, powder catchment efficiency, and particle stream measurements for laser beam directed energy deposition","Colin Ancalmo; Sneha Prabha Narra","2025","data repository"),
ITEMS[6][0]:("Direct energy deposition by laser (DED-LB) of Ti-6Al-4V alloy powder Open Repository","Jorge L. Arias; Sara Carracelas; Alexandre Martín-Mestres; Roberto Alonso; Esteban Vázquez","2026","data repository"),
ITEMS[10][0]:("TabPFN-3.5 technical report","Prior Labs","2026","technical report"),
ITEMS[11][0]:("TabPFN-3.5 model card and license","Prior Labs","2026","model card"),
ITEMS[17][0]:("Out-of-the-Box Tabular Foundation Models for BO in Materials Discovery","","2026","preprint"),
ITEMS[18][0]:("Nested versus non-nested cross-validation","scikit-learn contributors","","official documentation"),
}
def metadata(item):
    identifier,mechanism,where,stage=item
    info=STATIC.get(identifier,("","","",""))
    access_error=""
    if identifier.startswith("10.") and identifier not in STATIC:
        try:
            req=Request("https://api.crossref.org/works/"+identifier,headers={"User-Agent":"HEAv8-study bibliographic metadata audit"})
            with urlopen(req,timeout=9) as response:
                article=json.load(response)["message"]
            info=(article["title"][0],"; ".join(a.get("given","")+" "+a.get("family","") for a in article.get("author",[])),
                  article["published"]["date-parts"][0][0],article["type"])
        except Exception as e:
            access_error=str(e)
    return [identifier,*info,"2026-12-01",stage,mechanism,where,stage=="FULL_TEXT",access_error]
def main():
    with ThreadPoolExecutor(max_workers=8) as executor:
        rows=list(executor.map(metadata,ITEMS))
    with Path("references/literature.csv").open("x",encoding="utf-8",newline="") as file:
        writer=csv.writer(file,lineterminator="\n")
        writer.writerow(["doi_or_url","title","authors","year","publication_status","checked_date",
                         "evidence_level","relevant_mechanism","data_location","full_text_verified","access_error"])
        writer.writerows(rows)
if __name__=="__main__":
    main()
