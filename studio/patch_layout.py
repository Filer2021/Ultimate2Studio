"""One audited additional call site used by Studio's USB management overlay."""


def enable(boot):
    # Pinned stock v1.10: tjl stock_usb_aux_out (0x10c04) in USB IRQ dispatch.
    # Bounds and all original upstream region limits remain enforced by boot.
    boot.PATCH_SECTION_MAP[".hook_studio_config_out"] = (0x13B52, 4)
    # Pinned relocated matrix task: profile-button release handler.
    boot.PATCH_SECTION_MAP[".hook_hybrid_profile"] = (0x056E8, 4)
    boot.PATCH_SECTION_MAP[".hook_profile_packet"] = (0xDBE0, 4)
    # Exact stock v1.10 profile load/apply/save transport gates. USB uses one
    # Windows profile bank; the original BLE transport accessor is untouched.
    for name, address in (("bank", 0xDA3E), ("apply", 0xDABE), ("save", 0xDCEE)):
        boot.PATCH_SECTION_MAP[f".hook_usb_profile_{name}"] = (address, 4)
    # Exact stock v1.10 native HOGP Report Map attrLen, not its UUID pointer.
    boot.PATCH_SECTION_MAP[".elite_map_len"] = (0x1B92C, 4)
    # 336 zero bytes immediately after the complete protected RISC-V peer,
    # inside the existing application image. Full Hybrid uses descriptor data
    # here; the bootloader, image extent and peer bytes remain unchanged.
    boot.PATCH_SECTION_MAP[".cave_tail"] = (0x286B0, 0x150)


def broken_bluetooth_callback(patch):
    """Earlier Hybrid builds silently linked a discarded callback as address 1."""
    return any(
        s.get("name") == ".elite_rumble_ptr"
        and s.get("data_hex", "").lower() == "01000000"
        for s in patch.get("sections", ())
    )
