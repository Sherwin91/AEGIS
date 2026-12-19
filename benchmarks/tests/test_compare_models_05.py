import numpy as np
import pytest

pytest.importorskip("sklearn")

from benchmarks.compare_models_05 import grouped_partition, metrics


def test_grouped_partitions_never_split_template_families():
    groups = np.repeat([f"family-{index}" for index in range(20)], 4)
    labels = np.tile([False, False, True, True], 20)
    texts = np.asarray([f"message {index}" for index in range(len(labels))])

    partition = grouped_partition(texts, labels, groups)
    group_sets = {key: set(groups[index]) for key, index in partition.items()}

    assert group_sets["train"].isdisjoint(group_sets["calibration"])
    assert group_sets["train"].isdisjoint(group_sets["validation"])
    assert group_sets["calibration"].isdisjoint(group_sets["validation"])
    assert all(len(set(labels[index])) == 2 for index in partition.values())


def test_operating_point_metrics_expose_full_confusion_and_calibration():
    result = metrics([True, True, False, False], [0.9, 0.4, 0.7, 0.1], 0.5)

    assert result["confusion_matrix"] == [[1, 1], [1, 1]]
    assert result["tp"] == result["tn"] == result["fp"] == result["fn"] == 1
    assert result["brier_score"] >= 0
    assert result["expected_calibration_error_10_bins"] >= 0
