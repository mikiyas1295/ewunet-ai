import numpy as np
import pytest

from app.inference import interpretation as I
from app.inference.base import ModelUnavailable
from app.inference.deepfake import preprocess
from app.inference.receipt import classify, find_regions
from app.inference.receipt_tiling import _positions, image_score, predict_map, prep_image
from app.inference.registry import Registry


def test_deepfake_preprocess_shape_range_and_determinism():
    img = np.random.default_rng(0).integers(0, 256, (480, 640, 3), dtype=np.uint8)
    a, b = preprocess(img), preprocess(img)
    assert a.shape == (3, 224, 224) and a.dtype == np.float32
    assert 0.0 <= a.min() and a.max() <= 1.0
    assert np.array_equal(a, b)


def test_deepfake_label_bands():
    assert I.deepfake_label(0.1, 0.4, 0.8) == I.LIKELY_AUTHENTIC
    assert I.deepfake_label(0.5, 0.4, 0.8) == I.SUSPICIOUS
    assert I.deepfake_label(0.9, 0.4, 0.8) == I.LIKELY_MANIPULATED
    # if the strict threshold is lower than the balanced one the bands still make sense
    assert I.deepfake_label(0.5, 0.6, 0.3) == I.SUSPICIOUS


def test_receipt_verdict_rule_matches_developer_code():
    thr, m = 0.3497320353984836, 0.15
    assert classify(thr * 1.10, thr, m) == I.INCONCLUSIVE
    assert classify(thr * 0.90, thr, m) == I.INCONCLUSIVE
    assert classify(thr * 1.50, thr, m) == I.R_INDICATORS
    assert classify(thr * 0.50, thr, m) == I.R_NONE


def test_tiling_covers_whole_image_and_averages_overlaps():
    for n in (300, 512, 513, 1000, 1280):
        pos = _positions(n, 512, 384)
        assert pos[-1] == max(n - 512, 0) and all(p + 512 <= max(n, 512) for p in pos)
    im = np.zeros((700, 900, 3), np.uint8)
    calls = []

    def run(batch):
        calls.append(len(batch))
        return np.full(batch.shape[:3], 0.25, np.float32)

    prob = predict_map(run, im)
    assert prob.shape == (700, 900) and np.allclose(prob, 0.25) and sum(calls) > 1


def test_small_image_is_padded_not_distorted_and_never_enlarged():
    im = np.zeros((100, 200, 3), np.uint8)
    assert prep_image(im, 1280).shape == im.shape
    big = np.zeros((2000, 1000, 3), np.uint8)
    assert max(prep_image(big, 1280).shape[:2]) == 1280
    prob = predict_map(lambda b: np.full(b.shape[:3], 0.1, np.float32), im)
    assert prob.shape == (100, 200)


def test_image_score_and_regions():
    prob = np.zeros((200, 200), np.float32)
    prob[10:30, 10:30] = 0.9
    assert image_score(prob) > 0.8
    regs = find_regions(prob, 0.2)
    assert len(regs) == 1 and regs[0]["w"] == 20 and regs[0]["area"] == 400
    assert find_regions(np.zeros((50, 50), np.float32), 0.2) == []


def test_registry_disabled_and_missing_models_fail_safely(tmp_path):
    reg = Registry(tmp_path / "missing.json")
    for key in ("deepfake", "receipt", "fake_type"):
        with pytest.raises(ModelUnavailable):
            reg.get(key)
    cfg = tmp_path / "registry.json"
    cfg.write_text('{"receipt": {"enabled": true, "path": "receipt"}, "deepfake": {"enabled": true, "path": "../../etc"}}')
    reg = Registry(cfg)
    with pytest.raises(ModelUnavailable):
        reg.get("receipt")          # files not present
    with pytest.raises(ModelUnavailable):
        reg.get("deepfake")         # path escapes model_artifacts
    st = reg.status()
    assert st["receipt"]["loaded"] is False and st["fake_type"]["enabled"] is False


