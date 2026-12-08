import numpy as np
from numpy.testing import assert_allclose
from performance316l.run import dataset
from specific316l.models import features, ordinary

from .model import crossfit_errors, feasible, joint_mean, random_reference, scenarios
from .run import CONFIG, arrays


def test_input_contract_and_fixed_spot():
    x, y = arrays(dataset("publication"))
    assert x.shape == (25, 4)
    assert np.count_nonzero(x[:,3] == 4) == 13
    assert_allclose(features(x, "log"), np.log(x[:, :3]))
    assert_allclose(features(x, "log_spot"), np.log(x))
    for bound, count in (("strict",3),("wide",8)):
        assert feasible(y[:,:2], CONFIG["constraints"][bound]).sum() == count


def test_pipeline_matches_frozen_gp_and_query_isolation():
    x, y = arrays(dataset("publication"))
    a = np.arange(12)
    b = np.arange(12,25)
    first = joint_mean(x[a], y[a,:2], x[b], "TrendGP", "log", CONFIG)
    expected = ordinary(x[a], y[a,0], x[b], "TrendGP", (2,.12), "log")
    assert_allclose(first[:,0], expected)
    feature4 = joint_mean(x[a], y[a,:2], x[b], "TrendGP", "log_spot", CONFIG)
    assert_allclose(feature4[0], joint_mean(x[a], y[a,:2], x[b[:1]], "TrendGP","log_spot",CONFIG)[0])
    e1 = crossfit_errors(x[a], y[a,:2], "TrendGP", "log_spot", CONFIG, 42)
    y[b] = y[b[::-1]]
    e2 = crossfit_errors(x[a], y[a,:2], "TrendGP", "log_spot", CONFIG, 42)
    assert_allclose(e1, e2)
    assert_allclose(feature4, joint_mean(x[a], y[a,:2], x[b], "TrendGP", "log_spot", CONFIG))


def test_joint_probability_preserves_dependence():
    config = {"margin_sd": [], "joint_probability": [.25]}
    mean = np.array([[1., 12.]])
    errors = np.array([[.1, 5.],[-.2,0.]])
    points = list(scenarios(mean, errors, CONFIG["constraints"]["strict"], config))
    assert points[0][2][0]
    assert points[0][3][0] == 0
    assert not points[1][2][0]
    shifted = list(scenarios(mean, errors*np.array([1.,-1.])+[0,-1], (.9,6,14), config))
    assert shifted[0][3][0] == .5


def test_count_matched_random_and_degenerate_case():
    hv = np.array([800.,850.,840.])
    ok = np.array([False,True,True])
    score = random_reference(hv,ok,2,845.,850.)
    assert_allclose(score, [4/3,2/3,1.,10/3,5/3])
    all_bad = random_reference(hv,~(hv>0),1,845.,-np.inf)
    assert all_bad[:3] == (0.,0.,0.)
    assert np.isnan(all_bad[3])


def test_replay_evidence_and_recipe_folds():
    import pandas as pd
    from .run import HERE

    results = HERE / "results"
    t = pd.read_csv(results / "constrained_replay_metrics.csv")
    strict = t.query("domain=='all' and model=='TrendGP' and rule=='point' and constraint=='strict'").set_index("mode")
    assert tuple(strict.loc["log", ["picks","feasible_picks","refused","improved","opportunity"]]) == (135,25,111,15,84)
    assert tuple(strict.loc["log_spot", ["picks","feasible_picks","refused","improved","opportunity"]]) == (117,65,104,50,84)
    member = pd.read_csv(results / "training_membership.csv.gz")
    query = pd.read_csv(results / "heldout_predictions.csv.gz")
    key = ["domain","protocol","seed","fold","budget","recipe"]
    assert member.merge(query[key].drop_duplicates(),on=key).empty


def test_copper_provenance_and_overlapping_nominal_recipes():
    import pandas as pd
    from .run import HERE

    copper = pd.read_csv(HERE / "results/cuczr_published_values.csv")
    assert len(copper) == 49 and copper.recipe.nunique() == 47
    table = copper[copper.table == 9]
    assert table.recipe.nunique() == 25
    speed = copper[copper.table == 7]
    assert speed.P_W.unique().tolist() == [500.]
    assert speed.v_mm_min.tolist() == list(range(480,901,60))
