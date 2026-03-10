"""Test audio device probing functionality."""

import pytest
from src.input.device_probe import (
    get_available_input_devices,
    get_available_output_devices,
)


class TestDeviceProbing:
    """Tests for audio device detection and probing."""

    def test_get_available_input_devices_returns_list(self):
        """Test that get_available_input_devices returns a list."""
        devices = get_available_input_devices()
        assert isinstance(devices, list)

    def test_available_input_devices_have_required_keys(self):
        """Test that returned input devices have required dictionary keys."""
        devices = get_available_input_devices()
        for device in devices:
            assert "id" in device
            assert "name" in device
            assert "channels" in device
            assert isinstance(device["id"], int)
            assert isinstance(device["name"], str)
            assert isinstance(device["channels"], int)
            assert device["channels"] > 0

    def test_get_available_output_devices_returns_list(self):
        """Test that get_available_output_devices returns a list."""
        devices = get_available_output_devices()
        assert isinstance(devices, list)

    def test_available_output_devices_have_required_keys(self):
        """Test that returned output devices have required dictionary keys."""
        devices = get_available_output_devices()
        for device in devices:
            assert "id" in device
            assert "name" in device
            assert "channels" in device
            assert isinstance(device["id"], int)
            assert isinstance(device["name"], str)
            assert isinstance(device["channels"], int)
            assert device["channels"] > 0

    def test_input_devices_have_valid_ids(self):
        """Test that input device IDs are valid."""
        devices = get_available_input_devices()
        for device in devices:
            # Device ID should be non-negative
            assert device["id"] >= 0

    def test_output_devices_have_valid_ids(self):
        """Test that output device IDs are valid."""
        devices = get_available_output_devices()
        for device in devices:
            # Device ID should be non-negative
            assert device["id"] >= 0
