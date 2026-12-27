import unittest
from unittest.mock import Mock, patch

import torch

from gradient_gym.config.models.execution import Execution
from gradient_gym.execution.devices import select_device
from gradient_gym.execution.diagnostics import check_placement


class HardwareTests(unittest.TestCase):
    def setUp(self) -> None:
        self.backend = Mock()
        self.backend.device = torch.device
        self.backend.cuda.is_available.return_value = False
        self.backend.backends.mps.is_available.return_value = False

    def test_missing_gpu_never_silently_selects_cpu(self) -> None:
        for config in (Execution(), Execution(require_gpu=False)):
            with self.assertRaises(RuntimeError):
                select_device(config, self.backend)
        with self.assertRaises(ValueError):
            Execution(device="cpu")
        debug = Execution(device="cpu", require_gpu=False)
        self.assertEqual(select_device(debug, self.backend), torch.device("cpu"))

    def test_cuda_uses_current_device_and_respects_override(self) -> None:
        self.backend.cuda.is_available.return_value = True
        self.backend.cuda.current_device.return_value = 1
        self.assertEqual(str(select_device(Execution(), self.backend)), "cuda:1")
        with self.assertRaises(RuntimeError):
            select_device(Execution(device="mps"), self.backend)

    @patch.dict("os.environ", {"PYTORCH_ENABLE_MPS_FALLBACK": "1"})
    def test_reject_mps_fallback(self) -> None:
        self.backend.backends.mps.is_available.return_value = True
        with self.assertRaisesRegex(RuntimeError, "FALLBACK"):
            select_device(Execution(), self.backend)

    def test_misplaced_model(self) -> None:
        with self.assertRaisesRegex(RuntimeError, "weight on cpu"):
            check_placement(torch.nn.Linear(1, 1), torch.device("mps:0"))

    def test_remote_mps_rejected(self) -> None:
        with self.assertRaises(ValueError):
            Execution(provider="huggingface", device="mps")
