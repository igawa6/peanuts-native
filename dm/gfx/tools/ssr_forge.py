# Entries of a Ubisoft Scimitar .forge archive, decoded from Oodle blocks (forge.py; forge_jobs, forge_shaders: Assassin's Creed: The Ezio Collection).
# A reader of shader_split.py: shader_readers.py has the contract and the order

MAGICS = ()
JOB = 'Scimitar forge'


def scan(ss, path, rel, head, args, found, trees):
    ss.forge_shaders(path, rel, args[2][1], args[2][2], found)
    return rel, ss.uniq_keys(found), ss.var_pairs(found), trees