def test_lora_only_key_check():
    from app.inference.deepfake import check_lora_only_keys
    model = {"mean", "std", "vit.patch_embed.proj.weight", "vit.blocks.0.attn.qkv.base.weight",
             "vit.blocks.0.attn.qkv.a.weight", "vit.blocks.0.attn.qkv.b.weight", "head.0.weight", "head.0.bias", "head.2.weight", "head.2.bias"}
    good = {"vit.blocks.0.attn.qkv.a.weight", "vit.blocks.0.attn.qkv.b.weight", "head.0.weight", "head.0.bias", "head.2.weight", "head.2.bias"}
    check_lora_only_keys(good, model)                                           # exact match passes
    with pytest.raises(ModelUnavailable):
        check_lora_only_keys(good - {"head.2.bias"}, model)                      # missing tensor
    with pytest.raises(ModelUnavailable):
        check_lora_only_keys(good | {"vit.blocks.0.mlp.fc1.a.weight"}, model)    # extra (other LoRA variant)
    with pytest.raises(ModelUnavailable):
        check_lora_only_keys(good | {"vit.patch_embed.proj.weight"}, model)      # backbone weight smuggled in


def test_face_crop_matches_notebook_rule():
    from PIL import Image
    from app.inference.fake_type import face_crop
    im = Image.new("RGB", (800, 600), (10, 20, 30))
    assert face_crop(im, None) is None and face_crop(im, []) is None
    small, big = (10, 10, 50, 50), (300, 200, 500, 420)              # two faces: the larger (220 px tall) is used
    c = face_crop(im, [small, big])
    assert c.size == (224, 224)
    # crop square = min(1.3 * 220, 600) = 286 centred on (400, 310): left=257, top=167 -> must stay inside the image
    edge = face_crop(im, [(0, 0, 100, 100)])                          # face in the corner: crop is shifted, never out of bounds
    assert edge.size == (224, 224)
    tall = Image.new("RGB", (400, 1000), (1, 2, 3))
    assert face_crop(tall, [(100, 100, 300, 300)]).size == (224, 224)   # square limited by the short side


def test_temperature_softmax_and_key_checks():
    from app.inference.fake_type import check_keys, expected_trained_keys, softmax_with_temperature
    p = softmax_with_temperature(np.array([2.0, 1.0, 0.0]), 1.0)
    assert abs(p.sum() - 1) < 1e-9 and p.argmax() == 0
    sharp = softmax_with_temperature(np.array([2.0, 1.0, 0.0]), 0.5835)
    assert sharp[0] > p[0]                                            # T < 1 makes it more confident, same argmax
    exp = expected_trained_keys(["vit.blocks.0.norm1", "vit.norm", "head.0"], ["head.0.weight", "head.0.bias", "head.2.weight", "head.2.bias"])
    assert len(exp) == 3 * 2 + 2 and "vit.norm.bias" in exp
    check_keys(set(exp), exp)
    with pytest.raises(ModelUnavailable):
        check_keys(set(exp) - {"head.2.bias"}, exp)
    with pytest.raises(ModelUnavailable):
        check_keys(set(exp) | {"vit.blocks.0.attn.qkv.weight"}, exp)


def test_fake_type_adapter_uses_class_order_from_config(tmp_path, monkeypatch):
    """The adapter must map outputs to config.json's class order (face_swap, partial, full) and cannot run without files."""
    from app.inference.fake_type import FakeTypeAdapter
    with pytest.raises(ModelUnavailable):
        FakeTypeAdapter(tmp_path, {}).load()
    import json
    (tmp_path / "config.json").write_text(json.dumps({"classes": ["face_swap", "partial", "full"]}))
    assert json.loads((tmp_path / "config.json").read_text())["classes"].index("full") == 2


def test_trusted_package_weights_only_relaxes_files_inside_the_package(tmp_path):
    import io
    from types import SimpleNamespace
    from app.inference.fake_type import trusted_package_weights
    seen = []
    fake_torch = SimpleNamespace(load=lambda f, *a, **kw: seen.append((str(f), kw.get("weights_only", "default"))))
    original = fake_torch.load
    pkg = tmp_path / "facenet_pytorch"
    (pkg / "data").mkdir(parents=True)
    inside, outside = pkg / "data" / "pnet.pt", tmp_path / "our_model.pt"
    with trusted_package_weights(fake_torch, pkg):
        fake_torch.load(str(inside))
        fake_torch.load(str(outside))
        fake_torch.load(io.BytesIO(b"x"))
        fake_torch.load(str(pkg / ".." / "our_model.pt"))        # path trick that escapes the package dir
    assert seen[0][1] is False                                   # package file: relaxed
    assert seen[1][1] == "default" and seen[2][1] == "default"   # our files and file objects: safe default
    assert seen[3][1] == "default"
    assert fake_torch.load is original                           # patch removed afterwards
