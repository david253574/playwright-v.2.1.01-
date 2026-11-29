"""
threads_engine.browser.hardware_profile
---------------------------------------
Native hardware alignment and dynamic version synchronization for Linux Mint hosts.
Completely eliminates synthetic Windows spoofing, SwiftShader software fallbacks,
and invasive JavaScript prototype monkey-patches.
"""

import platform
import re
import subprocess
from typing import Dict, List, Optional
from threads_engine.config import HardwareProfile


class HardwareProfileManager:
    """
    Manages host environment alignment, dynamic binary version extraction,
    and native Linux hardware acceleration flags.
    """

    def __init__(self, profile: Optional[HardwareProfile] = None):
        self.profile = profile or HardwareProfile()
        self._align_host_kernel()

    def _align_host_kernel(self):
        """Extracts the true Linux host kernel release to ensure authentic Sec-Ch-Ua alignment."""
        try:
            kernel_release = platform.release()
            if kernel_release:
                self.profile.kernel_version = kernel_release.split("-")[0]
                self.profile.sec_ch_ua_platform_version = f'"{self.profile.kernel_version}"'
        except Exception:
            pass

    def sync_browser_version(self, browser_version: str):
        """
        Dynamically synchronizes User-Agent and Sec-Ch-Ua-* Client Hints with the
        exact underlying Chromium binary version down to the minor build.
        Completely eliminates fingerprint/binary drift flags.
        """
        if not browser_version:
            return

        self.profile.browser_version = browser_version
        major = browser_version.split(".")[0]

        # Aligned User-Agent matching Linux x86_64 and exact Chromium build
        self.profile.user_agent = (
            f"Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
            f"(KHTML, like Gecko) Chrome/{browser_version} Safari/537.36"
        )

        # Standard Brand list formatted per W3C Client Hints specification
        self.profile.sec_ch_ua = (
            f'"Chromium";v="{major}", "Google Chrome";v="{major}", "Not?A_Brand";v="99"'
        )

        # High-entropy full version list matching exact binary release
        self.profile.sec_ch_ua_full_version_list = (
            f'"Chromium";v="{browser_version}", '
            f'"Google Chrome";v="{browser_version}", '
            f'"Not?A_Brand";v="99.0.0.0"'
        )

    def extract_version_from_executable(self, executable_path: str) -> str:
        """
        Queries the Chromium executable directly prior to launch to determine
        its exact version string in milliseconds without spawning a browser window.
        """
        try:
            res = subprocess.run(
                [executable_path, "--version"],
                capture_output=True,
                text=True,
                timeout=5,
            )
            match = re.search(r"(\d+\.\d+\.\d+\.\d+)", res.stdout)
            if match:
                version = match.group(1)
                self.sync_browser_version(version)
                return version
        except Exception:
            pass
        return self.profile.browser_version

    def get_hardware_acceleration_flags(self) -> List[str]:
        """
        Returns Chromium launch arguments enforcing real native Linux GPU rendering.
        
        Configures ANGLE to bind directly to the native desktop OpenGL/Mesa driver
        (--use-gl=angle, --use-angle=gl), completely purging Google's SwiftShader
        software fallback without requiring detectable JavaScript prototype monkey-patches.
        """
        return [
            # Direct ANGLE binding to native Linux Mesa desktop OpenGL
            "--use-gl=angle",
            "--use-angle=gl",
            # Hardware GPU rasterization and zero-copy video decoding
            "--enable-gpu-rasterization",
            "--enable-zero-copy",
            "--enable-features=VaapiVideoDecoder,VaapiIgnoreDriverChecks",
            "--ignore-gpu-blocklist",
            # Isolate Origins workaround to ensure stable CDP event dispatching
            "--disable-features=IsolateOrigins,site-per-process",
            # Color space alignment matching physical display sRGB
            "--force-color-profile=srgb",
            # Linux sandbox flags for reliable containerized/root execution
            "--no-sandbox",
            "--disable-setuid-sandbox",
        ]

    def get_aligned_headers(self) -> Dict[str, str]:
        """
        Produces aligned Client Hints headers matching the host Linux Mint environment.
        Eliminates Windows masquerading inconsistencies.
        """
        return {
            "sec-ch-ua": self.profile.sec_ch_ua,
            "sec-ch-ua-mobile": self.profile.sec_ch_ua_mobile,
            "sec-ch-ua-platform": self.profile.sec_ch_ua_platform,
            "sec-ch-ua-platform-version": self.profile.sec_ch_ua_platform_version,
            "sec-ch-ua-arch": self.profile.sec_ch_ua_arch,
            "sec-ch-ua-bitness": self.profile.sec_ch_ua_bitness,
            "sec-ch-ua-full-version-list": self.profile.sec_ch_ua_full_version_list,
        }
