# Changing a game's shaders

For the author of a mod or a companion, a person or an agent, who wants a game to draw something in another way: another colour, an effect taken away, a look the player picks. The steps are the same for every game, and none of them changes Peanuts Native itself.

## Pick the way first

| What you change | What to do |
|---|---|
| A value the game gives its shaders: a uniform buffer, a texture, vertex data | Change the value. Nothing has to be named. A value that can be anything, such as a colour slider, works only this way |
| Shaders in the game's files, with a files mod | Put the changed files in the mod. The app finds and translates their shaders by itself ([Shaders a mod brings](android/SHADERS.md#shaders-a-mod-brings)) |
| The code of a shader in memory, with a companion, while the game runs | Name the changes in the companion's package: the rest of this page |

## Why the changes are named

Peanuts Native compiles no shader while a game runs. Each one was translated before, and is found by its **key**, a hash of its control section and its code area that the commands below print. One changed bit makes another key, which no library has, and what the shader draws goes missing at the next scene, with `[RED] vk: shader <key> (program stage <n>) is not in the shader library` in the log.

So the package names the bits the companion writes. The app makes the changed shaders from the player's own game files and translates them before a start, once for each version of the companion ([how it works inside](android/SHADERS.md#shaders-a-companion-changes)). Eden Duo compiles changed code by itself and ignores the file: one package serves both.

## The steps

You need a clone of this repository, Python 3 with `lz4` and, before Python 3.14, `backports.zstd`, and your own dump of the game: `<romfs>` is its RomFS folder or its `.nup` file. Run the commands in the clone, after `export DM_GAME=<title ID>`.

### 1. Find the shader

You know the file, such as the character's model: list its shaders.

```sh
python3 engine/peanuts/mods/companion_shaders.py --list <romfs> <file in the RomFS> <folder>
```

It prints `file` and the file, then a line for each shader: key, stage, size of the code area, place in the file. `<folder>` gets the code area and the control section of each as `<key>.code` and `<key>.ctl`. These are parts of the game: they never go into the package, a commit, an issue or a chat.

