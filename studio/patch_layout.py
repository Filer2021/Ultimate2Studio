"""One audited additional call site used by Studio's USB management overlay."""


def enable(boot):
    # Pinned stock v1.10: tjl stock_usb_aux_out (0x10c04) in USB IRQ dispatch.
    # Bounds and all original upstream region limits remain enforced by boot.
    boot.PATCH_SECTION_MAP[".hook_studio_config_out"] = (0x13B52, 4)
    # Pinned relocated matrix task: profile-button release handler.
    boot.PATCH_SECTION_MAP[".hook_hybrid_profile"] = (0x056E8, 4)
