"""
threads_engine.config
---------------------
Baseline configuration schema and data contracts for Meta Threads automation.
Defines hardware profiles, input cadence biometrics, proxy parameters, and Meta SSO tokens.
"""

from dataclasses import dataclass, field
from typing import Optional, Dict


@dataclass
class ProxyConfig:
    """Residential proxy routing parameters for persistent context launch."""
    server: str  # e.g., "http://res-proxy.provider.com:8000"
    username: Optional[str] = None
    password: Optional[str] = None
    bypass: Optional[str] = None

    def to_playwright(self) -> Dict[str, str]:
        config = {"server": self.server}
        if self.username:
            config["username"] = self.username
        if self.password:
            config["password"] = self.password
        if self.bypass:
            config["bypass"] = self.bypass
        return config


@dataclass
class InputCadence:
    """Biometric interaction boundaries for organic human emulation."""
    # Keystroke inter-arrival intervals in seconds (50ms - 180ms)
    min_keystroke_delay: float = 0.050
    max_keystroke_delay: float = 0.180

    # Cognitive pauses for word boundaries and punctuation
    word_pause_min: float = 0.150
    word_pause_max: float = 0.380

    # Mouse kinematics
    mouse_min_steps: int = 35
    mouse_max_steps: int = 75
    mouse_jitter_sigma: float = 0.6

    # Click dwell times (settle before down, hold before up, pause after up)
    pre_click_dwell_min: float = 0.070
    pre_click_dwell_max: float = 0.190
    click_hold_min: float = 0.060
    click_hold_max: float = 0.120
    post_click_dwell_min: float = 0.080
    post_click_dwell_max: float = 0.220


@dataclass
class HardwareProfile:
    """
    Host alignment parameters matching native Linux host (Linux Mint / Kernel 7.x).
    Dynamically synchronized with the underlying rebrowser-playwright binary to prevent
    User-Agent and Client Hints drift.
    """
    os_name: str = "Linux"
    platform: str = "Linux x86_64"
    kernel_version: str = "7.0.0"
    browser_version: str = "156.0.8078.4"
    user_agent: str = (
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/156.0.8078.4 Safari/537.36"
    )
    sec_ch_ua: str = '"Chromium";v="156", "Google Chrome";v="156", "Not?A_Brand";v="99"'
    sec_ch_ua_mobile: str = "?0"
    sec_ch_ua_platform: str = '"Linux"'
    sec_ch_ua_platform_version: str = '"7.0.0"'
    sec_ch_ua_arch: str = '"x86"'
    sec_ch_ua_bitness: str = '"64"'
    sec_ch_ua_full_version_list: str = (
        '"Chromium";v="156.0.8078.4", '
        '"Google Chrome";v="156.0.8078.4", '
        '"Not?A_Brand";v="99.0.0.0"'
    )

    # Screen geometry & locale defaults
    screen_width: int = 1920
    screen_height: int = 1080
    device_scale_factor: float = 1.0
    locale: str = "en-US"
    timezone_id: str = "America/New_York"

    # Native GPU / WebGL backend
    gl_vendor: str = "Intel"
    gl_renderer: str = "Mesa Intel(R) HD Graphics 4600 (HSW GT2)"


@dataclass
class MetaTokens:
    """Core Meta SSO security tokens for cross-domain injection."""
    sessionid: str
    csrftoken: str
    datr: Optional[str] = None
    ds_user_id: Optional[str] = None
    mid: Optional[str] = None
    ig_did: Optional[str] = None
    ps_l: Optional[str] = None
    ps_n: Optional[str] = None
    extra: Dict[str, str] = field(default_factory=dict)

    def as_dict(self) -> Dict[str, str]:
        tokens = {
            "sessionid": self.sessionid,
            "csrftoken": self.csrftoken,
        }
        if self.datr:
            tokens["datr"] = self.datr
        if self.ds_user_id:
            tokens["ds_user_id"] = self.ds_user_id
        if self.mid:
            tokens["mid"] = self.mid
        if self.ig_did:
            tokens["ig_did"] = self.ig_did
        if self.ps_l:
            tokens["ps_l"] = self.ps_l
        if self.ps_n:
            tokens["ps_n"] = self.ps_n
        tokens.update(self.extra)
        return tokens


@dataclass
class ThreadsEngineConfig:
    """Master engine configuration."""
    profile: HardwareProfile = field(default_factory=HardwareProfile)
    timing: InputCadence = field(default_factory=InputCadence)
    proxy: Optional[ProxyConfig] = None
    headless: bool = False
    threads_base_url: str = "https://www.threads.net"
