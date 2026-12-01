"""One audited additional call site used by Studio's USB management overlay."""


def enable(boot):
    # Pinned stock v1.10: tjl stock_usb_aux_out (0x10c04) in USB IRQ dispatch.
    # Bounds and all original upstream region limits remain enforced by boot.
    boot.PATCH_SECTION_MAP[".hook_studio_config_out"] = (0x13B52, 4)
    # Pinned relocated matrix task: profile-button release handler.
    boot.PATCH_SECTION_MAP[".hook_hybrid_profile"] = (0x056E8, 4)


def broken_bluetooth_callback(patch):
    """Earlier Hybrid builds silently linked a discarded callback as address 1."""
    return any(
        s.get("name") == ".elite_rumble_ptr"
        and s.get("data_hex", "").lower() == "01000000"
        for s in patch.get("sections", ())
    )
