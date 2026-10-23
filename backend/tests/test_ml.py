import numpy as np
import pytest
from PIL import Image
from app.ml.inference import ChestXrayEngine


def test_preprocessing_output_shape_with_stub(tmp_path):
    pytest.importorskip("torch")
    path = tmp_path / "x.png"
    Image.fromarray(np.tile(np.arange(256,dtype=np.uint8),(300,1))).save(path)
    engine = ChestXrayEngine()
    class Crop:
        def __call__(self,x): return x[:,22:278,:]
    class Resize:
        def __init__(self,_): pass
        def __call__(self,x): return np.asarray([np.array(Image.fromarray(x[0]).resize((224,224)))])
    class Datasets:
        normalize=staticmethod(lambda x,_:x)
        XRayCenterCrop=Crop
        XRayResizer=Resize
    engine.model=object(); engine.xrv=type("X",(),{"datasets":Datasets})
    tensor,_=engine.preprocess(path)
    assert tuple(tensor.shape)==(1,1,224,224)


@pytest.mark.skipif(__import__("os").getenv("RUN_MODEL_TEST")!="1", reason="requires downloaded verified model weights")
def test_real_model_is_deterministic(tmp_path):
    path=tmp_path/"fixed.png"; Image.fromarray(np.tile(np.arange(256,dtype=np.uint8),(256,1))).save(path)
    engine=ChestXrayEngine(); a=engine.analyze(path); b=engine.analyze(path)
    assert np.allclose([x["score"] for x in a.predictions],[x["score"] for x in b.predictions])
    assert a.heatmap.shape[:2]==(256,256)

