"""flashkit2 - the v2 (Pixar-like, golden hour) procedural environment kit for Flash!

Run through Blender's bundled Python only (see blender/build_environment2.py and
scripts/gen-environment2.sh). Contract: docs/art/ASSET_SPEC.md.
"""


def registry():
    """Ordered dict: asset name -> (generator(Builder), kind)."""
    import importlib
    reg = {}
    for modname, kind in (("street", "street"), ("buildings", "building"), ("beach", "building"), ("midrise", "building"),
                          ("houses", "building"), ("towers", "building"), ("props", "prop"), ("plants", "prop"), ("props3", "prop"), ("avenue", "prop"), ("street2", "prop"),
                          ("vehicles", "vehicle"), ("vehicles2", "vehicle"), ("backdrop", "backdrop")):
        try:
            mod = importlib.import_module(f".{modname}", __name__)
        except ModuleNotFoundError as e:
            if e.name and e.name.endswith(modname):
                continue
            raise
        for name, fn in mod.GENERATORS.items():
            reg[name] = (fn, kind)
    return reg
