#!/usr/bin/env python3
"""Unit tests for system_files/usr/lib/otelax-panel/network.py using simulated nmcli."""

import subprocess
import sys
import unittest
from pathlib import Path
from typing import List, Sequence

REPO_ROOT = Path(__file__).resolve().parent.parent
PANEL_LIB = REPO_ROOT / "system_files" / "usr" / "lib" / "otelax-panel"
sys.path.insert(0, str(PANEL_LIB))

import network  # noqa: E402


def make_runner(responses: dict):
    """Build a fake subprocess runner keyed by tuple of nmcli args (excluding binary)."""
    calls: List[List[str]] = []

    def runner(cmd: Sequence[str]) -> subprocess.CompletedProcess:
        cmd_list = list(cmd)
        calls.append(cmd_list)
        key = tuple(cmd_list[1:])
        if key in responses:
            val = responses[key]
            if isinstance(val, Exception):
                raise val
            return val
        raise AssertionError(f"Unexpected nmcli command: {cmd_list}")

    return runner, calls


class TestNetworkModule(unittest.TestCase):
    def test_parse_wifi_list_spaces_open_protected_and_escaped_colon(self):
        raw = "\n".join(
            [
                "*:Mi Casa WiFi 5G:85:WPA2 WPA3",
                " :Cafe Libre Centro:60:",
                " :Oficina\\:Piso 2:42:WPA2",
                " :Invitados:--:0:",
                " :Red Abierta Guion:35:--",
            ]
        )
        nets = network.parse_wifi_list(raw)
        # Empty/invalid signal line is handled gracefully, valid networks parsed
        self.assertEqual(len(nets), 4)

        self.assertEqual(nets[0].ssid, "Mi Casa WiFi 5G")
        self.assertEqual(nets[0].signal, 85)
        self.assertEqual(nets[0].security, "WPA2 WPA3")
        self.assertTrue(nets[0].in_use)
        self.assertTrue(nets[0].is_secured)

        self.assertEqual(nets[1].ssid, "Cafe Libre Centro")
        self.assertEqual(nets[1].signal, 60)
        self.assertEqual(nets[1].security, "")
        self.assertFalse(nets[1].in_use)
        self.assertFalse(nets[1].is_secured)

        self.assertEqual(nets[2].ssid, "Oficina:Piso 2")
        self.assertEqual(nets[2].signal, 42)
        self.assertTrue(nets[2].is_secured)

        self.assertEqual(nets[3].ssid, "Red Abierta Guion")
        self.assertEqual(nets[3].signal, 35)
        self.assertFalse(nets[3].is_secured)

    def test_parse_device_status_filters_ethernet_and_wifi(self):
        raw = "\n".join(
            [
                "enp3s0:ethernet:connected:Wired connection 1",
                "wlp2s0:wifi:disconnected:",
                "lo:loopback:connected (externally):lo",
                "docker0:bridge:connected (externally):docker0",
            ]
        )
        devices = network.parse_device_status(raw)
        self.assertEqual(len(devices), 2)
        self.assertEqual(devices[0].device, "enp3s0")
        self.assertEqual(devices[0].device_type, "ethernet")
        self.assertEqual(devices[0].state, "connected")
        self.assertEqual(devices[0].connection, "Wired connection 1")
        self.assertEqual(devices[1].device, "wlp2s0")
        self.assertEqual(devices[1].device_type, "wifi")
        self.assertEqual(devices[1].state, "disconnected")
        self.assertEqual(devices[1].connection, "")

    def test_list_wifi_networks_no_adapter_raises(self):
        runner, _ = make_runner(
            {
                ("-t", "-f", "DEVICE,TYPE,STATE,CONNECTION", "device", "status"): subprocess.CompletedProcess(
                    args=[],
                    returncode=0,
                    stdout="enp3s0:ethernet:connected:Wired connection 1\n",
                    stderr="",
                )
            }
        )
        with self.assertRaises(network.NoWifiAdapterError):
            network.list_wifi_networks(runner=runner)

    def test_nmcli_not_found_raises(self):
        def missing_runner(cmd: Sequence[str]):
            raise FileNotFoundError("nmcli not found")

        with self.assertRaises(network.NmcliNotFoundError):
            network.get_device_status(runner=missing_runner)

    def test_connect_wifi_success_protected_and_open(self):
        runner, calls = make_runner(
            {
                ("-t", "-f", "DEVICE,TYPE,STATE,CONNECTION", "device", "status"): subprocess.CompletedProcess(
                    args=[],
                    returncode=0,
                    stdout="wlp2s0:wifi:disconnected:\n",
                    stderr="",
                ),
                ("device", "wifi", "connect", "Mi Red Segura", "password", "clave123"): subprocess.CompletedProcess(
                    args=[],
                    returncode=0,
                    stdout="Device 'wlp2s0' successfully activated.\n",
                    stderr="",
                ),
                ("device", "wifi", "connect", "Cafe Libre"): subprocess.CompletedProcess(
                    args=[],
                    returncode=0,
                    stdout="Device 'wlp2s0' successfully activated.\n",
                    stderr="",
                ),
            }
        )
        network.connect_wifi("Mi Red Segura", password="clave123", runner=runner)
        network.connect_wifi("Cafe Libre", password=None, runner=runner)
        self.assertEqual(len(calls), 4)

    def test_connect_wifi_invalid_password_raises(self):
        runner, _ = make_runner(
            {
                ("-t", "-f", "DEVICE,TYPE,STATE,CONNECTION", "device", "status"): subprocess.CompletedProcess(
                    args=[],
                    returncode=0,
                    stdout="wlp2s0:wifi:disconnected:\n",
                    stderr="",
                ),
                ("device", "wifi", "connect", "Mi Red", "password", "mala"): subprocess.CompletedProcess(
                    args=[],
                    returncode=4,
                    stdout="",
                    stderr="Error: Connection activation failed: Secrets were required, but not provided.",
                ),
            }
        )
        with self.assertRaises(network.InvalidPasswordError):
            network.connect_wifi("Mi Red", password="mala", runner=runner)

    def test_connect_wifi_generic_failure_raises_connection_error(self):
        runner, _ = make_runner(
            {
                ("-t", "-f", "DEVICE,TYPE,STATE,CONNECTION", "device", "status"): subprocess.CompletedProcess(
                    args=[],
                    returncode=0,
                    stdout="wlp2s0:wifi:disconnected:\n",
                    stderr="",
                ),
                ("device", "wifi", "connect", "Red Inalcanzable"): subprocess.CompletedProcess(
                    args=[],
                    returncode=10,
                    stdout="",
                    stderr="Error: No network with SSID 'Red Inalcanzable' found.",
                ),
            }
        )
        with self.assertRaises(network.NetworkConnectionError):
            network.connect_wifi("Red Inalcanzable", runner=runner)

    def test_disconnect_device_success_and_error(self):
        runner, _ = make_runner(
            {
                ("device", "disconnect", "wlp2s0"): subprocess.CompletedProcess(
                    args=[],
                    returncode=0,
                    stdout="Device 'wlp2s0' successfully disconnected.\n",
                    stderr="",
                ),
                ("device", "disconnect", "wlan99"): subprocess.CompletedProcess(
                    args=[],
                    returncode=10,
                    stdout="",
                    stderr="Error: Device 'wlan99' not found.",
                ),
            }
        )
        network.disconnect_device("wlp2s0", runner=runner)
        with self.assertRaises(network.NetworkConnectionError):
            network.disconnect_device("wlan99", runner=runner)


if __name__ == "__main__":
    unittest.main(verbosity=2)
