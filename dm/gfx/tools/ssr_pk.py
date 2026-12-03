# A Bandai Namco .pk with its .pkh index beside it (pk_jobs, pk_members: GOD EATER 3): each stream scanned as a file of its own.
# A reader of shader_split.py: shader_readers.py has the contract and the order

MAGICS = ()
JOB = 'Bandai Namco PK'


def scan(ss, path, rel, head, args, found, trees):
    for nm, m in ss.pk_members(path, '/' + rel): ss.scan_blob(m, f'/{rel}{nm}', found)
    return rel, ss.uniq_keys(found), ss.var_pairs(found), trees