You do not know the file: find the key in the running game with `DM_VK_SHADER_STATS` and `DM_VK_BISECT` ([Which shader is it](android/TESTING.md#which-shader-is-it)), then its row in the game's shader map. Give the last column of that row to `--list` as it is.

```sh
python3 scripts/tables.py get --only <title ID>
grep <key> "$(python3 scripts/tables.py path <title ID> shader_map.tsv)"
```

A model often has several shaders for one look, one for each way it is drawn (a scene, a menu, a shadow). Take each one that shows what you change.

### 2. Make the looks

Copy `<key>.code` once for each look and change the copy. A number inside an instruction is the safest thing to change. In a graphics stage the instructions start at 0x80. On the Switch they are little-endian words of 8 bytes in groups of four, and the first word of a group holds the scheduling of the other three; on the Switch 2 (`<key>.ctl` has 0xc9 at +4) they are 16 bytes each. This prints the numbers a Switch shader loads with `MOV32I`, then writes a look with another one:

```python
import struct
code = bytearray(open('<key>.code', 'rb').read())
for at in range(0x80, len(code) - 7, 8):
    w, = struct.unpack_from('<Q', code, at)   # the top 12 bits are the instruction, bits 20 to 51 the number
    if (at - 0x80) % 32 and w >> 52 == 0x010: print(at, struct.unpack('<f', struct.pack('<I', w >> 20 & 0xffffffff))[0])
at, number = 648, 0.5   # one of the places printed, and what this look has there
w, = struct.unpack_from('<Q', code, at)
struct.pack_into('<Q', code, at, w & ~(0xffffffff << 20) | struct.unpack('<I', struct.pack('<f', number))[0] << 20)
open('look0.code', 'wb').write(code)
```

What a number does shows only in the game: give each candidate a look of its own with an extreme number, and pick them one by one in step 6. Numbers can also lie after the instructions, at the end of the code area. What the shader reads and writes has to stay as it is: the control section, which describes it, is not changed.

### 3. Name the changes

The package's `dualscreen/shader_changes.json`:

```json
{
 "format": 1,
 "shaders": [
  {"file": "Model/Hero.bfres", "shader": "0123456789abcdef",
   "words": [[1176, "ffffffff00000"], [1264, "ffffffff00000"]],
   "changes": [["3e1d4a0000000", "3f2a0c0000000"], ["3f35c28f00000", "3c03126f00000"]]}
 ]
}
```

| Field | What it is |
|---|---|
| `file` | the RomFS file that holds the shader, as the first line of `--list` gives it |
| `shader` | the key of the game's own shader. It names the bytes: on a version of the game with other shaders the entry does nothing |
| `words` | the 8-byte words that change: the offset in the code area, a multiple of 8, and a mask of the bits, in hex |
| `changes` | one row for each look, one value in hex for each word. The new word is `(word & ~mask) \| value` |

This prints one entry of the `shaders` list, from the code and its changed copies:

```python
import json, struct
code, looks = open('<key>.code', 'rb').read(), [open(f, 'rb').read() for f in ('look0.code', 'look1.code')]
def word(b, at): return struct.unpack_from('<Q', b, at)[0]
masks = {}
for look in looks:
    for at in range(0, len(code) - 7, 8):
        if diff := word(code, at) ^ word(look, at): masks[at] = masks.get(at, 0) | diff
print(json.dumps({'file': '<file>', 'shader': '<key>', 'words': [[at, f'{m:x}'] for at, m in masks.items()],
                  'changes': [[f'{word(look, at) & m:x}' for at, m in masks.items()] for look in looks]}))
```

- A mask holds only bits that differ in some look, so the file carries the bits you change and not the game's code.
- Each state the code can be in is a row. Two settings that write into the same shader need a row for every pair of their values.
- The game's own look needs no row.
- At most 256 shaders, 512 words in a shader and 8,192 rows in all.

### 4. Check the file on the computer

```sh
python3 engine/peanuts/mods/companion_shaders.py --check <companion's folder> <romfs>
```

`<companion's folder>` is the one that holds `dualscreen/`. The command ends with exit code 0 when the file is well formed, every shader it names is in the game's files and a change gives new code. It prints the key of each change: the keys the game will ask for.

### 5. Write the companion's part

- Find the code area in memory by its bytes. Before you write, compare each word with the game's and with your own values: any other word means another version of the game, so write nothing.
- Write with the module host's `write_memory` or a manifest's `write` action, never through a pointer. The host learns of the change from that call.
- Write all the words of a look in one tick. The host takes the new look at the end of the tick, and keeps the old one while the words match no key it has.
- Put the game's words back when the feature is turned off.
- When `NX_BUILD_TAG` is in the environment the companion runs on Peanuts Native. Write there only when `PN_COMPANION_SHLIB` is set too: without it nothing was translated (an older app, or the player chose **Play without them**), and what you change would go missing.
- Search the memory a slice a tick, and rest after a pass that found nothing.

### 6. Check it on a device

Raise the package's version for each try: the app does not install the same version twice, and translates once for each. Pick each look while the scene is drawn, go to the next scene with it, then go back to the game's own look; do it with a Turnip driver and with the system driver. The first start shows **Translating companion shaders**, and the log ([where it is](android/TESTING.md#7-send-the-log-back)) has:

| Line | What it means |
|---|---|
| `companion shader library …: <n> shaders` | the changes are translated and in use |
| `a companion wrote the code of program serial <n>` | a change was taken while the game ran (logged four times at most) |
| `[RED] … shader <key> … is not in the shader library` | the companion wrote bits the file does not name: `<key>` is not among the keys of `--check` |

## When it does not work

| What you see | Look at |
|---|---|
| No wait and no `companion shader library` line | the file is not in the installed package's `dualscreen/` folder, or **Second screen** is Off for the game |
| The wait ends and there is still no such line | the player's version of the game has none of the shaders: run `--check` with that version |
| The new look comes only at the next scene | a write that did not go through `write_memory` |
| Nothing changes, and no `[RED]` line | the game draws this with another shader: go back to step 1 |

Not possible this way: shaders inside the game's `main`, shaders in archives only the game's own decoder reads, shaders of a file that a files mod replaces, task and mesh shaders, and a change of the control section.

## For an agent

- Take every key, offset and word from `--list`, `--check` or the files. The values on this page are examples. A key you did not see printed is a guess.
- What is about one game goes into the companion's package. No title ID, key or offset goes into `engine/`, `packer/` or `app/`, and no shader chain file changes ([shader-chain.md](shader-chain.md)).
- Done means: `--check` ends with 0, a run's log has the library line and no missing key, and there is a picture of each look, taken in two scenes. Say which of these you did not do.
- Stop and ask when the shader is in none of the RomFS's files, when the looks need more rows than the limit, or when the code in memory matches neither the file nor your values.

Checked 2026-12-28: the whole way on an AYN Thor (Android 13) with the companion of Kirby's Return to Dream Land Deluxe, 12 shaders and 264 changes, a wait of 3.6 s (5.1 s in the first start after the app was updated); steps 1 to 4 on a computer with the `.nup` file of Kirby and the Forgotten Land, on a model's shaders and on two inside a layout archive.
