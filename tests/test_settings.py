import pytest

from faceswap.pipeline.settings import PRESETS, Settings, preset


def test_defaults_are_valid():
    s = Settings()
    assert s.boost == 2
    assert s.enhancer == "gfpgan"


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("boost", 3),
        ("enhancer", "magic"),
        ("det_threshold", 1.5),
        ("target_mode", "everyone"),
        ("regions", ("ears",)),
        ("det_size", 1000),
        ("det_size", 4096),
    ],
)
def test_invalid_values_are_rejected(field, value):
    with pytest.raises(ValueError, match=field):
        Settings(**{field: value})


def test_from_dict_ignores_unknown_keys_and_coerces():
    s = Settings.from_dict({"boost": "4", "enhancer": "none", "hack": True, "regions": ["skin", "nose"]})
    assert s.boost == 4
    assert s.enhancer is None
    assert s.regions == ("skin", "nose")


def test_override_wins_over_input():
    s = Settings.from_dict({"target_mode": "all"}, target_mode="largest")
    assert s.target_mode == "largest"


def test_required_models_follow_options():
    assert "xseg_1" not in Settings(occlusion=False, enhancer=None).required_models()
    keys = Settings(occlusion=True, enhancer="codeformer").required_models()
    assert {"xseg_1", "codeformer", "inswapper_128_fp16"} <= set(keys)


@pytest.mark.parametrize("name", list(PRESETS))
def test_presets_build(name):
    assert isinstance(preset(name), Settings)


def test_presets_set_the_same_keys():
    # switching presets in the UI must fully replace the previous one
    keys = {name: set(values) - {"enhancer_strength", "codeformer_fidelity"} for name, values in PRESETS.items()}
    assert keys["fast"] == keys["balanced"] == keys["best"]


def test_unknown_preset():
    with pytest.raises(KeyError):
        preset("ultra")


def test_keep_mouth_drops_lip_regions():
    regions = Settings(keep_mouth=True).mask_regions()
    assert "mouth" not in regions
    assert "upper-lip" not in regions
    assert "nose" in regions


def test_no_parser_means_no_regions():
    assert Settings(face_parser=False, keep_mouth=True).mask_regions() is None


def test_roundtrip():
    s = Settings(boost=4, enhancer="gpen", selected=(1, 2))
    assert Settings.from_dict(s.to_dict()) == s
