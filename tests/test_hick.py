import math
from pathlib import Path
import random

import pytest
import yaml

from src.utils import participant_seed, resolve_block_order, summarize_trials


ROOT = Path(__file__).parents[1]


@pytest.mark.parametrize("profile", ["", "_qa", "_scripted_sim", "_sampler_sim"])
def test_choice_geometry_and_information(profile):
    cfg = yaml.safe_load((ROOT / f"config/config{profile}.yaml").read_text("utf8"))
    task, stimuli = cfg["task"], cfg["stimuli"]
    assert task["response_keys"] == list("asdfjkl;")
    for n in (2, 4, 8):
        labels = task["choice_sets"][str(n)]["condition_ids"]
        assert len(set(labels)) == n and task["trial_per_block"] % n == 0
        for i, label in enumerate(labels):
            spec = task["condition_specs"][label]
            pos = 5 - n//2 + i
            assert spec["target_position"] == pos
            assert spec["correct_key"] == spec["active_keys"][i] == task["response_keys"][pos-1]
            assert spec["information_bits"] == math.log2(n)
            assert spec["stimulus_probability"] == 1/n
            assert stimuli[spec["target_stim_id"]]["pos"] == stimuli[spec["active_outline_ids"][i]]["pos"]


def test_paired_schedule():
    task = yaml.safe_load((ROOT / "config/config.yaml").read_text("utf8"))["task"]
    assert len({tuple(resolve_block_order(i, task["block_orders"])) for i in range(101, 107)}) == 6
    rng = random.Random(participant_seed(task["plan_seed"], 101))
    sequences = []
    for n in resolve_block_order(101, task["block_orders"]):
        labels = task["choice_sets"][str(n)]["condition_ids"]
        ordered = [label[-1] for label in labels for _ in range(32//n)]
        random.Random(rng.randint(0, 99999)).shuffle(ordered)
        sequences.append("".join(ordered))
    assert sequences == ["84876746232245683118315312755746",
                         "35363544463644355463533644566556",
                         "44445554454545455454554454455545"]


def test_regression_and_omissions():
    rows = [dict(set_size=n, response_rt_s=0.25 + math.log2(n)*0.07, response_correct=True)
            for n in (2, 4, 8)]
    rows += [dict(set_size=2, response_rt_s=1.0, response_correct=False),
             dict(set_size=2, response_rt_s=None, response_timeout=True)]
    summary = summarize_trials(rows)
    assert summary["hick_slope_ms_per_bit"] == pytest.approx(70)
    assert summary["hick_intercept_ms"] == pytest.approx(250)
    assert summary["hick_r_squared"] == pytest.approx(1)
    assert summary["accuracy"] == 0.6 and summary["timeout_count"] == 1


def test_missing_or_constant_levels():
    rows = [dict(set_size=n, response_rt_s=0.45, response_correct=True) for n in (2,4,8)]
    assert math.isnan(summarize_trials(rows)["hick_r_squared"])
    assert math.isnan(summarize_trials(rows[1:])["hick_slope_ms_per_bit"])
    rows[0]["response_rt_s"] = -1
    assert math.isnan(summarize_trials(rows)["hick_slope_ms_per_bit"])
