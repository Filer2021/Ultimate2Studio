"""The descriptor tail stays within the original application, beyond the peer."""

from studio import firmware as fw
from studio.catalog import compatible_layout


def test_new_regions_are_exact_bounded_fields_not_image_expansion():
    assert fw.boot.PATCH_SECTION_MAP[".elite_map_len"] == (0x1B92C, 4)
    assert fw.boot.PATCH_SECTION_MAP[".cave_tail"] == (0x286B0, 336)
    assert 0x286B0 + 336 == fw.boot.APP_END
    section = {
        "name": ".cave_tail",
        "flash_addr": 0x286B0,
        "data_hex": bytes(336).hex(),
    }
    assert compatible_layout({"sections": [section]})
    assert not compatible_layout(
        {"sections": [{**section, "data_hex": bytes(337).hex()}]}
    )
    assert not compatible_layout({"sections": [{**section, "flash_addr": 0x286AC}]})
    assert not compatible_layout({"sections": [section, section]})
