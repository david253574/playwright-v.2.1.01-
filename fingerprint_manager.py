import os
import json
import random
import hashlib
from typing import Dict, Any, Optional

FINGERPRINT_FILENAME = "fingerprint.json"

# Pool of realistic hardware and browser specifications
CHROME_VERSIONS = [
    "131.0.6778.85",
    "131.0.6778.108",
    "131.0.6778.139",
    "130.0.6723.116",
    "130.0.6723.91",
    "130.0.6723.69"
]

PLATFORMS = [
    {
        "os_name": "Linux",
        "platform": "Linux x86_64",
        "ua_template": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/{version} Safari/537.36",
        "gpus": [
            ("Google Inc. (NVIDIA)", "ANGLE (NVIDIA, NVIDIA GeForce RTX 3060 Direct3D11 vs_5_0 ps_5_0, D3D11)"),
            ("Google Inc. (NVIDIA)", "ANGLE (NVIDIA, NVIDIA GeForce RTX 4070 Direct3D11 vs_5_0 ps_5_0, D3D11)"),
            ("Google Inc. (Intel)", "ANGLE (Intel, Intel(R) UHD Graphics 630 Direct3D11 vs_5_0 ps_5_0, D3D11)"),
            ("Google Inc. (AMD)", "ANGLE (AMD, AMD Radeon RX 6700 XT Direct3D11 vs_5_0 ps_5_0, D3D11)"),
            ("Google Inc. (NVIDIA)", "NVIDIA GeForce RTX 3060/PCIe/SSE2"),
            ("Google Inc. (Intel)", "Mesa Intel(R) UHD Graphics (CML GT2)")
        ]
    },
    {
        "os_name": "Windows",
        "platform": "Win32",
        "ua_template": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/{version} Safari/537.36",
        "gpus": [
            ("Google Inc. (NVIDIA)", "ANGLE (NVIDIA, NVIDIA GeForce RTX 3060 Direct3D11 vs_5_0 ps_5_0, D3D11)"),
            ("Google Inc. (NVIDIA)", "ANGLE (NVIDIA, NVIDIA GeForce RTX 4060 Direct3D11 vs_5_0 ps_5_0, D3D11)"),
            ("Google Inc. (NVIDIA)", "ANGLE (NVIDIA, NVIDIA GeForce RTX 3070 Direct3D11 vs_5_0 ps_5_0, D3D11)"),
            ("Google Inc. (Intel)", "ANGLE (Intel, Intel(R) Iris(R) Xe Graphics Direct3D11 vs_5_0 ps_5_0, D3D11)"),
            ("Google Inc. (AMD)", "ANGLE (AMD, AMD Radeon(TM) Graphics Direct3D11 vs_5_0 ps_5_0, D3D11)")
        ]
    }
]

SCREEN_PROFILES = [
    {"width": 1920, "height": 1080, "avail_width": 1920, "avail_height": 1040},
    {"width": 1536, "height": 864,  "avail_width": 1536, "avail_height": 824},
    {"width": 1440, "height": 900,  "avail_width": 1440, "avail_height": 860},
    {"width": 1680, "height": 1050, "avail_width": 1680, "avail_height": 1010},
    {"width": 2560, "height": 1440, "avail_width": 2560, "avail_height": 1400}
]

CORES_POOL = [4, 6, 8, 12, 16]
MEMORY_POOL = [8, 16, 32]

def generate_random_fingerprint(profile_seed: Optional[str] = None) -> Dict[str, Any]:
    """
    Generates a coherent, statistically realistic browser and hardware fingerprint.
    If profile_seed is provided, generates deterministic attributes so identical seeds
    produce identical fingerprints.
    """
    rng = random.Random(profile_seed) if profile_seed else random.Random()
    
    # 1. Platform & OS selection
    plat_choice = rng.choice(PLATFORMS)
    version = rng.choice(CHROME_VERSIONS)
    user_agent = plat_choice["ua_template"].format(version=version)
    vendor, renderer = rng.choice(plat_choice["gpus"])
    
    # 2. Display & Viewport
    screen = rng.choice(SCREEN_PROFILES)
    
    # 3. Hardware resources
    cores = rng.choice(CORES_POOL)
    memory = rng.choice(MEMORY_POOL)
    
    # 4. Canvas & Audio noise seeds (subtle, unique integer/float per profile)
    canvas_salt = rng.randint(1, 9999)
    audio_noise = round(rng.uniform(0.00001, 0.00008), 7)
    
    # Create persistent descriptor
    fp_id = hashlib.sha256((profile_seed or str(rng.random())).encode()).hexdigest()[:12]
    
    return {
        "fingerprint_id": fp_id,
        "os_name": plat_choice["os_name"],
        "platform": plat_choice["platform"],
        "user_agent": user_agent,
        "chrome_version": version,
        "webgl_vendor": vendor,
        "webgl_renderer": renderer,
        "screen_width": screen["width"],
        "screen_height": screen["height"],
        "avail_width": screen["avail_width"],
        "avail_height": screen["avail_height"],
        "viewport": {
            "width": screen["avail_width"],
            "height": screen["avail_height"]
        },
        "hardware_concurrency": cores,
        "device_memory": memory,
        "canvas_salt": canvas_salt,
        "audio_noise_offset": audio_noise
    }

