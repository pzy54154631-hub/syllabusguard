import itertools
import numpy as np
import pytest
from pydantic import ValidationError

from syllabusguard.learner_models import (BKTParameters, ConceptBaseRate, PFA, ConstrainedBKT, PooledBKT,
    _expected_counts, evaluate, fit_bkt, metrics)
from syllabusguard.schemas import ResponseEvent


@pytest.mark.parametrize("kwargs", [
    {"a": 40, "b": 0}, {"a": -40, "b": -39}, {"a": -2, "b": -38}, {"b": -1000}, {"a": -1000}, {"a": np.inf}, {"b": np.nan},
    {"initial": 0}, {"initial": 1}, {"initial": np.nan}, {"learn": -0.1}, {"learn": 1.1}, {"learn": np.inf},
])
def test_bkt_rejects_invalid_floating_point_probabilities(kwargs):
    with pytest.raises(ValueError):
        BKTParameters(**kwargs)
    assert BKTParameters(learn=0).learn == 0 and BKTParameters(learn=1).learn == 1


def event(i,correct, learner="a",concept="c"):
    return ResponseEvent(learner_id=learner,concept_id=concept,item_id=f"item{i}",sequence=i,correct=bool(correct))


def test_forward_backward_matches_exact_path_enumeration():
    params=BKTParameters()
    observations=[0,1,1,0]
    transition=np.array([[1-params.learn,params.learn],[0,1]])
    q=params.emissions
    paths=[]
    for path in itertools.product(range(2),repeat=len(observations)):
        p=[1-params.initial,params.initial][path[0]]
        for t,(s,y) in enumerate(zip(path,observations)):
            p*=q[s] if y else 1-q[s]
            if t:
                p*=transition[path[t-1],s]
        paths.append((path,p))
    total=sum(p for _,p in paths)
    starts,trans,occupied,hits,ll=_expected_counts([np.array([observations])],params)
    assert np.exp(ll)==pytest.approx(total)
    assert starts[1]==pytest.approx(sum(p for path,p in paths if path[0])/total)
    assert trans[0,1]==pytest.approx(sum(p for path,p in paths if path[0]==0 and path[-1]==1)/total)
    assert occupied.sum()==pytest.approx(4)
    assert hits.sum()==pytest.approx(2)


@pytest.mark.parametrize("ys",[[[0]*8]*4,[[1]*8]*3,[[1,1,0,0],[0,1,0,1]],[[0],[1]]])
def test_em_identifiability_and_finiteness(ys):
    params=fit_bkt(ys)
    g,q1=params.emissions
    assert 0<g<q1<1 and g+1-q1<1


@pytest.mark.parametrize("klass",[PFA,PooledBKT,ConstrainedBKT,ConceptBaseRate])
def test_temporal_held_out_groups(klass):
    train=[event(i,i%2) for i in range(12)]
    test=[event(i,i>=3,"b") for i in range(8)]
    model=klass()
    result=evaluate(model,train,list(reversed(test)))
    assert sum(b["n"] for b in result["calibration_bins"])==8
    with pytest.raises(ValueError):
        evaluate(model,train,train)
    model.fit(train)
    with pytest.raises(ValueError):
        model.observe("I already knew this")
    with pytest.raises(ValidationError):
        event(0,1).model_validate({**event(0,1).model_dump(),"hinted":True})


def test_pfa_history_is_strictly_prior():
    model=PFA().fit([event(i,i>=3) for i in range(12)])
    p0=model.predict("new","c")
    assert model.history["new","c"]==[0,0]
    model.observe(event(0,True,"new"))
    assert model.history["new","c"]==[1,0] and 0<p0<1
    with pytest.raises(ValueError):
        model.observe(event(0,False,"new"))
    assert model.history["new","c"]==[1,0]
    assert metrics([.25,.75],[0,1])["brier"]==pytest.approx(.0625)
