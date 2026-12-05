# The offline host cannot create an Epic Online Services platform. TMNT's
# startup routine assumes it exists and reads a field through the null handle.
CUTS = {
    '24e483af4f3bed10685600eedff3d844': [
        (0x6d1b40, 'ff4300d1', '400000b4', 'offline: if the EOS wrapper is null, return the null handle'),
        (0x6d1b44, 'e00300f9', '000840f9', 'otherwise read the wrapped EOS handle at offset 0x10'),
        (0x6d1b48, 'e80340f9', 'c0035fd6', 'return the EOS handle'),
        (0xa2e5f0, 'ff8304d1', 'c0035fd6', 'offline: skip the first EOS lobby update in character selection'),
        (0xa2e890, 'ff8304d1', 'c0035fd6', 'offline: skip the second EOS lobby update in character selection'),
        (0x89a8c0, 'fd7bbea9', 'c0035fd6', 'offline: skip EOS platform setup, keep the rest of game startup'),
    ],
}

BINDING = [
    {'what': 'skip EOS platform setup and lobby updates offline', 'now': 'build', 'goal': 'game',
     'purpose': 'runtime', 'why': 'startup and character selection assume an EOS platform exists'},
]