def get_or_create_fingerprint(user_data_dir: str) -> Dict[str, Any]:
    """
    Loads existing fingerprint.json from the profile directory if it exists,
    otherwise generates a new unique fingerprint, saves it, and returns it.
    Guarantees strict persistence for each account directory.
    """
    os.makedirs(user_data_dir, exist_ok=True)
    fp_path = os.path.join(user_data_dir, FINGERPRINT_FILENAME)
    
    if os.path.exists(fp_path):
        try:
            with open(fp_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, dict) and "user_agent" in data and "webgl_renderer" in data:
                    return data
        except Exception:
            pass
            
    # Derive seed from directory basename (e.g., "account1", "acc_10")
    profile_name = os.path.basename(os.path.abspath(user_data_dir))
    fingerprint = generate_random_fingerprint(profile_seed=profile_name)
    
    try:
        with open(fp_path, "w", encoding="utf-8") as f:
            json.dump(fingerprint, f, indent=4)
    except Exception:
        pass
        
    return fingerprint

def generate_injection_script(fp: Dict[str, Any]) -> str:
    """
    Builds the JavaScript initialization script that overrides hardware properties,
    WebGL parameters, and Canvas/Audio hashing routines with the profile's persistent specs.
    """
    fp_json_str = json.dumps(fp)
    return f"""
try {{
    (function(fp) {{
        // 1. Hide navigator.webdriver
        if (navigator.webdriver !== undefined) {{
            Object.defineProperty(Object.getPrototypeOf(navigator), 'webdriver', {{
                get: () => undefined,
                configurable: true
            }});
        }}
        
        // 2. Hardware specs
        if (navigator) {{
            Object.defineProperty(navigator, 'platform', {{ get: () => fp.platform, configurable: true }});
            Object.defineProperty(navigator, 'hardwareConcurrency', {{ get: () => fp.hardware_concurrency, configurable: true }});
            Object.defineProperty(navigator, 'deviceMemory', {{ get: () => fp.device_memory, configurable: true }});
        }}

        // 3. Screen geometry
        if (window.screen) {{
            Object.defineProperty(window.screen, 'width', {{ get: () => fp.screen_width, configurable: true }});
            Object.defineProperty(window.screen, 'height', {{ get: () => fp.screen_height, configurable: true }});
            Object.defineProperty(window.screen, 'availWidth', {{ get: () => fp.avail_width, configurable: true }});
            Object.defineProperty(window.screen, 'availHeight', {{ get: () => fp.avail_height, configurable: true }});
        }}

        // 4. WebGL Vendor & Renderer spoofing (WebGL 1 & 2)
        const hookWebGL = function(proto) {{
            if (!proto || !proto.getParameter) return;
            const origGetParam = proto.getParameter;
            proto.getParameter = function(param) {{
                // UNMASKED_VENDOR_WEBGL = 37445
                if (param === 37445) return fp.webgl_vendor;
                // UNMASKED_RENDERER_WEBGL = 37446
                if (param === 37446) return fp.webgl_renderer;
                return origGetParam.apply(this, arguments);
            }};
        }};
        if (window.WebGLRenderingContext) hookWebGL(WebGLRenderingContext.prototype);
        if (window.WebGL2RenderingContext) hookWebGL(WebGL2RenderingContext.prototype);

        // 5. Canvas noise injection (Generates unique canvas hash per profile, consistent per profile)
        const salt = (fp.canvas_salt % 100) + 1;
        const origToDataURL = HTMLCanvasElement.prototype.toDataURL;
        HTMLCanvasElement.prototype.toDataURL = function() {{
            const ctx = this.getContext('2d');
            if (ctx && this.width > 0 && this.height > 0) {{
                try {{
                    const w = Math.min(this.width, 32);
                    const h = Math.min(this.height, 32);
                    const img = ctx.getImageData(0, 0, w, h);
                    for (let i = 0; i < img.data.length; i += 4) {{
                        if (img.data[i + 3] > 0) {{
                            img.data[i] = (img.data[i] + (salt % 7) + 1) % 256;
                            ctx.putImageData(img, 0, 0);
                            break;
                        }}
                    }}
                }} catch(e) {{}}
            }}
            return origToDataURL.apply(this, arguments);
        }};

        const origGetImageData = CanvasRenderingContext2D.prototype.getImageData;
        CanvasRenderingContext2D.prototype.getImageData = function(sx, sy, sw, sh) {{
            const res = origGetImageData.apply(this, arguments);
            if (res && res.data && res.data.length >= 4) {{
                for (let i = 0; i < res.data.length; i += 4) {{
                    if (res.data[i + 3] > 0) {{
                        res.data[i] = (res.data[i] + (salt % 7) + 1) % 256;
                        break;
                    }}
                }}
            }}
            return res;
        }};

        // 6. AudioBuffer subtle variation
        if (window.AudioBuffer) {{
            const origGetChannelData = AudioBuffer.prototype.getChannelData;
            AudioBuffer.prototype.getChannelData = function(channel) {{
                const data = origGetChannelData.apply(this, arguments);
                const noise = fp.audio_noise_offset || 0.00002;
                for (let i = 0; i < Math.min(data.length, 60); i += 10) {{
                    data[i] = data[i] + noise;
                }}
                return data;
            }};
        }}
    }})({fp_json_str});
}} catch(e) {{}}
"""

def apply_fingerprint_to_context(context, fingerprint: Dict[str, Any]):
    """
    Applies the initialization script with the profile's fingerprint to a Playwright context.
    """
    try:
        script = generate_injection_script(fingerprint)
        context.add_init_script(script)
    except Exception as e:
        print(f"[FingerprintManager] Warning: could not apply init script: {e}")
