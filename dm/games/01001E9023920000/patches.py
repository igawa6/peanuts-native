"""SORA allocator reservation cut for Trails in the Sky 1st Chapter (Asian release)."""

# Asian update 1.0.6.1, main 6656ba1b... .  The shared upstream rule
# discovers this instruction through the AllocateAddressRegion import.  Peanuts
# 0.1.11 does not ship that newer shared module, so keep the same checked cut
# local to the exact build ID used by this profile.
CUTS = {
    '6656ba1b5b8ac30af10728f8b257a24c': [
        (0x5746f4, '0090641e', '00d0601e',
         'SORA allocator: fmov d0,#10.0 -> fmov d0,#2.75'),
    ],
}

BINDING = [{
    'what': 'SORA allocator reservation multiplier for the Android alias region',
    'now': 'game', 'goal': 'engine', 'purpose': 'address space',
    'why': 'the 11.27 GiB Switch reservation does not fit the Android address layout',
    'checked': 'Asian 1.0.6.1 main 6656ba1b... at main+0x5746f4',
}]
